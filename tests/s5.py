"""Disposable patch-upgrade rehearsal. No backup is ever written to the runner disk."""
import secrets
import subprocess
import sys
import time
from urllib.error import HTTPError

from playwright.sync_api import sync_playwright
import pyotp

from check_ready import BASE, wait_ready
from tests.s0 import GRANTS, snapshot
from tests.s1 import login, check_api
from tests.stack import Admin, ROOT, Stack, require


class Rehearsal(Stack):
    def __init__(self, overlay):
        super().__init__()
        self.overlay = overlay

    def compose(self, *args):
        return super().compose('-f', self.overlay, *args)

    def database(self, *args, data=None):
        command = ['docker', 'compose', '-p', self.name, '-f', 'compose.yaml',
                   'exec', '-T', 'db', *args]
        result = subprocess.run(command, input=data, capture_output=True, timeout=120,
                                cwd=ROOT, env=self.env)
        require(result.returncode == 0, 'Database step failed: ' + args[0])
        return result.stdout


def test_admin_mfa(admin, browser):
    username, password = 'test-' + secrets.token_hex(6), secrets.token_urlsafe(32)
    user = admin.create_user(username, password)
    admin.grant(user, 'realm-management', 'view-clients')
    admin.api('/users/' + user, 'PUT', {'requiredActions': ['CONFIGURE_TOTP']})
    events = admin.api('/admin-events?max=10')
    require(events and all(not event.get('representation') for event in events),
            'Expected admin events without detailed request bodies')
    print('PASS admin events omit request bodies', flush=True)
    console = BASE + '/admin/work/console/'

    def enter_password():
        page = browser.new_page(locale='en')
        page.goto(console)
        page.locator('#username').fill(username)
        page.locator('#password').fill(password)
        page.locator('#kc-login').click()
        return page

    page = enter_password()
    page.locator('#mode-manual').click()
    secret = ''.join(page.locator('#kc-totp-secret-key').inner_text().split())
    generator = pyotp.TOTP(secret)
    page.locator('#userLabel').fill('temporary-test')
    page.locator('#totp').fill(generator.now())
    page.locator('#saveTOTPBtn').click()
    page.wait_for_url(console + '**')
    page.close()
    print('PASS synthetic read-only administrator enrolled TOTP', flush=True)
    page = enter_password()
    page.locator('#otp').wait_for()
    time.sleep(31 - time.time() % 30)
    page.locator('#otp').fill(generator.now())
    page.locator('#kc-login').click()
    page.wait_for_url(console + '**')
    print('PASS fresh administrator session required password and OTP', flush=True)


def run():
    with Rehearsal('tests/previous.yaml') as previous, Rehearsal('tests/old-client.yaml') as target:
        previous.compose('up', '-d')
        keys = wait_ready()
        admin = previous.admin()
        marker = previous.name
        admin.api('', 'PUT', {'displayName': marker})
        credentials = ('test-' + secrets.token_hex(6), secrets.token_urlsafe(32))
        user = admin.create_user(*credentials)
        for client, role in GRANTS.items():
            admin.grant(user, client, role)
        before = snapshot(admin, credentials[0], marker)
        previous.compose('stop', 'identity')
        backup = previous.database('pg_dump', '-U', 'identity', '-d', 'identity', '-Fc')
        require(backup.startswith(b'PGDMP'), 'Expected PostgreSQL custom archive')
        previous.compose('down')
        print('PASS PostgreSQL archive from stopped Keycloak 26.8.3', flush=True)

        target.compose('up', '-d', '--wait', 'db')
        target.database('pg_restore', '--exit-on-error', '--single-transaction', '--no-owner',
                        '--no-acl', '-U', 'identity', '-d', 'identity', data=backup)
        del backup
        target.compose('--profile', 'demo', 'up', '--build', '-d', '--wait', 'catalog', 'records')
        require(wait_ready() == keys, 'Signing key identifier changed on upgrade')
        # The restored master credentials come from the source DB.
        restored = Admin(previous.env['ADMIN_PASS'])
        require(snapshot(restored, credentials[0], marker) == before, 'Upgrade lost identity state')
        print('PASS isolated restore and upgrade to 26.8.4', flush=True)
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel='chrome')
            try:
                context = browser.new_context()
                tokens = login(context.new_page(), 'catalog', credentials)
                check_api('catalog', tokens['access_token'], (200, 200))
                second = login(context.new_page(), 'records')
                check_api('records', second['access_token'], (200, 403))
                check_api('records', tokens['access_token'], (401, 401))
                print('PASS both baseline web clients, SSO and API authorization', flush=True)
                test_admin_mfa(restored, browser)
            finally:
                browser.close()
        target.compose('--profile', 'demo', 'down')
        previous.compose('up', '-d')
        require(wait_ready() == keys and snapshot(previous.admin(), credentials[0], marker) == before,
                'Rollback verification failed')
        print('PASS original 26.8.3 image and untouched source volume rollback', flush=True)


if __name__ == '__main__':
    try:
        run()
    except HTTPError as error:
        sys.exit(f'FAIL unexpected HTTP {error.code}')
    except (AssertionError, RuntimeError) as error:
        sys.exit(f'FAIL {error}')
    except Exception as error:
        sys.exit('FAIL S5 ' + type(error).__name__)
