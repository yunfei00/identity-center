"""Run with python -m tests.s0 on a local Docker host."""
import json
import secrets
import sys
from urllib.error import HTTPError

from check_ready import local, wait_ready
from tests.stack import Stack, require

GRANTS = {'catalog': 'manager', 'records': 'access'}


def snapshot(admin, username, marker):
    realm = admin.api()
    require(realm['realm'] == 'work' and realm['displayName'] == marker,
            'Saved realm setting was lost')
    user = admin.user(username)
    result = [realm['id'], user]
    for app, role in GRANTS.items():
        client = admin.client(app)
        roles = admin.api(f'/users/{user}/role-mappings/clients/{client}')
        require([item['name'] for item in roles] == [role], 'Unexpected client roles')
        result.append((client, roles[0]['id']))
    return result


def check_demos():
    for port, app in [(8181, 'catalog'), (8182, 'records')]:
        base = f'http://127.0.0.1:{port}'
        with local.open(base + '/config', timeout=5) as response:
            require(json.load(response)['clientId'] == app, 'Wrong demo client')
        with local.open(base + '/app.js', timeout=5) as response:
            require(response.read(), 'Missing browser bundle')
        for path in ['/read', '/manage']:
            try:
                local.open(base + path, timeout=5)
            except HTTPError as error:
                if error.code == 401:
                    continue
                raise
            raise ValueError('Anonymous access was not rejected')


def run():
    with Stack() as stack:
        stack.compose('up', '-d')
        keys = wait_ready()
        admin = stack.admin()
        print('PASS clean startup without demos, work discovery, JWKS and admin refresh', flush=True)
        marker = stack.name
        require(not admin.api().get('displayName'), 'Unexpected initial realm setting')
        admin.api('', 'PUT', {'displayName': marker})
        username = 'test-' + secrets.token_hex(6)
        user = admin.create_user(username, secrets.token_urlsafe(32))
        for app, role in GRANTS.items():
            admin.grant(user, app, role)
        before = snapshot(admin, username, marker)
        print('PASS synthetic user, per-client grants and realm marker saved', flush=True)

        # Recreate both containers. Only the DB volume survives this boundary.
        stack.compose('down')
        stack.compose('up', '-d')
        require(wait_ready() == keys, 'Signing key changed after recreation')
        require(snapshot(stack.admin(), username, marker) == before, 'Identity state changed')
        print('PASS realm was not reset, user and both grants survived recreation', flush=True)
        stack.compose('--profile', 'demo', 'up', '-d', '--build', '--wait')
        check_demos()
        print('PASS both demo bundles and anonymous API denials', flush=True)


if __name__ == '__main__':
    try:
        run()
    except FileNotFoundError:
        sys.exit('BLOCKED Docker CLI is required')
    except HTTPError as error:
        sys.exit(f'FAIL unexpected HTTP {error.code}')
    except (RuntimeError, AssertionError) as error:
        sys.exit(f'FAIL {error}')
    except Exception as error:
        sys.exit('FAIL S0 ' + type(error).__name__)
