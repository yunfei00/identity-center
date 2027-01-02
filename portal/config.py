"""Use an explicit HTTPS issuer at the edge and fixed local backend sockets."""
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from .origins import https_origin

ROOT = Path(__file__).resolve().parent
DATA = ROOT / '.runtime'
CLIENT = 'identity-portal'
AUDIENCE = CLIENT + '-api'
MANAGEMENT = 'realm-management'
PERMISSIONS = ('query-users', 'view-users', 'manage-users', 'view-clients')
PORT = int(os.getenv('IC_PORT', '8185'))
KC_PORT = int(os.getenv('IC_KC_PORT', '8180'))
if not (1024 <= PORT <= 65535 and 1024 <= KC_PORT <= 65535 and KC_PORT != PORT):
    raise ValueError('Expected two distinct local ports')
HTTPS = 'IC_PUBLIC_ORIGIN' in os.environ
INTERNAL = f'http://127.0.0.1:{KC_PORT}'
SITE = https_origin(os.environ['IC_PUBLIC_ORIGIN']) if HTTPS else f'http://127.0.0.1:{PORT}'
BASE = SITE if HTTPS else INTERNAL
ISSUER = BASE + '/realms/work'
PROTOCOL = ISSUER + '/protocol/openid-connect/'
BACKCHANNEL = INTERNAL + '/realms/work/protocol/openid-connect/'
AUTHORITY = urlsplit(SITE).netloc
PROXY_HEADERS = {'Host': AUTHORITY, 'X-Forwarded-Host': AUTHORITY,
                 'X-Forwarded-Proto': 'https', 'X-Forwarded-Port': str(urlsplit(SITE).port or 443)} if HTTPS else {}
CALLBACK = SITE + '/callback'
ADMIN = INTERNAL + '/admin/realms/work'
APPS = {}
# Never publish the loopback demo links on a shared site.
apps_file = os.getenv('IC_APPS_FILE', None if HTTPS else ROOT / 'apps.json')
for app in json.loads(Path(apps_file).read_text(encoding='utf-8')) if apps_file else []:
    key = app['id']
    url = urlsplit(app['url'])
    if (key in APPS or key in (CLIENT, MANAGEMENT, 'account', 'security-admin-console',
                               'master-realm', 'admin-cli', 'broker', 'account-console')
            or not key.replace('-', '').isalnum() or not key.isascii()
            or url.username is not None or url.password is not None
            or url.query or url.fragment or '\\' in app['url']
            or any(ord(c) < 33 for c in app['url'])):
        raise ValueError('Invalid application configuration')
    if HTTPS:
        if (https_origin(f'{url.scheme}://{url.netloc}') == SITE
                or url.hostname in ('localhost', '127.0.0.1', '::1')):
            raise ValueError('Use a separate HTTPS application origin')
    elif (url.hostname != '127.0.0.1' or url.scheme != 'http'
          or url.port in (None, PORT, KC_PORT)):
        raise ValueError('Expected a local demo application')
    APPS[key] = app
