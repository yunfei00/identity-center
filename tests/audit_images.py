"""Inventory known findings in the pinned Linux images, without a Docker socket mount."""
import collections
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

SCANNER = 'anchore/grype@sha256:4a04a5aa499cf7b31034a7a64adc098d642ab35b76535db878503dfacf8e9a77'
SOURCES = ['compose.yaml', 'demo/Dockerfile', 'tests/tls.yaml', 'deploy/compose.https.yaml']


def images():
    pinned = set()
    for source in SOURCES:
        for line in Path(source).read_text(encoding='utf-8').splitlines():
            parts = line.split()
            if not parts or parts[0] not in ('image:', 'FROM'):
                continue
            if parts[1] == 'base':
                continue
            if not re.fullmatch(r'[a-z0-9./-]+:[a-z0-9.-]+@sha256:[0-9a-f]{64}', parts[1]):
                raise ValueError('Unpinned image in ' + source)
            pinned.add(parts[1])
    return sorted(pinned)


def run():
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / 'image.tar'
        scanner = [
            'docker', 'run', '--rm', '--user', f'{os.getuid()}:{os.getgid()}',
            '--security-opt=no-new-privileges', '-e', 'HOME=/work',
            '-e', 'TMPDIR=/work', '--tmpfs', '/tmp:rw,nosuid,nodev,noexec,mode=1777',
            '--cap-drop=ALL', '-e', 'GRYPE_DB_CACHE_DIR=/work/cache',
            '-e', 'GRYPE_CHECK_FOR_APP_UPDATE=false', '-v', tmp + ':/work',
        ]
        # Seed the advisory DB once and keep the tarball scans offline.
        subprocess.run([*scanner, SCANNER, 'db', 'update'], check=True)
        for image in images():
            subprocess.run(['docker', 'pull', '--quiet', image], check=True)
            image_id = subprocess.check_output(
                ['docker', 'image', 'inspect', '--format={{.Id}}', image], text=True).strip()
            subprocess.run(['docker', 'save', '-o', str(archive), image_id], check=True)
            result = subprocess.run([
                *scanner, '--network=none', '-e', 'GRYPE_DB_AUTO_UPDATE=false', SCANNER,
                'docker-archive:/work/image.tar', '-o', 'json',
            ], check=True, stdout=subprocess.PIPE)
            report = json.loads(result.stdout)
            counts = collections.Counter(
                match['vulnerability']['severity'] for match in report['matches'])
            print('AUDIT', image.split('@')[0], json.dumps(counts, sort_keys=True), flush=True)
            archive.unlink()


if __name__ == '__main__':
    run()
