"""Local discovery smoke test. No administrator credentials required."""
import json
import time
from http.client import RemoteDisconnected
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, build_opener

BASE = 'http://127.0.0.1:8180'
ISSUER = BASE + '/realms/work'


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


# Local checks must never forward a token or a password through a system proxy.
local = build_opener(ProxyHandler({}), NoRedirect())


def check():
    with local.open(ISSUER + '/.well-known/openid-configuration', timeout=4) as response:
        discovery = json.load(response)
    if discovery.get('issuer') != ISSUER:
        raise ValueError('Unexpected issuer')
    for key, path in [('authorization_endpoint', 'auth'), ('token_endpoint', 'token'),
                      ('jwks_uri', 'certs')]:
        if discovery.get(key) != ISSUER + '/protocol/openid-connect/' + path:
            raise ValueError('Unexpected endpoint: ' + key)
    with local.open(discovery['jwks_uri'], timeout=4) as response:
        keys = json.load(response)['keys']
    signing = {key['kid'] for key in keys if key.get('use') == 'sig'
               and key.get('alg') == 'RS256' and key.get('kid')
               and key.get('kty') == 'RSA' and key.get('n') and key.get('e')}
    if not signing:
        raise ValueError('Missing RS256 signing key')
    return signing


def wait_ready(timeout=180):
    deadline = time.monotonic() + timeout
    while True:
        try:
            return check()
        except HTTPError as exc:
            if exc.code not in (404, 502, 503, 504):
                raise
        except (URLError, TimeoutError, ConnectionResetError, RemoteDisconnected):
            pass
        if time.monotonic() >= deadline:
            raise TimeoutError('work discovery timed out')
        time.sleep(2)


if __name__ == '__main__':
    try:
        wait_ready()
    except TimeoutError:
        raise SystemExit('NOT READY: check docker compose logs identity') from None
    print('PASS: work discovery and signing key publication')
