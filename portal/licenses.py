"""Online trial licences. No copy of the identity directory or credential material."""
from time import time
from uuid import UUID, uuid4
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from .config import APPS, ISSUER


class Terms(BaseModel):
    model_config = ConfigDict(extra='forbid')
    application: str
    plan: Literal['term', 'subscription']
    days: int = Field(strict=True, ge=1, le=3660)
    seats: int = Field(strict=True, ge=1, le=50)


def initialize(db):
    db.execute('''CREATE TABLE IF NOT EXISTS licences(
        id TEXT PRIMARY KEY, issuer TEXT NOT NULL, subject TEXT NOT NULL,
        application TEXT NOT NULL, plan TEXT NOT NULL, days INTEGER NOT NULL,
        seats INTEGER NOT NULL, expires INTEGER NOT NULL, revoked INTEGER NOT NULL DEFAULT 0)''')
    db.execute('''CREATE UNIQUE INDEX IF NOT EXISTS current_licence
               ON licences(issuer,subject,application) WHERE revoked=0''')
    db.execute('''CREATE TABLE IF NOT EXISTS devices(
        licence TEXT NOT NULL, installation TEXT NOT NULL, created INTEGER NOT NULL,
        PRIMARY KEY(licence,installation))''')


def begin(db):
    # Serialize the capacity check and insertion, even with concurrent browser tabs.
    db.execute('BEGIN IMMEDIATE')
    initialize(db)


def issue(db, uid, terms):
    if terms.application not in APPS:
        raise HTTPException(404)
    begin(db)
    key = (ISSUER, str(uid), terms.application)
    if db.execute('''SELECT id FROM licences WHERE issuer=? AND subject=?
                  AND application=? AND revoked=0''', key).fetchone():
        raise HTTPException(409)
    ref = str(uuid4())
    db.execute('''INSERT INTO licences (id,issuer,subject,application,plan,days,seats,expires)
                  VALUES(?,?,?,?,?,?,?,?)''', (ref, *key, terms.plan, terms.days, terms.seats,
                                               int(time()) + 86400 * terms.days))
    return {'id': ref}


def lookup(db, ref, uid):
    row = db.execute('SELECT * FROM licences WHERE id=? AND issuer=? AND subject=? AND revoked=0',
                     (str(ref), ISSUER, str(uid))).fetchone()
    if not row or row['application'] not in APPS:
        raise HTTPException(404)
    return row


def listing(db, uid):
    initialize(db)
    rows = db.execute('SELECT * FROM licences WHERE issuer=? AND subject=? AND revoked=0',
                      (ISSUER, str(uid))).fetchall()
    return [{**{key: r[key] for key in ('id', 'application', 'plan', 'seats', 'days', 'expires')},
             'name': APPS[r['application']]['name'], 'expired': r['expires'] <= time(),
             'devices': [dict(d) for d in db.execute(
                 'SELECT installation,created FROM devices WHERE licence=? ORDER BY created', (r['id'],))]}
            for r in rows if r['application'] in APPS]


def update(db, uid, ref, action, expected):
    begin(db)
    row = lookup(db, ref, uid)
    if row['expires'] != expected:
        raise HTTPException(409)
    if action == 'revoke':
        db.execute('UPDATE licences SET revoked=1 WHERE id=?', (row['id'],))
        db.execute('DELETE FROM devices WHERE licence=?', (row['id'],))
    elif action == 'renew' and row['plan'] == 'subscription':
        expires = max(int(time()), expected) + row['days'] * 86400
        db.execute('UPDATE licences SET expires=? WHERE id=?', (expires, row['id']))
    else:
        raise HTTPException(409)
    return {'ok': True}


def device(db, uid, ref, installation: UUID, action, grants):
    begin(db)
    row = lookup(db, ref, uid)
    pair = (row['id'], str(installation))
    if action == 'remove':
        db.execute('DELETE FROM devices WHERE licence=? AND installation=?', pair)
        return {'ok': True}
    if row['expires'] <= time() or not {'access', 'manager'}.intersection(
            grants.get(row['application'], [])):
        raise HTTPException(403)
    exists = db.execute('SELECT 1 FROM devices WHERE licence=? AND installation=?', pair).fetchone()
    if not exists:
        if action != 'bind':
            raise HTTPException(403)
        count = db.execute('SELECT count(*) FROM devices WHERE licence=?', (row['id'],)).fetchone()[0]
        if count >= row['seats']:
            raise HTTPException(409)
        db.execute('INSERT INTO devices VALUES(?,?,?)', (*pair, int(time())))
    return {'ok': True, 'application': row['application'], 'expires': row['expires']}
