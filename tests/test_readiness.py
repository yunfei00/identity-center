import io
import json
import unittest
from unittest.mock import patch

from check_ready import ISSUER, check, local, wait_ready


def response(data):
    return io.BytesIO(json.dumps(data).encode())


class DiscoveryTest(unittest.TestCase):
    def setUp(self):
        self.document = {'issuer': ISSUER, **{
            key: ISSUER + '/protocol/openid-connect/' + path
            for key, path in [('authorization_endpoint', 'auth'),
                              ('token_endpoint', 'token'), ('jwks_uri', 'certs')]
        }}

    def test_invalid_metadata_stops_before_key_fetch(self):
        for field in self.document:
            with self.subTest(field=field), patch.object(local, 'open') as request:
                request.return_value = response({**self.document, field: ISSUER + '/incorrect'})
                with self.assertRaises(ValueError):
                    wait_ready()
                request.assert_called_once()

    def test_missing_signing_material(self):
        with patch.object(local, 'open', side_effect=[
                response(self.document), response({'keys': [{'use': 'sig', 'alg': 'RS256'}]})]):
            with self.assertRaisesRegex(ValueError, 'RS256'):
                check()

    def test_retry_during_server_startup(self):
        keys = [{'use': 'sig', 'alg': 'RS256', 'kid': 'active', 'kty': 'RSA',
                 'n': 'test', 'e': 'test'}]
        with patch('check_ready.time.sleep') as pause, patch.object(local, 'open', side_effect=[
                ConnectionResetError(), response(self.document), response({'keys': keys})]):
            self.assertEqual(wait_ready(), {'active'})
            pause.assert_called_once()
