"""Real Chrome, Keycloak and demo API integration. Never log browser data."""
import base64
import json
import secrets
import sys
import time
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request

from playwright.sync_api import sync_playwright

from check_ready import ISSUER, local, wait_ready
from tests.stack import Stack, require

APPS = {'catalog': 'http://127.0.0.1:8181', 'records': 'http://127.0.0.1:8182'}
ENDPOINT = ISSUER + '/protocol/openid-connect/token'
PERMISSIONS = {'manager': (200, 200), 'access': (200, 403), None: (403, 403)}


def claims(token):
    # Test observations only. All decisions below are made by real API requests.
    part = token.split('.')[1]
    return json.loads(base64.urlsafe_b64decode(part + '=' * (-len(part) % 4)))


def login(page, app, credentials=None):
    page.goto(APPS[app])
    with page.expect_response(lambda r: r.url == ENDPOINT and r.request.method == 'POST') as exchange:
        page.locator('#auth').click()
        if credentials:
            page.locator('#username').fill(credentials[0])
            page.locator('#password').fill(credentials[1])
            page.locator('#kc-login').click()
    require(exchange.value.status == 200, 'Authorization code exchange failed')
    result = exchange.value.json()
    page.locator('#read:enabled').wait_for()
    return result


def refresh(app, tokens, denied=False):
    data = urlencode(dict(grant_type='refresh_token', client_id=app,
                          refresh_token=tokens['refresh_token'])).encode()
    try:
        with local.open(Request(ENDPOINT, data=data), timeout=10) as response:
            require(not denied, 'Unexpected refresh success')
            return json.load(response)
    except HTTPError as error:
        if not (denied and error.code == 400 and json.load(error).get('error') == 'invalid_grant'):
            raise


def check_endpoint(app, token, endpoint, status):
    req = Request(APPS[app] + endpoint, headers={'Authorization': 'Bearer ' + token})
    try:
        with local.open(req, timeout=10) as response:
            actual = response.status
    except HTTPError as error:
        actual = error.code
    require(actual == status, f'{app}{endpoint} expected {status} received {actual}')


def check_api(app, token, expected):
    for endpoint, status in zip(['/read', '/manage'], expected, strict=True):
        check_endpoint(app, token, endpoint, status)


def matrix(pairs, grants):
    for app, role in grants.items():
        token = pairs[app]['access_token']
        payload = claims(token)
        require(payload['azp'] == app and payload['iss'] == ISSUER, 'Wrong authorized party or issuer')
        require(not ((APPS.keys() - {app}) & payload.get('resource_access', {}).keys()),
                'Role disclosure across clients')
        check_api(app, token, PERMISSIONS[role])
        other = 'records' if app == 'catalog' else 'catalog'
        check_api(other, token, (401, 401))
        check_api(app, pairs[app]['id_token'], (401, 401))
    print('PASS API matrix, cross-client and ID token rejection', *grants.values(), flush=True)


def wrong_audience(admin, pairs):
    # Force a provider-signed token with the correct azp and roles but wrong aud.
    client = admin.client('catalog')
    path = f'/clients/{client}/protocol-mappers/models'
    mapper, = [m for m in admin.api(path) if m['name'] == 'api-audience']
    changed = {**mapper, 'config': {**mapper['config'], 'included.custom.audience': 'wrong-api'}}
    endpoint = path + '/' + mapper['id']
    admin.api(endpoint, 'PUT', changed)
    try:
        pairs['catalog'] = refresh('catalog', pairs['catalog'])
        token = pairs['catalog']['access_token']
        payload = claims(token)
        require(payload['azp'] == 'catalog' and 'wrong-api' in payload['aud']
                and 'catalog-api' not in payload['aud'], 'Expected wrong audience fixture')
        check_api('catalog', token, (401, 401))
    finally:
        admin.api(endpoint, 'PUT', mapper)
    print('PASS wrong audience rejected independently of azp', flush=True)


def rotate(stack, pairs, user, grants):
    # Let both verifiers leave their normal JWKS reload cooldown.
    time.sleep(31)
    admin = stack.admin()
    old = pairs['catalog']['access_token']
    admin.api('/users/' + user, 'PUT', {'email': 'changed@example.invalid'})
    admin.api('/components', 'POST', {
        'name': 'test-rotation', 'providerId': 'rsa-generated',
        'providerType': 'org.keycloak.keys.KeyProvider', 'parentId': admin.api()['id'],
        'config': {'priority': ['200'], 'enabled': ['true'], 'active': ['true'],
                   'algorithm': ['RS256'], 'keySize': ['2048']}})
    for app in pairs:
        pairs[app] = refresh(app, pairs[app])
    new = pairs['catalog']['access_token']
    require(claims(new)['sub'] == user and claims(new)['iss'] == ISSUER, 'Subject changed')
    def kid(token):
        head = token.split('.')[0]
        return json.loads(base64.urlsafe_b64decode(head + '=' * (-len(head) % 4)))['kid']
    require(kid(new) != kid(old), 'Expected active signing key change')
    matrix(pairs, grants)
    check_api('catalog', old, PERMISSIONS['manager'])
    print('PASS signing key rotation with old key overlap and stable subject', flush=True)
    return admin


