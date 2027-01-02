"""Canonical HTTPS origins used by the portal and its reverse proxy."""
from ipaddress import ip_address
import re
from urllib.parse import urlsplit


def https_origin(value):
    if not value.isascii() or not re.fullmatch(r'https://[A-Za-z0-9.\[\]:-]+', value):
        raise ValueError('Expected an HTTPS origin without a path')
    parsed = urlsplit(value)
    host = parsed.hostname
    if not host or parsed.port == 0 or parsed.netloc.endswith(':'):
        raise ValueError('Invalid HTTPS authority')
    try:
        address = ip_address(host)
    except ValueError:
        if (len(host) > 253 or host.split('.')[-1].isdigit()
                or not all(re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', part)
                           for part in host.split('.'))):
            raise ValueError('Expected a DNS name or canonical IP address') from None
        if re.fullmatch(r'(?:0x[a-f0-9]+|[0-9]+)(?:\.(?:0x[a-f0-9]+|[0-9]+))*', host):
            raise ValueError('Non-canonical IP address')
    else:
        if address.is_unspecified or address.is_multicast:
            raise ValueError('Expected a unicast IP address')
        host = f'[{address}]' if address.version == 6 else str(address)
    port = parsed.port or 443
    return f'https://{host}' + (f':{port}' if port != 443 else '')
