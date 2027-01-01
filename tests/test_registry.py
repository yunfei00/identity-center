import json
import unittest
from unittest.mock import Mock

from registry.register import BoundClient, desired, preview, unique_fields, validate
from tests.stack import ROOT


class RegistryTest(unittest.TestCase):
    def setUp(self):
        self.spec = json.loads((ROOT / 'registry/reports.json').read_text(encoding='utf-8'))

    def test_scoped_public_client(self):
        client = desired(validate(self.spec))
        self.assertEqual(client['attributes']['pkce.code.challenge.method'], 'S256')
        self.assertFalse(client['fullScopeAllowed'] or client['directAccessGrantsEnabled'])
        self.assertEqual(client['webOrigins'], [])

    def test_reject_ambiguous_input(self):
        with self.assertRaises(ValueError):
            json.loads('{"owner":"a","owner":"b"}', object_pairs_hook=unique_fields)
        for change in [
            {'client_id': 'realm-management'}, {'client_id': 'client-registry'},
            {'roles': ['access', 'access']}, {'roles': []}, {'roles': ['../admin']},
            {'type': 'service'}, {'secret': 'invalid'}, {'audience': 'reports'},
            {'callback': 'http://127.0.0.1:8183/*'}, {'logout': 'http://127.0.0.1:8182/'},
            {'callback': 'http://127.0.0.1:8183/callback?next=other'},
            {'callback': 'http://127.0.0.1:8183@external.invalid/'},
        ]:
            api = Mock()
            with self.subTest(change=change), self.assertRaises(ValueError):
                preview(api, dict(self.spec, **change))
            api.assert_not_called()

    def test_refuses_to_adopt_an_existing_client(self):
        api = Mock(side_effect=[[{'clientId': 'reports', 'id': 'a'}], {'attributes': {}}])
        with self.assertRaisesRegex(ValueError, 'unmanaged'):
            preview(api, self.spec)
        self.assertEqual(api.call_count, 2)

    def test_scoped_service_never_lists_the_realm(self):
        uuid = '11111111-2222-3333-4444-555555555555'
        api = Mock(return_value={'clientId': 'reports', 'id': uuid})
        bound = BoundClient(api, 'reports', uuid)
        self.assertEqual(bound('/clients?clientId=reports'), [api.return_value])
        api.assert_called_once_with('/clients/' + uuid)
        for path in ['/clients', '/clients/other', '/users', '/clients/' + uuid + '/roles']:
            with self.assertRaises(ValueError):
                bound(path, 'POST', {})
        self.assertEqual(api.call_count, 1)

    def test_scoped_service_rejects_wrong_target(self):
        with self.assertRaises(ValueError):
            BoundClient(Mock(), 'reports', '../other')
        bound = BoundClient(Mock(return_value={'clientId': 'other'}), 'reports',
                            '11111111-2222-3333-4444-555555555555')
        with self.assertRaises(ValueError):
            bound('/clients?clientId=reports')
