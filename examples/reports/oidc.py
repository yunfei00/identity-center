"""Local authorization code + S256 example, shared only by the two reports clients."""
import secrets
import time
from urllib.parse import parse_qs, urlsplit

from authlib.integrations.requests_client import OAuth2Session
from authlib.oidc.core import CodeIDToken
import jwt
import requests

ISSUER = 'http://127.0.0.1:8180/realms/work'
SITE = 'http://127.0.0.1:8183'
CALLBACKS = {'reports': SITE + '/callback',
             'reports-desktop': 'http://127.0.0.1:8184/callback'}


def get_json(url):
    with requests.Session() as http:
        http.trust_env = False
        response = http.get(url, timeout=5, allow_redirects=False)
        if response.status_code != 200:
            raise ValueError('Provider unavailable')
        return response.json()


def discover():
    metadata = get_json(ISSUER + '/.well-known/openid-configuration')
    if metadata.get('issuer') != ISSUER:
        raise ValueError('Invalid issuer')
    for key in ['jwks_uri', 'authorization_endpoint', 'token_endpoint']:
        if not metadata[key].startswith(ISSUER + '/'):
            raise ValueError('Unexpected provider endpoint')
    return metadata


def verify(encoded, audience, metadata):
    # Fetch keys from the configured provider, never from the token header.
    header = jwt.get_unverified_header(encoded)
    keys = get_json(metadata['jwks_uri'])['keys']
    signing = [key for key in keys if key.get('use') == 'sig' and key.get('kty') == 'RSA'
               and key.get('alg') == 'RS256' and key.get('kid') == header.get('kid')]
    if len(signing) != 1:
        raise ValueError('Unknown signing key')
    return jwt.decode(encoded, jwt.PyJWK.from_dict(signing[0]).key, algorithms=['RS256'],
                      audience=audience, issuer=ISSUER,
                      options={'require': ['exp', 'iat', 'sub', 'iss', 'aud']})


class Login:
    def __init__(self, client):
        self.client = client
        self.metadata = discover()
        self.verifier = secrets.token_urlsafe(64)
        self.nonce = secrets.token_urlsafe(32)
        self.deadline = time.monotonic() + 120
        self.oauth = OAuth2Session(client, redirect_uri=CALLBACKS[client], scope='openid profile',
                                   token_endpoint_auth_method='none', code_challenge_method='S256')
        self.oauth.trust_env = False
        self.url, self.state = self.oauth.create_authorization_url(
            self.metadata['authorization_endpoint'], code_verifier=self.verifier, nonce=self.nonce)

    def finish(self, path):
        callback = urlsplit(path)
        params = parse_qs(callback.query, keep_blank_values=True)
        if (callback.scheme or callback.netloc or callback.path != '/callback'
                or time.monotonic() >= self.deadline or params.get('state') != [self.state]
                or params.get('iss', [ISSUER]) != [ISSUER] or 'error' in params
                or len(params.get('code', [])) != 1 or not params['code'][0]):
            raise ValueError('Unrecognized authorization response')
        self.deadline = 0
        with self.oauth as oauth:
            tokens = oauth.fetch_token(self.metadata['token_endpoint'],
                                       grant_type='authorization_code', code=params['code'][0],
                                       code_verifier=self.verifier, timeout=8, allow_redirects=False)
        identity = verify(tokens['id_token'], self.client, self.metadata)
        claims = CodeIDToken(identity, jwt.get_unverified_header(tokens['id_token']),
                             params={'nonce': self.nonce, 'client_id': self.client,
                                     'access_token': tokens['access_token']})
        claims.validate()
        if not identity['sub'] or identity.get('nonce') != self.nonce:
            raise ValueError('Invalid identity')
        return (identity['iss'], identity['sub']), tokens['access_token']
