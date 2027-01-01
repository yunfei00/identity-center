import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from .oidc import CALLBACKS, ISSUER, Login
from .registration import definition
from .server import authorize


class ExampleTest(unittest.TestCase):
    @patch('examples.reports.oidc.discover', return_value={'authorization_endpoint': ISSUER + '/auth'})
    def test_browser_binding(self, _):
        for client, redirect in CALLBACKS.items():
            login = Login(client)
            query = parse_qs(urlsplit(login.url).query)
            self.assertEqual(query['response_type'], ['code'])
            self.assertEqual(query['redirect_uri'], definition(client)['redirectUris'])
            self.assertEqual(query['code_challenge_method'], ['S256'])
            self.assertNotIn(login.verifier, login.url)
            self.assertEqual(query['nonce'], [login.nonce])
            self.assertEqual(redirect, query['redirect_uri'][0])
            with patch.object(login.oauth, 'fetch_token') as exchange:
                for path in ['/callback?code=x&state=unrecognized',
                             '/callback?code=x&state=' + login.state + '&iss=invalid',
                             '/callback?code=x&code=y&state=' + login.state,
                             '/elsewhere?code=x&state=' + login.state]:
                    with self.assertRaises(ValueError):
                        login.finish(path)
                exchange.assert_not_called()

    @patch('examples.reports.server.discover')
    @patch('examples.reports.server.verify')
    def test_grants_do_not_cross_client_boundaries(self, verify, _):
        claims = {'typ': 'Bearer', 'azp': 'reports', 'sub': 'synthetic',
                  'resource_access': {'reports': {'roles': ['access']}}}
        verify.return_value = claims
        self.assertEqual(authorize('test'), 200)
        for client, status in [('reports-desktop', 403), ('other', 401)]:
            verify.return_value = dict(claims, azp=client)
            self.assertEqual(authorize('test'), status)
        verify.return_value = dict(claims, typ='ID')
        self.assertEqual(authorize('test'), 401)
