"""Allowlisted operations in one work realm, using only the operator's delegated token."""
from contextlib import contextmanager
import os
from pathlib import Path
import sqlite3
import time
from typing import Annotated, Literal
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from . import licenses, security
from .config import APPS, AUTHORITY, CLIENT, DATA, ISSUER, MANAGEMENT, ROOT

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
Actor = Annotated[security.Session, Depends(security.require_admin)]
DIRECTORY = Path(os.getenv('IC_STATE_DIR', DATA))
DIST = ROOT / 'dist'
DEPARTMENT = 'identity-center.department'
APP_ROLES = {'access', 'manager'}


@app.middleware('http')
async def protect(request, call_next):
    if (request.headers.getlist('host') != [AUTHORITY] or
            (request.url.path.startswith('/api/') and
             request.headers.get('sec-fetch-site', 'same-origin') not in ('same-origin', 'none'))):
        return JSONResponse({'detail': 'Forbidden'}, 403)
    response = await call_next(request)
    response.headers.update({
        'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff',
        'Referrer-Policy': 'no-referrer', 'X-Frame-Options': 'DENY',
        'Content-Security-Policy': "default-src 'self'; img-src 'self' data:; "
                                   "style-src 'self' 'unsafe-inline'; object-src 'none'; "
                                   "frame-ancestors 'none'; base-uri 'none'; form-action 'self'"})
    return response


app.get('/login')(security.login)
app.get('/callback')(security.callback)
app.post('/api/logout')(security.logout)


@app.get('/api/me')
def profile(request: Request):
    session, info = security.current(request)
    roles = info.get('apps', {})
    return {'username': info['preferred_username'], 'name': info.get('name'),
            'email': info.get('email'), 'admin': security.operator(info),
            'account': ISSUER + '/account/', 'csrf': session.csrf,
            'apps': [{**app, 'roles': sorted(APP_ROLES.intersection(roles.get(key, [])))}
                     for key, app in APPS.items() if APP_ROLES.intersection(roles.get(key, []))]}


@contextmanager
def database():
    DIRECTORY.mkdir(mode=0o700, parents=True, exist_ok=True)
    db = sqlite3.connect(DIRECTORY / 'portal.sqlite3', timeout=4)
    try:
        db.row_factory = sqlite3.Row
        with db:
            db.execute('''CREATE TABLE IF NOT EXISTS audit
                       (time INTEGER, actor TEXT, action TEXT, target TEXT, status INTEGER)''')
            yield db
    finally:
        db.close()


@contextmanager
def audit(actor, action, target):
    # Commit intent before issuing the remote request. Interrupted writes remain identifiable.
    with database() as db:
        row = db.execute('INSERT INTO audit VALUES (?,?,?,?,0)',
                         (int(time.time()), actor.sub, action, str(target))).lastrowid
    status = 500
    try:
        yield
        status = 200
    except HTTPException as exc:
        status = exc.status_code
        raise
    finally:
        with database() as db:
            db.execute('UPDATE audit SET status=? WHERE rowid=?', (status, row))


@app.get('/api/audit')
def history(actor: Actor):
    with database() as db:
        return [dict(row) for row in db.execute('SELECT * FROM audit ORDER BY rowid DESC LIMIT 100')]


def public_user(user):
    return {k: user.get(k, '') for k in ('id', 'username', 'firstName', 'lastName',
                                        'email', 'enabled', 'createdTimestamp')}


@app.get('/api/users')
def users(actor: Actor, q: str = Query('', max_length=80), offset: int = Query(0, ge=0)):
    search = {'search': q.strip()} if q.strip() else {}
    rows = actor.api('/users', params={**search, 'first': offset, 'max': 20,
                                       'briefRepresentation': 'true'})
    count = actor.api('/users/count', params=search)
    return {'rows': [public_user(u) for u in rows], 'total': count}


class Input(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)


class Person(Input):
    username: str = Field(pattern=r'^[a-zA-Z0-9][a-zA-Z0-9._-]{1,63}$')
    email: str = Field(max_length=180, pattern=r'^[^@\s]+@[^@\s]+\.[^@\s]+$')
    firstName: str = Field(min_length=1, max_length=64)
    lastName: str = Field(min_length=1, max_length=64)


@app.post('/api/users')
def create(person: Person, actor: Actor):
    with audit(actor, 'user.create', 'work'):
        actor.api('/users', 'POST', json={**person.model_dump(), 'enabled': False,
                                         'emailVerified': False, 'requiredActions': ['UPDATE_PASSWORD']})
    return {'created': True}


def target(actor, uid):
    path = '/users/' + str(uid)
    if str(uid) == actor.sub:
        raise HTTPException(403)
    user = actor.api(path)
    if user.get('serviceAccountClientId') or user['username'].startswith('service-account-'):
        raise HTTPException(403)
    for key in (MANAGEMENT, CLIENT):
        roles = actor.api(path + '/role-mappings/clients/' + client_id(actor, key) + '/composite')
        if roles:
            raise HTTPException(403)
    return path


def client_id(actor, key):
    clients = actor.api('/clients', params={'clientId': key})
    if len(clients) != 1 or clients[0]['clientId'] != key:
        raise HTTPException(404)
    return clients[0]['id']


class Change(Input):
    enabled: StrictBool


