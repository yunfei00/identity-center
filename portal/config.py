"""Development settings. Production endpoints are deliberately unsupported."""
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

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
BASE = f'http://127.0.0.1:{KC_PORT}'
SITE = f'http://127.0.0.1:{PORT}'
ISSUER = BASE + '/realms/work'
PROTOCOL = ISSUER + '/protocol/openid-connect/'
CALLBACK = SITE + '/callback'
ADMIN = BASE + '/admin/realms/work'
APPS = {}
for app in json.loads(Path(os.getenv('IC_APPS_FILE', ROOT / 'apps.json')).read_text(encoding='utf-8')):
    key = app['id']
    url = urlsplit(app['url'])
    if (key in APPS or key in (CLIENT, MANAGEMENT, 'account', 'security-admin-console',
                               'master-realm', 'admin-cli', 'broker', 'account-console')
            or not key.replace('-', '').isalnum() or not key.isascii()
            or url.hostname != '127.0.0.1' or url.scheme != 'http'
            or url.username or url.password or url.port in (None, PORT, KC_PORT)
            or url.query or url.fragment):
        raise ValueError('Invalid application configuration')
    APPS[key] = app
