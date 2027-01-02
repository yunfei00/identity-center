"""Generate an HTTPS virtual host. Only the configured origin is authoritative."""
import argparse
from ipaddress import ip_address
import re
from urllib.parse import urlsplit

from portal.origins import https_origin


def render(origin, cert_dir, kc_port=18440, portal_port=18445):
    site = https_origin(origin)
    url = urlsplit(site)
    host, authority, port = url.hostname, url.netloc, url.port or 443
    if (not re.fullmatch(r'/[a-zA-Z0-9_./-]+', cert_dir) or '..' in cert_dir
            or not all(1024 <= n <= 65535 for n in [kc_port, portal_port])
            or len({kc_port, portal_port, port}) != 3):
        raise ValueError('Invalid certificate directory or port collision')
    try:
        addr = ip_address(host)
    except ValueError:
        listen = f'{port} ssl'
    else:
        # Most browsers omit SNI for literal IPs. Keep named SNI sites intact.
        if addr.version == 6:
            host = f'[{host}]'
        listen = f'{"[::]:" if addr.version == 6 else ""}{port} ssl default_server'
    return f"""# Include once in the nginx http context. Keep key material outside the tree.
limit_req_zone $binary_remote_addr zone=identity_login_{port}:1m rate=5r/s;
server {{
    listen {listen};
    server_name {host};
    server_tokens off;
    ssl_certificate {cert_dir}/fullchain.pem;
    ssl_certificate_key {cert_dir}/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    access_log off;
    error_log /dev/null emerg;
    client_max_body_size 1m;
    limit_req_status 429;
    if ($http_host != "{authority}") {{ return 421; }}
    # Reject path normalization ambiguities before forwarding any original URI.
    if ($request_uri ~ "^[^?]*(%|;|\\\\\\\\|/[.][.]?(/|[?]|$)|//)") {{ return 400; }}
    proxy_http_version 1.1;
    proxy_buffer_size 32k;
    proxy_buffers 8 32k;
    proxy_set_header Host "{authority}";
    proxy_set_header X-Forwarded-Host "{authority}";
    proxy_set_header X-Forwarded-Port "{port}";
    proxy_set_header X-Forwarded-Proto https;
    proxy_set_header X-Forwarded-For $remote_addr;
    proxy_set_header X-Forwarded-Prefix "";
    proxy_set_header Forwarded "";
    proxy_set_header Connection "";
    proxy_redirect off;
    location ~ ^/realms/work/(login-actions/|protocol/openid-connect/(auth|token)($|/)) {{
        limit_req zone=identity_login_{port} burst=24 nodelay;
        proxy_pass http://127.0.0.1:{kc_port};
    }}
    location ~ ^/realms/work/(account(/|$)|protocol/openid-connect/|[.]well-known/openid-configuration$) {{
        proxy_pass http://127.0.0.1:{kc_port};
    }}
    location ^~ /resources/ {{
        proxy_pass http://127.0.0.1:{kc_port};
    }}
    location = /login {{
        limit_req zone=identity_login_{port} burst=12 nodelay;
        proxy_pass http://127.0.0.1:{portal_port};
    }}
    location ~ ^/($|callback$|api/|assets/) {{
        proxy_pass http://127.0.0.1:{portal_port};
    }}
    location / {{ return 404; }}
}}
"""


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('origin')
    parser.add_argument('cert_dir')
    parser.add_argument('--kc-port', type=int, default=18440)
    parser.add_argument('--portal-port', type=int, default=18445)
    print(render(**vars(parser.parse_args())), end='')
