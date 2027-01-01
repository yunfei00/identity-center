"""Interactive Windows URI association smoke test, without any identity data."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import os
import secrets
import time
import webbrowser


class Probe(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.headers.get('Host') != '127.0.0.1:8184' or self.path != self.server.path:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.end_headers()
        self.wfile.write(('<!doctype html><html lang="zh-CN"><meta charset="utf-8">'
                          '<title>Identity Center · 回调验证</title>'
                          '<main style="font:18px system-ui;margin:12vh auto;max-width:32em">'
                          '<h1>系统浏览器回调成功</h1><p>Identity Center 已收到本机测试请求。'
                          '没有使用账号或密码，可以关闭此页。</p></main></html>').encode())
        self.server.done = True


if __name__ == '__main__':
    if os.name != 'nt' or os.getenv('BROWSER'):
        raise SystemExit('Requires Windows with no BROWSER override')
    with HTTPServer(('127.0.0.1', 8184), Probe) as server:
        server.path = '/callback?probe=' + secrets.token_urlsafe(18)
        server.done = False
        deadline = time.monotonic() + 30
        if not webbrowser.open('http://127.0.0.1:8184' + server.path):
            raise SystemExit('FAIL default browser launch')
        while not server.done:
            server.timeout = deadline - time.monotonic()
            if server.timeout <= 0:
                raise SystemExit('FAIL loopback request timed out')
            server.handle_request()
        print('PASS Windows default HTTP browser reached loopback callback')
