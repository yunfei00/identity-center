"""Run registry migrations as a non-interactive, client-only service account."""
import json
import sys
from urllib.error import HTTPError

from check_ready import wait_ready
from registry.register import SERVICE, BoundClient, Service, apply, preview
from tests.stack import ROOT, Stack, require


def provision(admin):
    # Realm administrator setup, scoped to this disposable realm. The registry
    # itself must never be able to modify the realm's mapper allowlist.
    attributes = admin.api().get('attributes', {})
    attributes['allowedProtocolMapperTypesForClientAdministrators'] = 'oidc-audience-mapper'
    admin.api('', 'PUT', {'attributes': attributes})
    admin.api('/clients', 'POST', {
        'clientId': SERVICE, 'protocol': 'openid-connect', 'publicClient': False,
        'serviceAccountsEnabled': True, 'fullScopeAllowed': False,
        'standardFlowEnabled': False, 'directAccessGrantsEnabled': False,
        'implicitFlowEnabled': False, 'defaultClientScopes': ['basic', 'roles'],
        'optionalClientScopes': ['kc-admin-api']})
    path = '/clients/' + admin.client(SERVICE)
    user = admin.api(path + '/service-account-user')['id']
    management = admin.client('realm-management')
    admin.grant(user, 'realm-management', 'manage-clients')
    role = admin.api('/clients/' + management + '/roles/manage-clients')
    admin.api(path + '/scope-mappings/clients/' + management, 'POST', [role])
    return Service(admin.api(path + '/client-secret')['value'])


def delegated_update(admin):
    # The bootstrap account is not used by the maintenance worker.
    admin.api('/clients/' + admin.client(SERVICE), 'DELETE')
    admin.api('', 'PUT', {'adminPermissionsEnabled': True})
    name = 'reports'
    target = admin.client(name)
    worker = SERVICE + '-' + name
    admin.api('/clients', 'POST', {
        'clientId': worker, 'protocol': 'openid-connect', 'publicClient': False,
        'serviceAccountsEnabled': True, 'fullScopeAllowed': False,
        'standardFlowEnabled': False, 'directAccessGrantsEnabled': False,
        'implicitFlowEnabled': False, 'defaultClientScopes': ['basic', 'roles'],
        'optionalClientScopes': ['kc-admin-api']})
    path = '/clients/' + admin.client(worker)
    principal = admin.api(path + '/service-account-user')['id']
    authz = '/clients/' + admin.client('admin-permissions') + '/authz/resource-server'
    admin.api(authz + '/policy/user', 'POST', {
        'name': 'registry-operator', 'logic': 'POSITIVE', 'users': [principal]})
    admin.api(authz + '/permission/scope', 'POST', {
        'name': 'manage-one-application', 'resourceType': 'Clients',
        'scopes': ['view', 'manage'], 'resources': [target], 'policies': ['registry-operator']})
    print('PASS scoped policy provisioned without manage-clients', flush=True)
    service = Service(admin.api(path + '/client-secret')['value'], worker)
    for endpoint, method, body in [
        ('/users?max=1', 'GET', None),
        ('/clients/' + admin.client('records'), 'PUT', {'description': 'denied'}),
        ('/clients', 'POST', {'clientId': 'must-not-create'}),
    ]:
        try:
            service(endpoint, method, body)
        except HTTPError as error:
            require(error.code in (403, 404), f'Expected scoped denial, got HTTP {error.code}')
        else:
            raise AssertionError('Worker can modify out-of-scope resources')
    print('PASS provider denied unrelated clients, creation and user access', flush=True)
    bound = BoundClient(service, name, target)
    spec = json.loads((ROOT / 'registry/reports.json').read_text(encoding='utf-8'))
    spec.update(roles=['access', 'review'], owner='delegated-team')
    changes, approval = preview(bound, spec)
    require([c[0] for c in changes] == ['attribute'], 'Unexpected scoped changes')
    require(apply(bound, spec, approval) == 1 and apply(bound, spec, approval) == 0,
            'Scoped update did not converge')
    print('PASS bound client update and repeat no-op', flush=True)


def run():
    with Stack() as stack:
        stack.compose('up', '-d')
        wait_ready()
        service = provision(stack.admin())
        try:
            service('/users?max=1')
            raise AssertionError('Registry unexpectedly has user access')
        except HTTPError as error:
            require(error.code == 403, f'Expected user access HTTP 403, received {error.code}')
        print('PASS client service forbidden from reading users', flush=True)
        writes = []

        def api(path, method='GET', body=None):
            if method != 'GET':
                writes.append(method)
            try:
                return service(path, method, body)
            except HTTPError as error:
                resource = 'client'
                for kind in ['scope-mappings', 'roles', 'protocol-mappers']:
                    if '/' + kind in path:
                        resource = kind
                        break
                raise AssertionError(f'{method} {resource} HTTP {error.code}') from None

        for name in ['reports', 'reports-desktop']:
            spec = json.loads((ROOT / 'registry' / (name + '.json')).read_text(encoding='utf-8'))
            writes.clear()
            changes, digest = preview(api, spec)
            require(changes and not writes, 'Expected a read-only create preview')
            try:
                apply(api, dict(spec, owner='changed'), digest)
            except ValueError as error:
                require('approved' in str(error) and not writes, 'Unexpected plan failure')
            else:
                raise AssertionError('Stale approval accepted')
            apply(api, spec, digest)
            print('PASS approved creation and role mapping', name, flush=True)
            changed = dict(spec, roles=['access', 'review'], owner='next-team')
            _, digest = preview(api, changed)
            apply(api, changed, digest)
            writes.clear()
            require(apply(api, changed, digest) == 0 and not writes, 'Repeated execution wrote changes')
            print('PASS approved update and zero repeat writes', name, flush=True)
        delegated_update(stack.admin())


if __name__ == '__main__':
    try:
        run()
    except HTTPError as error:
        sys.exit(f'FAIL registry HTTP {error.code}')
    except (AssertionError, ValueError) as error:
        sys.exit(f'FAIL {error}')
    except Exception as error:
        sys.exit('FAIL S3 ' + type(error).__name__)
