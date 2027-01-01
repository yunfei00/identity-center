import unittest, tempfile, json
from pathlib import Path
from init import initialize
ROOT=Path(__file__).resolve().parents[1]
R=json.loads((ROOT/'bootstrap/work-realm.json').read_text())
class ConfigTest(unittest.TestCase):
    def test_credentials(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'.env'
            self.assertTrue(initialize(p))
            first=p.read_bytes()
            self.assertFalse(initialize(p))
            self.assertEqual(first,p.read_bytes())
            keys=dict(line.split('=',1) for line in first.decode().splitlines())
            self.assertNotEqual(keys['DB_PASS'],keys['ADMIN_PASS'])
    def test_no_users(self):
        self.assertFalse(R.get('users'))
        self.assertFalse(R['registrationAllowed'])
        self.assertNotEqual(R['realm'],'master')
    def test_clients(self):
        self.assertEqual({c['clientId'] for c in R['clients']},{'catalog','records'})
        for c in R['clients']:
            self.assertTrue(c['publicClient'] and c['standardFlowEnabled'])
            self.assertEqual(c['attributes']['pkce.code.challenge.method'],'S256')
            for k in ['implicitFlowEnabled','directAccessGrantsEnabled','serviceAccountsEnabled','fullScopeAllowed']:
                self.assertFalse(c[k])
            self.assertNotIn('secret',c)
    def test_origins(self):
        for c in R['clients']:
            base='http://127.0.0.1:'+{'catalog':'8181','records':'8182'}[c['clientId']]
            self.assertEqual(c['redirectUris'],[base+'/'])
            self.assertEqual(c['webOrigins'],[base])
            self.assertEqual(c['attributes']['post.logout.redirect.uris'],base+'/')
    def test_audiences(self):
        for c in R['clients']:
            app=c['clientId']
            mapping=c['protocolMappers'][0]['config']
            self.assertEqual(mapping['included.custom.audience'],app+'-api')
            self.assertEqual(mapping['id.token.claim'],'false')
            self.assertEqual(R['clientScopeMappings'][app],[{'client':app,'roles':['access','manager']}])
            self.assertEqual({r['name'] for r in R['roles']['client'][app]},{'access','manager'})
