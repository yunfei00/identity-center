"""Print public OIDC client settings for review. Does not contact the server."""
import json
import sys

from .oidc import CALLBACKS


def definition(client):
    return {
        'clientId': client, 'enabled': True, 'protocol': 'openid-connect',
        'publicClient': True, 'standardFlowEnabled': True,
        'directAccessGrantsEnabled': False, 'implicitFlowEnabled': False,
        'serviceAccountsEnabled': False, 'fullScopeAllowed': False,
        'redirectUris': [CALLBACKS[client]], 'webOrigins': [],
        'attributes': {'pkce.code.challenge.method': 'S256'},
        'defaultClientScopes': ['basic', 'profile', 'roles'], 'optionalClientScopes': [],
        'protocolMappers': [{
            'name': 'api-audience', 'protocol': 'openid-connect',
            'protocolMapper': 'oidc-audience-mapper',
            'config': {'included.custom.audience': 'reports-api',
                       'id.token.claim': 'false', 'access.token.claim': 'true'}
        }]
    }


if __name__ == '__main__':
    print(json.dumps(definition(sys.argv[1]), indent=2))
