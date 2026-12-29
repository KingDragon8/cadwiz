# SPDX-License-Identifier: LGPL-2.1-or-later
"""Numeric, authenticated local IPC needs neither LAN names nor web proxies."""
import json
import secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from socketserver import TCPServer
import urllib.request
import urllib.error
from urllib.parse import urlsplit


class LoopbackHTTPServer(ThreadingHTTPServer):
    def server_bind(self):
        if self.server_address[0] != '127.0.0.1':
            raise ValueError('CADWiz IPC must bind numeric IPv4 loopback only')
        # HTTPServer.server_bind resolves a display-only fully qualified name.
        # Keep the actual numeric identity instead; do not consult LAN/DNS.
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


#: A request longer than this is not one CADWiz sends.
MAX_BODY_BYTES = 64 * 1024 * 1024


class PrivateHandler(BaseHTTPRequestHandler):
    """Answers only CADWiz's own connector: never a web page, never without the token.

    A web page the user has open can send requests to programs on their computer. The
    browser marks those with an Origin, and a page that disguises its own address as
    this computer still sends its own name as the Host. Either one is refused, before
    the token is looked at or the request is read."""

    token = ''
    timeout = 60

    def log_message(self, *_args):
        return

    def refused(self) -> bool:
        host = '%s:%s' % self.server.server_address[:2]
        given = str(self.headers.get('X-CADWiz-Token') or '').encode('utf-8', 'replace')
        if (self.headers.get('Origin') is not None or self.headers.get_all('Host') != [host]
                or not self.token or not secrets.compare_digest(given, self.token.encode())):
            self.close_connection = True
            self.send_error(403)
            return True
        return False

    def body(self):
        """The JSON sent, or None after answering that it was not usable."""
        try:
            length = int(self.headers.get('Content-Length') or 0)
            if not 0 <= length <= MAX_BODY_BYTES:
                raise ValueError('length')
            value = json.loads(self.rfile.read(length) or b'{}')
            if not isinstance(value, dict):
                raise ValueError('not an object')
            return value
        except (ValueError, RecursionError):
            self.close_connection = True
            self.send_error(400)
            return None

    def answer(self, value, code=200):
        data = json.dumps(value, default=str).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_args, **_kwargs):
        return None


class _LoopbackOnly(urllib.request.BaseHandler):
    handler_order = 0

    def default_open(self, request):
        parsed = urlsplit(request.full_url)
        if (parsed.scheme != 'http' or parsed.hostname != '127.0.0.1'
                or parsed.username is not None or parsed.password is not None
                or parsed.port is None or not 1 <= parsed.port <= 65535):
            raise urllib.error.URLError('CADWiz IPC accepts numeric loopback HTTP endpoints only')
        return None


def opener():
    # These clients address only 127.0.0.1. Do not inherit a system/global
    # proxy or forward a local authentication token through a redirect.
    return urllib.request.build_opener(urllib.request.ProxyHandler({}), _LoopbackOnly(), _NoRedirect())
