"""Preview and reconcile one public OIDC client in the local work realm."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request

from check_ready import BASE, ISSUER, local

SERVICE = 'client-registry'
ADMIN = BASE + '/admin/realms/work'
MARKER = 'identity-center.registry'
RESERVED = {'account', 'account-console', 'admin-cli', 'broker', 'realm-management',
            'security-admin-console', 'identity-portal', SERVICE, 'master-realm'}
NAME = re.compile(r'[a-z][a-z0-9-]{0,62}')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_fields(pairs):
    require(len(dict(pairs)) == len(pairs), 'Duplicate JSON field')
    return dict(pairs)


def validate(spec):
    require(isinstance(spec, dict) and set(spec) == {
        'client_id', 'type', 'owner', 'callback', 'logout', 'audience', 'roles'},
        'Unexpected or missing fields')
    for field in ['client_id', 'owner', 'audience']:
        require(isinstance(spec[field], str) and NAME.fullmatch(spec[field]), 'Invalid ' + field)
    require(spec['type'] in ('web', 'desktop'), 'Unsupported client type')
    require(spec['client_id'] not in RESERVED and not spec['client_id'].endswith('-realm')
            and not spec['client_id'].startswith(SERVICE + '-'),
            'Reserved client')
    require(spec['audience'].endswith('-api') and spec['audience'] != spec['client_id'],
            'Invalid API audience')
    roles = spec['roles']
    require(isinstance(roles, list) and 1 <= len(roles) <= 32 and
            all(isinstance(role, str) and NAME.fullmatch(role) for role in roles)
            and len(set(roles)) == len(roles), 'Invalid or duplicate roles')
    for field in ['callback', 'logout']:
        url = spec[field]
        require(isinstance(url, str) and re.fullmatch(
            r'http://127\.0\.0\.1:[1-9][0-9]{3,4}/(?:[a-zA-Z0-9_-]+/)*[a-zA-Z0-9_-]*', url)
            and 1024 <= urlsplit(url).port <= 65535 and urlsplit(url).port != 8180,
            'Expected an exact loopback URL')
    require(urlsplit(spec['callback']).netloc == urlsplit(spec['logout']).netloc,
            'Callback and logout origins must match')
    return spec


def desired(spec):
    return {
        'clientId': spec['client_id'], 'protocol': 'openid-connect',
        'enabled': True, 'publicClient': True, 'standardFlowEnabled': True,
        'redirectUris': [spec['callback']], 'webOrigins': [],
        'directAccessGrantsEnabled': False, 'implicitFlowEnabled': False,
        'serviceAccountsEnabled': False, 'fullScopeAllowed': False,
        'attributes': {MARKER: 'v1', 'identity-center.owner': spec['owner'],
                       'identity-center.type': spec['type'], 'pkce.code.challenge.method': 'S256',
                       'post.logout.redirect.uris': spec['logout']},
    }


def audience(spec):
    return {'name': 'api-audience', 'protocol': 'openid-connect',
            'protocolMapper': 'oidc-audience-mapper',
            'config': {'included.custom.audience': spec['audience'],
                       'id.token.claim': 'false', 'access.token.claim': 'true'}}


class Service:
    def __init__(self, secret, client=SERVICE):
        data = urlencode(dict(client_id=client, client_secret=secret,
                              grant_type='client_credentials', scope='kc-admin-api')).encode()
        with local.open(Request(ISSUER + '/protocol/openid-connect/token', data=data),
                        timeout=10) as response:
            self.token = json.load(response)['access_token']

    def __call__(self, path, method='GET', body=None):
        data = json.dumps(body).encode() if body is not None else None
        request = Request(ADMIN + path, data=data, method=method, headers={
            'Authorization': 'Bearer ' + self.token, 'Content-Type': 'application/json'})
        with local.open(request, timeout=10) as response:
            raw = response.read()
            return json.loads(raw) if raw else None


class BoundClient:
    """Use a pre-approved internal UUID, without list or creation privileges."""
    def __init__(self, service, name, uuid):
        require(re.fullmatch(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}', uuid),
                'Expected the internal Keycloak client UUID')
        self.service = service
        self.name = name
        self.path = '/clients/' + uuid

    def __call__(self, path, method='GET', body=None):
        if path == '/clients?' + urlencode(dict(clientId=self.name)) and method == 'GET':
            client = self.service(self.path)
            require(client['clientId'] == self.name, 'Client UUID and manifest do not match')
            return [client]
        readable = {self.path, self.path + '/roles', self.path + '/protocol-mappers/models',
                    self.path + '/scope-mappings' + self.path}
        writable = (path == self.path and method == 'PUT' and body
                    and body['clientId'] == self.name)
        require((method == 'GET' and path in readable) or writable,
                'Bound client cannot create clients or change roles')
        return self.service(path, method, body)


def find_client(api, name):
    found = api('/clients?' + urlencode(dict(clientId=name)))
    require(len(found) <= 1 and all(item['clientId'] == name for item in found),
            'Ambiguous client match')
    return '/clients/' + found[0]['id'] if found else None


def preview(api, spec):
    validate(spec)
    target = desired(spec)
    path = find_client(api, spec['client_id'])
    changes = []
    if not path:
        changes.append(('create', spec['client_id']))
        roles, mapped = set(), set()
    else:
        current = api(path)
        attributes = current.get('attributes', {})
        require(attributes.get(MARKER) == 'v1', 'Refusing to modify an unmanaged client')
        require(current['enabled'] and current['publicClient'] and
                current['protocol'] == 'openid-connect' and
                attributes.get('identity-center.type') == spec['type'],
                'Client state or type requires manual review')
        for key, value in target.items():
            if key == 'attributes':
                for field, setting in value.items():
                    if attributes.get(field) != setting:
                        changes.append(('attribute', field, attributes.get(field), setting))
            elif current.get(key) != value:
                changes.append(('update', key, current.get(key), value))
        mappers = api(path + '/protocol-mappers/models')
        require(len(mappers) == 1 and mappers[0]['protocolMapper'] == 'oidc-audience-mapper'
                and mappers[0]['name'] == 'api-audience', 'Unexpected protocol mappers')
        config = mappers[0]['config']
        require(all(config.get(k) == v for k, v in audience(spec)['config'].items()),
                'Audience changes require a separate migration')
        roles = {r['name'] for r in api(path + '/roles')}
        mapped = {r['name'] for r in api(path + '/scope-mappings' + path)}
        require(roles <= set(spec['roles']), 'Role removal requires a separate migration')
    for role in sorted(spec['roles']):
        if role not in roles:
            changes.append(('add-role', role))
        if role not in mapped:
            changes.append(('map-role', role))
    payload = json.dumps([path, spec, changes], sort_keys=True).encode()
    return changes, hashlib.sha256(payload).hexdigest()


def apply(api, spec, approval):
    changes, digest = preview(api, spec)
    if not changes:
        return 0
    require(approval == digest, 'Plan changed or not approved. Preview again.')
    operations = {item[0] for item in changes}
    if isinstance(api, BoundClient):
        require(operations <= {'attribute', 'update'}, 'Role changes need separate approval')
    if 'create' in operations:
        api('/clients', 'POST', dict(desired(spec), protocolMappers=[audience(spec)],
                                    defaultClientScopes=['basic', 'profile', 'roles'],
                                    optionalClientScopes=[]))
    path = find_client(api, spec['client_id'])
    require(path, 'Client was not found after planning')
    current = api(path)
    require(current['attributes'].get(MARKER) == 'v1', 'Missing management marker')
    if operations & {'update', 'attribute'}:
        target = desired(spec)
        target['attributes'] = {**current['attributes'], **target['attributes']}
        api(path, 'PUT', target)
    for action, role, *_ in changes:
        if action == 'add-role':
            api(path + '/roles', 'POST', {'name': role})
        if action == 'map-role':
            definition = api(path + '/roles/' + role)
            api(path + '/scope-mappings' + path, 'POST', [definition])
    require(not preview(api, spec)[0], 'Post-apply validation failed. Preview again.')
    return len(changes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['validate', 'plan', 'apply'])
    parser.add_argument('manifest', type=Path)
    parser.add_argument('--approve')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--target', help='Internal UUID of the client delegated to this service')
    mode.add_argument('--isolated-bootstrap', action='store_true',
                      help='Use the broader disposable test realm provisioning account')
    args = parser.parse_args()
    spec = validate(json.loads(args.manifest.read_text(encoding='utf-8'), object_pairs_hook=unique_fields))
    if args.command == 'validate':
        print('PASS', spec['client_id'])
        return
    require(os.getenv('REGISTRY_SECRET'), 'Set REGISTRY_SECRET in the current process')
    require(args.target or args.isolated_bootstrap, 'Specify --target or --isolated-bootstrap')
    if args.target:
        client = spec['client_id']
        api = BoundClient(Service(os.environ['REGISTRY_SECRET'], SERVICE + '-' + client),
                          client, args.target)
    else:
        api = Service(os.environ['REGISTRY_SECRET'])
    if args.command == 'plan':
        changes, digest = preview(api, spec)
        print(json.dumps(dict(target=spec, changes=changes, approval=digest), indent=2))
    else:
        print('Applied changes', apply(api, spec, args.approve))


if __name__ == '__main__':
    try:
        main()
    except HTTPError as error:
        raise SystemExit(f'Registry HTTP {error.code}') from None
    except (URLError, OSError, KeyError, TypeError):
        raise SystemExit('Registry unavailable or unexpected response') from None
    except ValueError as error:
        raise SystemExit(str(error)) from None
