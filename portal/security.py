"""Single-process server-side sessions. Nothing from the token endpoint reaches JS."""
from dataclasses import dataclass, field
import os
from pathlib import Path
from secrets import compare_digest, token_urlsafe
from threading import Lock
import time
from urllib.parse import urlencode

from authlib.integrations.requests_client import OAuth2Session
from authlib.oidc.core import CodeIDToken
from fastapi import HTTPException, Request
from fastapi.responses import RedirectResponse
import jwt
import requests

from .config import (ADMIN, AUDIENCE, BACKCHANNEL, CALLBACK, CLIENT, DATA, HTTPS,
                     ISSUER, PERMISSIONS, PORT, PROTOCOL, PROXY_HEADERS, SITE)


def fetch(url, *, method='GET', bearer=None, **kwargs):
    with requests.Session() as http:
        http.trust_env = False
        http.headers.update(PROXY_HEADERS)
        if bearer:
            http.headers['Authorization'] = 'Bearer ' + bearer
        try:
            response = http.request(method, url, allow_redirects=False, timeout=6, **kwargs)
            if not 200 <= response.status_code < 300:
                code = response.status_code
                raise HTTPException(code if code in (400, 401, 403, 404, 409) else 503)
            return response.json() if response.content else None
        except (requests.RequestException, ValueError):
            raise HTTPException(503) from None


def verify(encoded, audience):
    header = jwt.get_unverified_header(encoded)
    keys = fetch(BACKCHANNEL + 'certs')['keys']
    key, = [k for k in keys if k.get('kid') == header.get('kid') and k.get('use') == 'sig'
            and k.get('kty') == 'RSA' and k.get('alg') == 'RS256']
    body = jwt.decode(encoded, jwt.PyJWK.from_dict(key).key, algorithms=['RS256'],
                      audience=audience, issuer=ISSUER,
                      options={'require': ['sub', 'iss', 'exp', 'iat', 'aud', 'azp']})
    if body['azp'] != CLIENT or not body['sub']:
        raise ValueError('Wrong client')
    return body


@dataclass
class Flow:
    expires: float
    state: str
    nonce: str
    verifier: str


@dataclass
class Session:
    expires: float
    token: str
    sub: str
    csrf: str = field(default_factory=lambda: token_urlsafe(32))

    def api(self, path, method='GET', **kwargs):
        return fetch(ADMIN + path, method=method, bearer=self.token, **kwargs)


class Store:
    def __init__(self, limit):
        self.lock = Lock()
        self.items = {}
        self.limit = limit

    def insert(self, item):
        with self.lock:
            now = time.time()
            self.items = {k: v for k, v in self.items.items() if v.expires > now}
            if len(self.items) >= self.limit:
                raise HTTPException(429)
            key = token_urlsafe(32)
            self.items[key] = item
            return key

    def lookup(self, key, pop=False):
        with self.lock:
            item = self.items.pop(key, None) if pop else self.items.get(key)
            if not item or item.expires <= time.time():
                raise HTTPException(401)
            return item


flows, sessions = Store(256), Store(512)
COOKIE = '__Host-ic-session' if HTTPS else 'ic_session_' + str(PORT)
PENDING = '__Host-ic-flow' if HTTPS else 'ic_flow_' + str(PORT)
FLOW_PATH = '/' if HTTPS else '/callback'


def client():
    secret = Path(os.getenv('IC_SECRET_FILE', DATA / 'client.secret')).read_text().strip()
    oauth = OAuth2Session(CLIENT, secret, redirect_uri=CALLBACK, code_challenge_method='S256',
                          scope='openid profile email kc-admin-api',
                          token_endpoint_auth_method='client_secret_basic')
    oauth.trust_env = False
    oauth.headers.update(PROXY_HEADERS)
    return oauth


def login():
    nonce, verifier = token_urlsafe(32), token_urlsafe(64)
    with client() as oauth:
        url, state = oauth.create_authorization_url(PROTOCOL + 'auth', nonce=nonce,
                                                    code_verifier=verifier)
    ticket = flows.insert(Flow(time.time() + 180, state, nonce, verifier))
    response = RedirectResponse(url, 303)
    response.set_cookie(PENDING, ticket, max_age=180, httponly=True, secure=HTTPS,
                        samesite='lax', path=FLOW_PATH)
    return response


def exchange(request):
    flow = flows.lookup(request.cookies.get(PENDING), pop=True)
    params = request.query_params
    if (params.getlist('state') != [flow.state] or params.getlist('iss') != [ISSUER]
            or 'error' in params or len(params.getlist('code')) != 1 or not params['code']):
        raise ValueError('Unrecognized flow')
    with client() as oauth:
        result = oauth.fetch_token(BACKCHANNEL + 'token', grant_type='authorization_code',
                                   code=params['code'], code_verifier=flow.verifier,
                                   timeout=8, allow_redirects=False)
    token = result['access_token']
    identity = verify(result['id_token'], CLIENT)
    claims = CodeIDToken(identity, jwt.get_unverified_header(result['id_token']),
                         params={'nonce': flow.nonce, 'client_id': CLIENT, 'access_token': token})
    claims.validate()
    access = verify(token, AUDIENCE)
    if (identity['nonce'] != flow.nonce or identity['sub'] != access['sub']
            or access.get('typ') != 'Bearer' or identity['sid'] != access['sid']):
        raise ValueError('Inconsistent identity')
    return Session(access['exp'], token, access['sub'])


def callback(request: Request):
    try:
        session = exchange(request)
    except Exception:
        # Never put the code, token, callback URL or upstream messages into logs.
        return RedirectResponse('/?error=login', 303)
    response = RedirectResponse('/', 303)
    response.delete_cookie(PENDING, path=FLOW_PATH, secure=HTTPS, httponly=True)
    response.set_cookie(COOKIE, sessions.insert(session), httponly=True, secure=HTTPS, samesite='lax',
                        max_age=max(1, int(session.expires-time.time())))
    return response


def session_for(request: Request):
    session = sessions.lookup(request.cookies.get(COOKIE))
    if request.method != 'GET':
        value = request.headers.get('x-ic-csrf', '')
        if (request.headers.get('origin') != SITE or not value.isascii()
                or not compare_digest(value, session.csrf)):
            raise HTTPException(403)
    return session


def current(request: Request):
    session = session_for(request)
    info = fetch(BACKCHANNEL + 'userinfo', bearer=session.token)
    if info.get('sub') != session.sub:
        raise HTTPException(401)
    return session, info


def operator(info):
    return ('operator' in info.get('portalRoles', [])
            and set(PERMISSIONS) <= set(info.get('permissions', [])))


def require_admin(request: Request):
    session, info = current(request)
    if not operator(info):
        raise HTTPException(403)
    return session


def logout(request: Request):
    session_for(request)
    sessions.lookup(request.cookies.get(COOKIE), pop=True)
    from fastapi.responses import JSONResponse
    url = PROTOCOL + 'logout?' + urlencode({'client_id': CLIENT, 'post_logout_redirect_uri': SITE + '/'})
    response = JSONResponse({'redirect': url})
    response.delete_cookie(COOKIE, secure=HTTPS, httponly=True)
    return response
