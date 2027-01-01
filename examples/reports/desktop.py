"""Sign in with the system browser. No credentials or refresh tokens are saved."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import time
import webbrowser

import requests

from .oidc import Login, SITE


class Callback(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.headers.get('Host') != '127.0.0.1:8184' or not self.path.startswith('/callback?'):
            self.send_error(404)
            return
        try:
            self.server.result = self.server.login.finish(self.path)
        except Exception:
            self.send_error(400)
            return
        self.send_response(200)
        self.send_header('Content-Type', 'text/plain; charset=utf-8')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.end_headers()
        self.wfile.write('登录成功，可以关闭此页并返回桌面程序。'.encode())


def run(open_browser=webbrowser.open):
    with HTTPServer(('127.0.0.1', 8184), Callback) as server:
        server.login = Login('reports-desktop')
        server.result = None
        if not open_browser(server.login.url):
            raise RuntimeError('Browser launch failed')
        while not server.result:
            server.timeout = server.login.deadline - time.monotonic()
            if server.timeout <= 0:
                raise TimeoutError()
            server.handle_request()
        subject, token = server.result
    with requests.Session() as client:
        client.trust_env = False
        response = client.get(SITE + '/read', headers={'Authorization': 'Bearer ' + token},
                              timeout=10, allow_redirects=False)
        return subject, response.status_code


if __name__ == '__main__':
    try:
        _, status = run()
    except Exception:
        raise SystemExit('未能完成登录，请检查身份服务、回调端口和报表服务。') from None
    print('报表访问已授权' if status == 200 else f'报表访问失败（HTTP {status}）')
