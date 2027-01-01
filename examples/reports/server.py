"""Standalone reports web client and read-only resource server for local testing."""
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, HTTPServer
import secrets
import time
from urllib.parse import urlsplit

import jwt
import requests

from .oidc import CALLBACKS, Login, SITE, discover, verify


def authorize(token):
    if not token:
        return 401
    try:
        payload = verify(token, 'reports-api', discover())
    except requests.RequestException:
        return 503
    except (jwt.PyJWTError, ValueError, KeyError, TypeError):
        return 401
    client = payload.get('azp')
    if payload.get('typ') != 'Bearer' or client not in CALLBACKS or not payload['sub']:
        return 401
    roles = payload.get('resource_access', {}).get(client, {}).get('roles', [])
    return 200 if isinstance(roles, list) and 'access' in roles else 403


class Reports(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # Suppress access logs, including the callback query string.

    def reply(self, status, message='', redirect=None, cookie=None):
        self.send_response(status)
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('Content-Type', 'text/plain; charset=utf-8')
        if redirect:
            self.send_header('Location', redirect)
        if cookie is not None:
            ttl = 120 if cookie else 0
            self.send_header('Set-Cookie', f'report_login={cookie}; Path=/callback; '
                             f'HttpOnly; SameSite=Lax; Max-Age={ttl}')
        self.end_headers()
        self.wfile.write(message.encode())

    def do_GET(self):
        if self.headers.get('Host') != urlsplit(SITE).netloc:
            return self.reply(400)
        path = urlsplit(self.path).path
        if path == '/read':
            auth = self.headers.get('Authorization', '')
            status = authorize(auth[7:] if auth.startswith('Bearer ') else None)
            return self.reply(status, '报表访问已授权' if status == 200 else '访问被拒绝')
        if path == '/':
            pending = self.server.pending
            for key in list(pending):
                if pending[key].deadline <= time.monotonic():
                    pending.pop(key)
            if len(pending) >= 32:
                return self.reply(429)
            key = secrets.token_urlsafe(32)
            try:
                pending[key] = Login('reports')
            except Exception:
                return self.reply(503, '身份中心暂不可用')
            return self.reply(302, redirect=pending[key].url, cookie=key)
        if path == '/callback':
            try:
                cookie = SimpleCookie(self.headers.get('Cookie', ''))['report_login'].value
                _, token = self.server.pending.pop(cookie).finish(self.path)
                status = authorize(token)
            except Exception:
                return self.reply(401, '登录验证失败', cookie='')
            return self.reply(status, '报表访问已授权' if status == 200 else '访问被拒绝', cookie='')
        self.reply(404)


def make_server():
    server = HTTPServer(('127.0.0.1', 8183), Reports)
    server.pending = {}
    return server


if __name__ == '__main__':
    with make_server() as app:
        print('报表接入示例 ' + SITE)
        app.serve_forever()
