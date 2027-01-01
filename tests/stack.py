"""Disposable local Compose project and synthetic Keycloak fixtures."""
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
from urllib.parse import urlencode
from urllib.request import Request

from check_ready import BASE, local

ROOT = Path(__file__).resolve().parents[1]
ADMIN = BASE + '/admin/realms/work'
TOKEN = BASE + '/realms/master/protocol/openid-connect/token'


def require(condition, message):
    if not condition:
        raise AssertionError(message)


class Stack:
    def __init__(self):
        self.name = 'identity-test-' + secrets.token_hex(8)
        self.env = {key: value for key, value in os.environ.items()
                    if not key.startswith('COMPOSE_')}
        self.env.update(ADMIN_PASS=secrets.token_urlsafe(32), DB_PASS=secrets.token_urlsafe(32),
                        COMPOSE_DISABLE_ENV_FILE='1')

    def docker(self, *args):
        # Do not forward Compose output or environment values to public CI logs.
        result = subprocess.run(['docker', *args], cwd=ROOT, env=self.env,
                                capture_output=True, timeout=600)
        if result.returncode:
            raise RuntimeError('Docker command failed: ' + ' '.join(args))
        return result.stdout.decode('utf-8')

    def compose(self, *args):
        return self.docker('compose', '-p', self.name, '-f', 'compose.yaml', *args)

    def __enter__(self):
        require(self.docker('info', '--format', '{{.OSType}}').strip() == 'linux',
                'Docker must run Linux containers')
        for port in (8180, 8181, 8182):
            with socket.socket() as probe:
                probe.bind(('127.0.0.1', port))
        config = json.loads(self.compose('--profile', 'demo', 'config', '--format', 'json'))
        volume = self.name + '_identity-data'
        require(config['name'] == self.name and
                set(config['volumes']) == {'identity-data'} and
                config['volumes']['identity-data']['name'] == volume and
                not config['volumes']['identity-data'].get('external'),
                'Expected an isolated project volume')
        mount, = config['services']['db']['volumes']
        require(mount['type'] == 'volume' and mount['source'] == 'identity-data'
                and mount['target'] == '/var/lib/postgresql/data', 'Invalid DB mount')
        require(volume not in self.docker('volume', 'ls', '-q').splitlines(),
                'Test volume already exists')
        print('PASS isolated Compose configuration', flush=True)
        return self

    def __exit__(self, *args):
        self.compose('--profile', 'demo', 'down', '--volumes', '--rmi', 'local')
        require(self.name + '_identity-data' not in self.docker('volume', 'ls', '-q').splitlines(),
                'Test volume cleanup failed')
        print('PASS test volume removed', flush=True)

    def admin(self):
        return Admin(self.env['ADMIN_PASS'])


def token(form):
    request = Request(TOKEN, data=urlencode(dict(form, client_id='admin-cli')).encode())
    with local.open(request, timeout=10) as response:
        return json.load(response)


class Admin:
    def __init__(self, password):
        login = token(dict(grant_type='password', username='bootstrap-admin', password=password))
        refreshed = token(dict(grant_type='refresh_token', refresh_token=login['refresh_token']))
        self.access = refreshed['access_token']

    def api(self, path='', method='GET', body=None):
        data = json.dumps(body).encode() if body is not None else None
        request = Request(ADMIN + path, data=data, method=method, headers={
            'Authorization': 'Bearer ' + self.access, 'Content-Type': 'application/json'})
        with local.open(request, timeout=10) as response:
            raw = response.read()
            return json.loads(raw) if raw else None

    def user(self, username):
        users = self.api('/users?' + urlencode(dict(username=username, exact='true')))
        require(len(users) == 1 and users[0]['enabled'], 'Expected one enabled test user')
        return users[0]['id']

    def create_user(self, username, password):
        self.api('/users', 'POST', dict(
            username=username, enabled=True, firstName='Test', lastName='Fixture',
            email=username + '@example.invalid', emailVerified=True,
            credentials=[dict(type='password', value=password, temporary=False)]))
        return self.user(username)

    def client(self, name):
        client, = self.api('/clients?' + urlencode(dict(clientId=name)))
        require(client['clientId'] == name, 'Client mismatch')
        return client['id']

    def grant(self, user, app, role, method='POST'):
        client = self.client(app)
        definition = self.api(f'/clients/{client}/roles/{role}')
        self.api(f'/users/{user}/role-mappings/clients/{client}', method, [definition])