def run_browser(stack, browser):
    admin = stack.admin()
    username = 'test-' + secrets.token_hex(6)
    credentials = (username, secrets.token_urlsafe(32))
    user = admin.create_user(*credentials)
    grants = {'catalog': 'manager', 'records': 'access'}
    for app, role in grants.items():
        admin.grant(user, app, role)
    context = browser.new_context()
    pages = {app: context.new_page() for app in APPS}
    pairs = {'catalog': login(pages['catalog'], 'catalog', credentials),
             'records': login(pages['records'], 'records')}
    first, second = [claims(pair['access_token']) for pair in pairs.values()]
    require(first['sub'] == second['sub'] == user and first['sid'] == second['sid'],
            'SSO user or session mismatch')
    print('PASS two browser logins with one prompt and one session', flush=True)
    for app, page in pages.items():
        for action, status in zip(['read', 'manage'], PERMISSIONS[grants[app]]):
            page.locator('#' + action).click()
            page.locator('#result').filter(has_text=str(status)).wait_for()
    matrix(pairs, grants)
    admin = rotate(stack, pairs, user, grants)
    wrong_audience(admin, pairs)

    for next_grants in [{'catalog': 'access', 'records': 'manager'},
                        {'catalog': None, 'records': None}]:
        prior = pairs
        started = time.monotonic()
        for app, role in grants.items():
            admin.grant(user, app, role, 'DELETE')
            if next_grants[app]:
                admin.grant(user, app, next_grants[app])
        pairs = {app: refresh(app, prior[app]) for app in APPS}
        matrix(pairs, next_grants)
        grants = next_grants
    print(f'PASS grant removal confirmed on refresh within {time.monotonic()-started:.2f}s', flush=True)
    check_api('records', prior['records']['access_token'], (200, 403))
    print('PASS old manager token denied immediately after role removal', flush=True)

    started = time.monotonic()
    admin.api(f'/users/{user}/logout', 'POST')
    check_api('records', prior['records']['access_token'], (200, 401))
    for app in APPS:
        refresh(app, pairs[app], denied=True)
    print(f'PASS revoked session refresh denied within {time.monotonic()-started:.2f}s', flush=True)
    context.close()

    admin.grant(user, 'catalog', 'manager')
    active = login(browser.new_page(), 'catalog', credentials)
    old = active['access_token']
    check_api('catalog', old, PERMISSIONS['manager'])
    started = time.monotonic()
    admin.api(f'/users/{user}', 'PUT', {'enabled': False})
    refresh('catalog', active, denied=True)
    check_api('catalog', old, (200, 401))
    print(f'PASS disabled account refresh denied within {time.monotonic()-started:.2f}s', flush=True)
    print('PASS online management denied before access token expiry', flush=True)
    return prior['records']['access_token'], old


def verify_expiry(old_tokens):
    expirations = []
    for token in old_tokens:
        payload = claims(token)
        require(payload['exp'] - payload['iat'] == 300, 'Expected full 300s lifetime')
        expirations.append((payload['exp'], payload['azp'], token))
    print('PASS offline reads only, waiting for real expiration', flush=True)
    # Two serial offline /manage requests may each take the full 3s timeout.
    # Finish them before sampling the two fast local checks next to exp.
    time.sleep(max(0, min(expirations)[0] - 15 - time.time()))
    for _, app, token in expirations:
        check_api(app, token, (200, 503))
    time.sleep(max(0, min(expirations)[0] - 2 - time.time()))
    for _, app, token in expirations:
        check_endpoint(app, token, '/read', 200)
    print('PASS both offline reads just before expiry', flush=True)
    for expires, app, token in sorted(expirations):
        time.sleep(max(0, expires + 1 - time.time()))
        check_api(app, token, (401, 401))
        print(f'PASS {app} old access denied at exp+{time.time()-expires:.2f}s', flush=True)


def run():
    with Stack() as stack:
        stack.compose('--profile', 'demo', 'up', '-d', '--build', '--wait')
        wait_ready()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel='chrome')
            try:
                old_tokens = run_browser(stack, browser)
            finally:
                browser.close()
        stack.compose('stop', 'identity')
        for app, token in zip(['records', 'catalog'], old_tokens):
            check_api(app, token, (200, 503))
        print('PASS offline management fails closed on provider outage', flush=True)
        verify_expiry(old_tokens)


if __name__ == '__main__':
    try:
        run()
    except HTTPError as error:
        sys.exit(f'FAIL unexpected HTTP {error.code}')
    except (AssertionError, RuntimeError) as error:
        sys.exit(f'FAIL {error}')
    except Exception as error:
        # Browser exceptions can contain full callback URLs, including codes.
        sys.exit('FAIL S1 ' + type(error).__name__)
