"""Standalone checks require the portal environment, not the base-only S0 job."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from uuid import uuid4

from fastapi import HTTPException
from portal import licenses, server


class Licences(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        state = patch.object(server, 'DIRECTORY', Path(work.name))
        state.start()
        self.addCleanup(state.stop)
        self.person = uuid4()
        terms = licenses.Terms(application='catalog', plan='term', days=1, seats=1)
        with server.database() as db:
            self.ref = licenses.issue(db, self.person, terms)['id']
        with server.database() as db:
            self.expires = licenses.listing(db, self.person)[0]['expires']

    def bind(self, device, roles=('access',)):
        try:
            with server.database() as db:
                licenses.device(db, self.person, self.ref, device, 'bind', {'catalog': roles})
            return 200
        except HTTPException as error:
            return error.status_code

    def test_one_seat_under_contention(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(self.bind, [uuid4() for _ in range(4)]))
        self.assertEqual(sorted(results), [200, 409, 409, 409])

    def test_expiry_and_withdrawal(self):
        installation = uuid4()
        self.assertEqual(self.bind(installation), 200)
        self.assertEqual(self.bind(installation, ()), 403)
        with patch('portal.licenses.time', return_value=self.expires):
            self.assertEqual(self.bind(installation), 403)
        with self.assertRaises(HTTPException) as error, server.database() as db:
            licenses.update(db, self.person, self.ref, 'renew', self.expires)
        self.assertEqual(error.exception.status_code, 409)
