"""Run only against the disposable Windows CI instance."""
from concurrent.futures import ThreadPoolExecutor
import os
from queue import Queue
import secrets
import sys
from threading import Thread
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import sync_playwright

from check_ready import wait_ready
from examples.reports import desktop
from examples.reports.oidc import CALLBACKS, ISSUER, SITE
from examples.reports.registration import definition
from examples.reports.server import make_server
from tests.stack import Admin, require


def register(admin):
    for name in CALLBACKS:
        admin.api('/clients', 'POST', definition(name))
        path = '/clients/' + admin.client(name)
        admin.api(path + '/roles', 'POST', {'name': 'access'})
        role = admin.api(path + '/roles/access')
        admin.api(path + '/scope-mappings/clients/' + admin.client(name), 'POST', [role])


def desktop_login(page, user, expected):
    urls = Queue()
    with ThreadPoolExecutor(max_workers=1) as pool:
        # Hand the URL to the installed Edge browser under automation. The app
        # only receives the HTTP loopback callback, never the browser session.
        future = pool.submit(desktop.run, lambda url: urls.put(url) or True)
        url = urls.get(timeout=15)
        params = parse_qs(urlsplit(url).query)
        require(params['code_challenge_method'] == ['S256'] and params.get('nonce')
                and params['redirect_uri'] == [CALLBACKS['reports-desktop']], 'Invalid PKCE request')
        page.goto(url)
        page.get_by_text('登录成功', exact=False).wait_for()
        subject, status = future.result(timeout=15)
        require(subject == (ISSUER, user), 'Unexpected desktop identity')
        require(status == expected, f'Expected desktop HTTP {expected}, received {status}')
    print(f'PASS Edge desktop callback and reports API {expected}', flush=True)


def run():
    require(sys.platform == 'win32' and os.getenv('GITHUB_ACTIONS') == 'true',
            'Expected isolated Windows CI')
    wait_ready()
    password = os.environ.pop('KC_BOOTSTRAP_ADMIN_PASSWORD')
    admin = Admin(password)
    register(admin)
    username, secret = 'test-' + secrets.token_hex(6), secrets.token_urlsafe(32)
    user = admin.create_user(username, secret)
    admin.grant(user, 'reports', 'access')
    print('PASS two client registrations via Admin API', flush=True)
    with make_server() as server, sync_playwright() as playwright:
        Thread(target=server.serve_forever, daemon=True).start()
        browser = playwright.chromium.launch(channel='msedge')
        try:
            context = browser.new_context(locale='zh-Hans')
            page = context.new_page()
            page.goto(SITE)
            page.get_by_role('button', name='登录', exact=True).wait_for()
            require(page.locator('#kc-header-wrapper').inner_text().strip() == 'Identity Center',
                    'Expected Summit branding')
            page.set_viewport_size({'width': 390, 'height': 844})
            require(page.evaluate('document.documentElement.scrollWidth <= innerWidth'),
                    'Mobile login has horizontal overflow')
            page.set_viewport_size({'width': 1360, 'height': 850})
            print('PASS branded Simplified Chinese login on mobile and desktop', flush=True)
            page.locator('#username').fill(username)
            page.locator('#password').fill(secret)
            page.locator('#kc-login').click()
            page.get_by_text('报表访问已授权', exact=False).wait_for()
            account = context.new_page()
            account.goto(ISSUER + '/account/')
            account.locator('main input').first.wait_for()
            account.wait_for_function("""() => {
              const brand = document.querySelector('img[src$="/brand.svg"]')
              return brand && brand.complete && brand.naturalWidth > 0
            }""")
            account.close()
            print('PASS branded account center via SSO', flush=True)
            print('PASS independent Python OIDC web client and API grant', flush=True)
            desktop_login(page, user, 403)
            admin.grant(user, 'reports-desktop', 'access')
            desktop_login(page, user, 200)
            admin.grant(user, 'reports', 'access', 'DELETE')
            require(page.goto(SITE).status == 403, 'Expected missing reports grant')
            print('PASS web role removal after desktop grant', flush=True)
        finally:
            browser.close()
            server.shutdown()


if __name__ == '__main__':
    try:
        run()
    except AssertionError as error:
        sys.exit(f'FAIL {error}')
    except Exception as error:
        sys.exit('FAIL S2 ' + type(error).__name__)
