"""Offline configuration and one-time enrollment for an isolated HTTPS trial."""
import argparse
import json
import os
from pathlib import Path
import secrets
import sys
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler, Request

from deploy.portal_edge import render
from portal.origins import https_origin


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class Provisioner:
    """Only used from the host during setup. Never pass this credential to the portal."""

    def __init__(self, password):
        from portal.config import HTTPS, INTERNAL, PROXY_HEADERS
        if not HTTPS:
            raise ValueError('Set IC_PUBLIC_ORIGIN before enrollment')
        self.http = build_opener(ProxyHandler({}), NoRedirect())
        self.url = INTERNAL
        self.headers = dict(PROXY_HEADERS)
        form = urlencode(dict(client_id='admin-cli', username='setup-only',
                              password=password, grant_type='password')).encode()
        req = Request(INTERNAL + '/realms/master/protocol/openid-connect/token',
                      data=form, headers=self.headers)
        with self.http.open(req, timeout=12) as response:
            self.headers['Authorization'] = 'Bearer ' + json.load(response)['access_token']
        self.headers['Content-Type'] = 'application/json'

    def request(self, path, method='GET', body=None):
        data = json.dumps(body).encode() if body is not None else None
        req = Request(self.url + '/admin/realms' + path, data, self.headers, method=method)
        with self.http.open(req, timeout=12) as response:
            raw = response.read()
            return json.loads(raw) if raw else None

    def api(self, path='', method='GET', body=None):
        return self.request('/work' + path, method, body)

    def client(self, name):
        client, = self.api('/clients?' + urlencode({'clientId': name}))
        if client['clientId'] != name:
            raise ValueError('Unexpected client')
        return client['id']

    def create(self, name, password, operator=False):
        from portal.config import CLIENT, MANAGEMENT, PERMISSIONS
        self.api('/users', 'POST', dict(
            username=name, firstName='Trial', lastName='Admin' if operator else 'User',
            enabled=True, email=name+'@example.invalid', emailVerified=True,
            requiredActions=['CONFIGURE_TOTP'] if operator else [],
            credentials=[dict(type='password', value=password, temporary=False)]))
        subject, = self.api('/users?' + urlencode(dict(username=name, exact='true')))
        if operator:
            for client, roles in [(CLIENT, ('operator',)), (MANAGEMENT, PERMISSIONS)]:
                cid = self.client(client)
                scope = [self.api(f'/clients/{cid}/roles/{role}') for role in roles]
                self.api('/users/' + subject['id'] + '/role-mappings/clients/' + cid,
                         'POST', scope)
        return subject['id']


def prepare(args):
    site = https_origin(args.origin)
    edge = render(site, args.cert_dir, args.kc_port, args.portal_port)
    target = args.directory.resolve()
    if not all(c.isascii() and (c.isalnum() or c in '/_.-') for c in str(target)):
        raise ValueError('Use a simple absolute path on the Linux host')
    target.mkdir(mode=0o700, parents=True, exist_ok=False)
    env = (f'IC_PUBLIC_ORIGIN={site}\nIC_KEYS={target}\n'
           f'IC_KC_PORT={args.kc_port}\nIC_PORT={args.portal_port}\n')
    (target / 'portal.env').write_text(env)
    (target / 'edge.conf').write_text(edge)
    for name in ['db_owner', 'db_runtime', 'bootstrap']:
        path = target / name
        path.write_text(secrets.token_urlsafe(36))
        # Separate read-only mounts for non-root containers under a private parent.
        path.chmod(0o444)
    print('Prepared private directory. Review edge.conf and portal.env before starting.')


def enroll_trial():
    from portal.config import SITE, APPS, HTTPS
    from portal.install import enroll
    root = Path(os.environ['IC_KEYS'])
    if not HTTPS or APPS or (root / 'client.secret').exists() or (root / 'login.txt').exists():
        raise ValueError('Requires unused trial configuration without application clients')
    admin = Provisioner((root / 'bootstrap').read_text().strip())
    if {r['realm'] for r in admin.request('')} != {'master'}:
        raise ValueError('Requires a fresh isolated Keycloak instance')
    # Deliberately omit the local demo clients, role grants and callbacks.
    admin.request('', 'POST', dict(
        realm='work', enabled=True, sslRequired='all', registrationAllowed=False,
        loginTheme='summit', accountTheme='summit', internationalizationEnabled=True,
        supportedLocales=['zh-Hans', 'en'], defaultLocale='zh-Hans',
        accessTokenLifespan=300, bruteForceProtected=True, failureFactor=5,
        waitIncrementSeconds=60, maxFailureWaitSeconds=900, eventsEnabled=True,
        eventsExpiration=604800, adminEventsEnabled=True, adminEventsDetailsEnabled=False))
    with (root / 'client.secret').open('x') as secret:
        secret.write(enroll(admin))
    with (root / 'login.txt').open('x', encoding='utf-8') as f:
        f.write(SITE + '/\n')
        for name, op in [('trial-user', False), ('trial-admin', True)]:
            password = secrets.token_urlsafe(24)
            admin.create(name, password, op)
            f.write(f'{name}  {password}\n')
    print('Created isolated work, portal and two synthetic accounts. Operator requires TOTP.')


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='action', required=True)
    p = commands.add_parser('prepare')
    p.add_argument('origin')
    p.add_argument('cert_dir')
    p.add_argument('directory', type=Path)
    p.add_argument('--kc-port', type=int, default=18440)
    p.add_argument('--portal-port', type=int, default=18445)
    commands.add_parser('enroll-trial')
    args = parser.parse_args()
    if args.action == 'prepare':
        prepare(args)
    else:
        enroll_trial()


if __name__ == '__main__':
    try:
        main()
    except HTTPError as exc:
        sys.exit(f'Enrollment failed, HTTP {exc.code}')
