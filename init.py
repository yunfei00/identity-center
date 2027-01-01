"""Create local-only credentials without overwriting an existing deployment."""
import os
from pathlib import Path
import secrets

def initialize(path):
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        return False
    with os.fdopen(fd, 'w', encoding='ascii') as f:
        for name in ['ADMIN_PASS', 'DB_PASS']:
            f.write(f'{name}={secrets.token_urlsafe(32)}\n')
    return True

if __name__ == '__main__':
    print('Created .env for local use.' if initialize(Path(__file__).with_name('.env'))
          else 'Existing .env left unchanged.')
