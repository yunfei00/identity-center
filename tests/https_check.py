"""HTTPS portal unit checks, separate from the Docker-free base contract tests."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from deploy.portal_edge import render
from portal.origins import https_origin


class SharedPortal(unittest.TestCase):
    def test_origins(self):
        for url in ['https://192.168.1.20', 'https://203.0.113.25:18443',
                    'https://id.office.example', 'https://[fd00::10]:8443']:
            self.assertEqual(https_origin(url), url)
        self.assertEqual(https_origin('https://ID.office.example:443'), 'https://id.office.example')

    def test_reject_unsafe_origins(self):
        for url in ['', 'http://10.0.0.5', 'https://office.example/path', 'https://office.example?',
                    'https://a#b', 'https://u:p@host', 'https://127.1', 'https://012.0.0.1',
                    'https://0.0.0.0', 'https://[::]', 'https://0x7f000001',
                    'https://host:65536', 'https://one\n.invalid', 'https://foo:0', 'https://*']:
            with self.subTest(url=url), self.assertRaises(ValueError):
                https_origin(url)

    def test_edge(self):
        edge = render('https://192.168.1.20:8443', '/srv/tls')
        self.assertIn('listen 8443 ssl default_server;', edge)
        self.assertIn('proxy_set_header X-Forwarded-Port "8443"', edge)
        self.assertIn('proxy_set_header Host "192.168.1.20:8443"', edge)
        self.assertNotIn('/admin/', edge)
        self.assertNotIn('master', edge)
        self.assertIn('location / { return 404; }', edge)
        self.assertNotIn('default_server', render('https://id.example', '/srv/certs'))
        for path in ('/srv/a;bad', '/tmp/../ssl', 'relative'):
            with self.assertRaises(ValueError):
                render('https://office.example', path)
        with self.assertRaises(ValueError):
            render('https://office.example:18445', '/srv/certs')

    def test_https_flow(self):
        # Isolate module-level configuration from the other tests' local portal.
        script = """
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from portal import config as c, security as s
import time
assert c.SITE == 'https://192.168.1.20:8443' and not c.APPS
assert c.ISSUER == c.SITE + '/realms/work'
assert c.ADMIN.startswith('http://127.0.0.1:18440/')
assert c.BACKCHANNEL.startswith('http://127.0.0.1:18440/')
assert c.PROXY_HEADERS['Host'] == c.AUTHORITY == '192.168.1.20:8443'
assert c.PROXY_HEADERS['X-Forwarded-Proto']=='https'
with patch('pathlib.Path.read_text', return_value='synthetic'):
    r = s.login()
assert r.headers['location'].startswith(c.PROTOCOL+'auth?')
q = parse_qs(urlsplit(r.headers['location']).query)
assert q['redirect_uri']==[c.SITE+'/callback'] and q['code_challenge_method']==['S256']
cookie = r.headers['set-cookie']
assert cookie.startswith('__Host-ic-flow=') and 'Secure' in cookie and 'HttpOnly' in cookie
with patch.object(s, 'exchange', return_value=s.Session(time.time()+300,'test','test')):
    values = s.callback(None).headers.getlist('set-cookie')
assert len(values)==2 and values[1].startswith('__Host-ic-session=')
assert all('Path=/' in v and 'HttpOnly' in v and 'Secure' in v and 'Domain=' not in v for v in values)
"""
        env = {k: v for k,v in os.environ.items() if not k.startswith('IC_')}
        env.update(IC_PUBLIC_ORIGIN='https://192.168.1.20:8443', IC_KC_PORT='18440', IC_PORT='18445')
        subprocess.run([sys.executable, '-c', script], env=env, check=True)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'apps.json'
            p.write_text('[{"id":"one","url":"http://127.0.0.1:8181/"}]')
            env['IC_APPS_FILE'] = str(p)
            result = subprocess.run([sys.executable, '-c', 'import portal.config'], env=env,
                                    capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b'ValueError', result.stderr)
