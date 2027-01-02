"""One-time explicit enrollment for a disposable work realm, never run by the web server."""
import argparse
import getpass
import os
from urllib.error import HTTPError

from .config import (APPS, AUDIENCE, CALLBACK, CLIENT, DATA, HTTPS, MANAGEMENT,
                     PERMISSIONS, SITE)


def live_mapper(client, claim):
    return {'name': 'live-' + client, 'protocol': 'openid-connect',
            'protocolMapper': 'oidc-usermodel-client-role-mapper',
            'config': {'usermodel.clientRoleMapping.clientId': client, 'claim.name': claim,
                       'jsonType.label': 'String', 'multivalued': 'true',
                       'userinfo.token.claim': 'true', 'access.token.claim': 'false',
                       'id.token.claim': 'false', 'introspection.token.claim': 'false'}}


def enroll(admin):
    if admin.api()['realm'] != 'work' or admin.api('/clients?clientId=' + CLIENT):
        raise ValueError('Requires work and an unused portal client ID')
    ids = {app: admin.client(app) for app in [MANAGEMENT, *APPS]}
    mappers = [live_mapper(MANAGEMENT, 'permissions'), live_mapper(CLIENT, 'portalRoles')]
    mappers += [live_mapper(key, 'apps.' + key) for key in APPS]
    mappers.append({'name': 'api-audience', 'protocol': 'openid-connect',
                    'protocolMapper': 'oidc-audience-mapper',
                    'config': {'included.custom.audience': AUDIENCE,
                               'access.token.claim': 'true', 'id.token.claim': 'false'}})
    admin.api('/clients', 'POST', {
        'clientId': CLIENT, 'protocol': 'openid-connect', 'publicClient': False,
        'redirectUris': [CALLBACK], 'webOrigins': [], 'standardFlowEnabled': True,
        'fullScopeAllowed': False, 'serviceAccountsEnabled': False,
        'directAccessGrantsEnabled': False, 'implicitFlowEnabled': False,
        'defaultClientScopes': ['basic', 'profile', 'email', 'roles'],
        'optionalClientScopes': ['kc-admin-api'],
        'attributes': {'pkce.code.challenge.method': 'S256',
                       'post.logout.redirect.uris': SITE + '/'},
        'protocolMappers': mappers})
    ids[CLIENT] = admin.client(CLIENT)
    path = '/clients/' + ids[CLIENT]
    try:
        admin.api(path + '/roles', 'POST', {'name': 'operator'})
        for key, uid in ids.items():
            roles = (PERMISSIONS if key == MANAGEMENT else
                     ('operator',) if key == CLIENT else ('access', 'manager'))
            scope = [admin.api('/clients/' + uid + '/roles/' + role) for role in roles]
            if any(r.get('composite') for r in scope if key in APPS):
                raise ValueError('Only simple app roles are supported')
            admin.api(path + '/scope-mappings/clients/' + uid, 'POST', scope)
        return admin.api(path + '/client-secret')['value']
    except Exception:
        admin.api(path, 'DELETE')
        raise


def main():
    from tests.stack import Admin
    from .config import KC_PORT
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    print('Create only:', CLIENT, CALLBACK, 'mapped clients:', *APPS)
    print('No service account, user creation, or admin grants.')
    if not args.apply:
        return
    if HTTPS or KC_PORT != 8180:
        raise SystemExit('Manual enrollment requires the default local test port')
    DATA.mkdir(mode=0o700, exist_ok=True)
    dest = DATA / 'client.secret'
    if dest.exists():
        raise SystemExit('Existing secret left unchanged')
    password = getpass.getpass('Local bootstrap-admin password: ')
    admin = Admin(password)
    with os.fdopen(os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'w') as file:
        try:
            file.write(enroll(admin))
        except Exception:
            file.close()
            dest.unlink()
            raise
    print('Portal enrolled. Assign operator and scoped roles separately.')


if __name__ == '__main__':
    try:
        main()
    except HTTPError as error:
        raise SystemExit(f'Enrollment refused: HTTP {error.code}') from None