@app.put('/api/users/{uid}/status')
def status(uid: UUID, body: Change, actor: Actor):
    with audit(actor, 'user.enable' if body.enabled else 'user.disable', uid):
        path = target(actor, uid)
        actor.api(path, 'PUT', json={'enabled': body.enabled})
        if not body.enabled:
            actor.api(path + '/logout', 'POST')
    return {'enabled': body.enabled}


@app.post('/api/users/{uid}/logout')
def end_sessions(uid: UUID, actor: Actor):
    with audit(actor, 'user.logout', uid):
        actor.api(target(actor, uid) + '/logout', 'POST')
    return {'ok': True}


@app.get('/api/apps')
def applications(actor: Actor):
    result = []
    for item in APPS.values():
        client = actor.api('/clients/' + client_id(actor, item['id']))
        result.append({**item, 'enabled': client['enabled'], 'protocol': client['protocol'],
                       'redirects': client.get('redirectUris', [])})
    return result


def department_list(actor):
    rows = actor.api('/groups', params={'briefRepresentation': 'false', 'max': 200})
    return [{'id': g['id'], 'name': g['name']} for g in rows
            if g.get('attributes', {}).get(DEPARTMENT) == ['v1'] and not g.get('parentId')]


@app.get('/api/departments')
def departments(actor: Actor):
    return department_list(actor)


class Department(Input):
    name: str = Field(min_length=1, max_length=50, pattern=r'^[^/\\\x00-\x1f]+$')


@app.post('/api/departments')
def new_department(body: Department, actor: Actor):
    with audit(actor, 'department.create', 'work'):
        actor.api('/groups', 'POST', json={'name': body.name, 'attributes': {DEPARTMENT: ['v1']}})
    return {'ok': True}


@app.put('/api/users/{uid}/departments/{gid}')
def member(uid: UUID, gid: UUID, body: Change, actor: Actor):
    with audit(actor, 'department.join' if body.enabled else 'department.leave', uid):
        path = target(actor, uid)
        group = actor.api('/groups/' + str(gid))
        if (group.get('attributes', {}).get(DEPARTMENT) != ['v1'] or group.get('parentId')
                or group.get('realmRoles') or group.get('clientRoles')):
            raise HTTPException(403)
        memberships = actor.api('/groups/' + str(gid) + '/role-mappings')
        if memberships.get('realmMappings') or memberships.get('clientMappings'):
            raise HTTPException(403)
        actor.api(path + '/groups/' + str(gid), 'PUT' if body.enabled else 'DELETE')
    return {'ok': True}


@app.get('/api/users/{uid}/access')
def access(uid: UUID, actor: Actor):
    path = '/users/' + str(uid)
    mappings = actor.api(path + '/role-mappings').get('clientMappings', {})
    roles = {key: [r['name'] for r in mappings.get(key, {}).get('mappings', [])
                   if r['name'] in APP_ROLES] for key in APPS}
    return {'roles': roles, 'departments': [g['id'] for g in actor.api(path + '/groups')]}


@app.put('/api/users/{uid}/apps/{key}/{role}')
def set_access(uid: UUID, key: str, role: Literal['access', 'manager'], body: Change, actor: Actor):
    if key not in APPS:
        raise HTTPException(404)
    with audit(actor, f'role.{"grant" if body.enabled else "remove"}.{key}.{role}', uid):
        path = target(actor, uid)
        cid = client_id(actor, key)
        definition = actor.api(f'/clients/{cid}/roles/{role}')
        if (definition['name'] != role or definition.get('composite')
                or definition.get('containerId') != cid or not definition.get('clientRole')):
            raise HTTPException(403)
        actor.api(path + '/role-mappings/clients/' + cid, 'POST' if body.enabled else 'DELETE',
                  json=[definition])
    return {'ok': True}


@app.get('/api/users/{uid}/licenses')
def issued(uid: UUID, actor: Actor):
    with database() as db:
        return licenses.listing(db, uid)


@app.post('/api/users/{uid}/licenses')
def issue(uid: UUID, body: licenses.Terms, actor: Actor):
    with audit(actor, 'license.issue', uid):
        target(actor, uid)
        with database() as db:
            return licenses.issue(db, uid, body)


class Renewal(Input):
    expires: int = Field(strict=True, gt=0)


@app.post('/api/users/{uid}/licenses/{ref}/{action}')
def modify(uid: UUID, ref: UUID, action: Literal['renew', 'revoke'], body: Renewal, actor: Actor):
    with audit(actor, 'license.' + action, ref):
        target(actor, uid)
        with database() as db:
            return licenses.update(db, uid, ref, action, body.expires)


@app.get('/api/me/licenses')
def personal_licenses(request: Request):
    actor, _ = security.current(request)
    with database() as db:
        return licenses.listing(db, actor.sub)


@app.post('/api/me/licenses/{ref}/devices/{installation}/{action}')
def personal_device(ref: UUID, installation: UUID, action: Literal['bind', 'remove', 'check'],
                    request: Request):
    actor, info = security.current(request)
    with audit(actor, 'device.' + action, ref), database() as db:
        return licenses.device(db, actor.sub, ref, installation, action, info.get('apps', {}))


@app.get('/')
def home():
    return FileResponse(DIST / 'index.html')


app.mount('/assets', StaticFiles(directory=DIST / 'assets', check_dir=False))


if __name__ == '__main__':
    import uvicorn
    from .config import PORT
    uvicorn.run(app, host='127.0.0.1', port=PORT, access_log=False, proxy_headers=False)
