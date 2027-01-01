"""Real OIDC and delegated management in a disposable realm. No browser traces."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from uuid import uuid4
import os
import secrets
import sys
import time

from playwright.sync_api import sync_playwright
import uvicorn

from check_ready import wait_ready
from portal.config import CLIENT, PERMISSIONS, MANAGEMENT, SITE, PORT
from portal.install import enroll
from portal import server
from tests.stack import Stack, require


def authenticate(browser, credentials):
    page = browser.new_context(locale='zh-CN').new_page()
    page.goto(SITE + '/')
    page.locator('#username').fill(credentials[0])
    page.locator('#password').fill(credentials[1])
    page.locator('#kc-login').click()
    page.locator('main').wait_for()
    response = page.request.get(SITE + '/api/me')
    require(response.status == 200, 'Expected portal login')
    info = response.json()
    require('access_token' not in info and 'refresh_token' not in info, 'Credential exposure')
    return page, info


def account_roundtrip(page, profile):
    """Follow real account links and use the explicit home action, including after reload."""
    for path, selector, width in [('', 'main input#username', 1360),
                                  ('account-security/signing-in', '[data-testid="password/credential-list"]', 390)]:
        url = profile['account'] + path
        account = page.context.new_page()
        account.set_viewport_size({'width': width, 'height': 844})
        try:
            link = page.locator(f'nav a[href="{url}"]')
            require(link.count() == 1, 'Expected account navigation link')
            account.goto(link.get_attribute('href'))
            account.locator(selector).wait_for()
            require(account.url == url, 'Unexpected account redirect')
            if not path:
                account.reload()
                account.locator(selector).wait_for()
            home = account.get_by_role('link', name='返回主页', exact=True)
            home.wait_for()
            require(home.get_attribute('href') == SITE + '/', 'Wrong portal home')
            require(account.locator('main').evaluate('el => el.scrollWidth <= el.clientWidth'),
                    'Account horizontal overflow')
            require(home.evaluate("""el => {
              const rect = el.getBoundingClientRect()
              return rect.left >= 0 && rect.right <= innerWidth && rect.top >= 0 && rect.bottom <= innerHeight
            }"""), 'Return action outside viewport')
            home.click()
            account.locator('.shell .hero').wait_for()
            require(account.url == SITE + '/', 'Did not return to portal')
            require(account.locator('.metrics').count() == int(profile['admin']),
                    'Wrong portal landing page')
        finally:
            account.close()
    print('PASS profile, security and role-specific return to home', flush=True)


def check_licences(personal, manager, user, headers, csrf):
    owner = {'Origin': SITE, 'X-IC-CSRF': csrf}
    terms = {'application': 'catalog', 'days': 30, 'seats': 1, 'plan': 'subscription'}
    path = user + '/licenses'
    require(personal.post(path, headers=owner, data=terms).status == 403, 'Self issuance')
    ref = manager.post(path, headers=headers, data=terms).json()['id']
    require(manager.post(path, headers=headers, data=terms).status == 409, 'Duplicate licence')
    active = SITE + '/api/me/licenses'
    row, = personal.get(active).json()
    require(row['id'] == ref and not row['expired'], 'Owner licence listing')
    first, second = [active + '/' + ref + '/devices/' + str(uuid4()) for _ in range(2)]
    require(manager.post(first + '/bind', headers=headers).status == 404, 'Cross-owner access')
    for _ in range(2):
        require(personal.post(first + '/bind', headers=owner).ok, 'Device binding')
    require(personal.post(first + '/check', headers=owner).ok, 'Active check')
    require(personal.post(second + '/bind', headers=owner).status == 409, 'Seat limit')
    require(personal.post(first + '/remove', headers=owner).ok, 'Remove device')
    require(personal.post(second + '/bind', headers=owner).ok, 'New device')
    renew = path + '/' + ref + '/renew'
    body = {'expires': row['expires']}
    require(manager.post(renew, headers=headers, data=body).ok, 'Renewal failed')
    require(manager.post(renew, headers=headers, data=body).status == 409, 'Repeat renewal')
    current, = personal.get(active).json()
    require(current['expires'] == row['expires'] + 30*86400, 'Renewal interval')
    require(manager.post(path + '/' + ref + '/revoke', headers=headers,
                         data={'expires': current['expires']}).ok, 'Revocation')
    require(personal.post(second + '/check', headers=owner).status == 404, 'Revoked licence')
    print('PASS online licensing, owner boundary, device quota, renewal and revocation')


def exercise(admin, channel):
    token = secrets.token_hex(4)
    admin_login = ('operator-' + token, secrets.token_urlsafe(24))
    user_login = ('person-' + token, secrets.token_urlsafe(24))
    operator = admin.create_user(*admin_login)
    person = admin.create_user(*user_login)
    admin.grant(operator, CLIENT, 'operator')
    for role in PERMISSIONS:
        admin.grant(operator, MANAGEMENT, role)
    admin.grant(person, 'catalog', 'manager')

    config = uvicorn.Config(server.app, host='127.0.0.1', port=PORT, access_log=False,
                            log_level='critical', proxy_headers=False)
    api = uvicorn.Server(config)
    thread = Thread(target=api.run, daemon=True)
    thread.start()
    try:
        for _ in range(100):
            if api.started:
                break
            time.sleep(.05)
        require(api.started, 'Portal startup failed')
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel=channel, args=['--no-proxy-server'])
            try:
                page, account = authenticate(browser, user_login)
                require(not account['admin'] and [a['id'] for a in account['apps']] == ['catalog'],
                        'Business manager crossed admin boundary')
                require(page.request.get(SITE + '/api/users').status == 403, 'User list exposed')
                page.set_viewport_size({'width': 390, 'height': 844})
                require(page.evaluate('document.documentElement.scrollWidth <= innerWidth'),
                        'Narrow screen overflow')
                account_roundtrip(page, account)
                print('PASS app manager denied portal administration', flush=True)

                panel, profile = authenticate(browser, admin_login)
                require(profile['admin'], 'Missing delegated rights')
                account_roundtrip(panel, profile)
                headers = {'Origin': SITE, 'X-IC-CSRF': profile['csrf']}
                http = panel.request
                user = SITE + '/api/users/' + person
                require(http.put(user + '/status', data={'enabled': False}).status == 403,
                        'Missing CSRF accepted')
                require(http.put(user + '/apps/realm-management/manager', data={'enabled': True},
                                 headers=headers).status == 404, 'Non-application grant allowed')
                require(http.put(SITE + '/api/users/' + operator + '/status', data={'enabled': False},
                                 headers=headers).status == 403, 'Self modification accepted')
                panel.get_by_role('button', name='用户管理', exact=True).click()
                panel.locator('input[type=search]').fill(user_login[0])
                panel.locator('.search button').click()
                panel.locator('tbody tr').filter(has_text=user_login[0]).locator('button').first.click()
                toggle = panel.locator('.el-dialog .row').filter(has_text='测试记录').locator('.toggle').first
                toggle.click()
                panel.get_by_role('button', name='确定', exact=True).click()
                panel.locator('.el-dialog .row').filter(has_text='测试记录').locator(
                    '.toggle[aria-pressed=true]').first.wait_for()
                require(len(page.request.get(SITE + '/api/me').json()['apps']) == 2,
                        'Application grant not reflected by UserInfo')
                print('PASS portal UI, CSRF, role assignment and live role mapping', flush=True)
                check_licences(page.request, http, user, headers, account['csrf'])

                group = SITE + '/api/departments'
                name = 'team-' + token
                require(http.post(group, headers=headers, data={'name': name}).ok, 'Group create')
                gid, = [g['id'] for g in http.get(group).json() if g['name'] == name]
                for enabled in (True, False):
                    require(http.put(user + '/departments/' + gid, headers=headers,
                                     data={'enabled': enabled}).ok, 'Group write')
                    require((gid in http.get(user + '/access').json()['departments']) == enabled,
                            'Membership mismatch')
                require(http.put(user + '/status', headers=headers, data={'enabled': False}).ok,
                        'Disable failed')
                require(page.request.get(SITE + '/api/me').status == 401, 'Session survived disable')
                require(http.put(user + '/status', headers=headers, data={'enabled': True}).ok,
                        'Enable failed')
                rows = http.get(SITE + '/api/audit').json()
                require(any(r['action'] == 'user.disable' and r['actor'] == operator and
                            r['target'] == person and r['status'] == 200 for r in rows), 'Missing audit')
                admin.grant(operator, CLIENT, 'operator', 'DELETE')
                require(http.get(SITE + '/api/users').status == 403, 'Revoked admin still has access')
                print('PASS membership, disable, session revocation, audit and operator removal')
            finally:
                browser.close()
    finally:
        api.should_exit = True
        thread.join(timeout=10)


def run():
    with Stack() as stack, TemporaryDirectory() as state:
        stack.compose('up', '-d')
        wait_ready()
        admin = stack.admin()
        server.DIRECTORY = Path(state)
        secret = server.DIRECTORY / 'client.secret'
        secret.write_text(enroll(admin))
        os.environ['IC_SECRET_FILE'] = str(secret)
        exercise(admin, 'chrome')


if __name__ == '__main__':
    try:
        run()
    except Exception as exc:
        sys.exit('FAIL portal ' + (str(exc) if isinstance(exc, AssertionError) else type(exc).__name__))
