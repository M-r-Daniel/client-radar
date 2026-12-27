"""Portable, loopback-only preview. Does not replace or attach to AgencyRadar."""
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import argparse
import json
from pathlib import Path

from .discovery import plan_page, review_opportunity
from .registry import catalog
from .public_workbench3 import run_workbench

STATIC = Path(__file__).with_name('static')


def make_server(port=8769):
    class Handler(BaseHTTPRequestHandler):
        server_version = 'ClientRadar'
        def log_message(self, *_):
            pass
        def permitted(self):
            host = self.headers.get('Host', '')
            port = self.server.server_port
            return host == f'127.0.0.1:{port}' and self.headers.get('Origin') in (None, f'http://{host}')
        def write(self, value, status=200, mime='application/json; charset=utf-8'):
            blob = value if isinstance(value, bytes) else json.dumps(value, ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header('Content-Type', mime)
            self.send_header('Content-Length', str(len(blob)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Content-Security-Policy', "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Referrer-Policy', 'no-referrer')
            self.end_headers()
            self.wfile.write(blob)
        def do_GET(self):
            if not self.permitted():
                return self.write({'error':'local origin only'}, 403)
            if self.path == '/api/sources':
                return self.write(catalog())
            if self.path == '/api/workbench':
                return self.write(run_workbench('catalog',{}))
            names = {'/': ('index.html','text/html'), '/app.js': ('app.js','text/javascript'),
                     '/style.css': ('style.css','text/css'), '/i18n.js': ('i18n.js','text/javascript')}
            if self.path not in names:
                return self.write({'error':'unknown route'}, 404)
            name, mime = names[self.path]
            self.write((STATIC / name).read_bytes(), mime=mime+'; charset=utf-8')
        def do_POST(self):
            if not self.permitted():
                return self.write({'error':'local origin only'}, 403)
            if self.path not in ('/api/plan', '/api/plan-page', '/api/review', '/api/workbench'):
                return self.write({'error':'unknown route'}, 404)
            if self.headers.get_content_type() != 'application/json':
                return self.write({'error':'JSON required'}, 415)
            try:
                n = int(self.headers.get('Content-Length', '0'))
                if not 0 < n <= (70000 if self.path == '/api/workbench' else 8192):
                    return self.write({'error':'request limit'}, 413)
                self.connection.settimeout(8)
                data = json.loads(self.rfile.read(n))
                if not isinstance(data, dict):
                    raise ValueError()
                if self.path in ('/api/plan', '/api/plan-page'):
                    page = plan_page(data.get('mode'), data.get('countries', ['IQ']),
                        city=data.get('city',''), sector=data.get('sector',''), service=data.get('service','website'),
                        languages=data.get('languages', ['ar','ckb','en']), sources=data.get('sources'),
                        max_plans=data.get('limit',24), cursor=data.get('cursor',0))
                    page['queries'] = [asdict(q) for q in page['queries']]
                    out = page if self.path == '/api/plan-page' else page['queries']
                elif self.path == '/api/workbench':
                    if set(data) != {'action','inputs'}:
                        raise ValueError('invalid operation envelope')
                    out = run_workbench(data['action'],data['inputs'])
                else:
                    out = review_opportunity(data)
            except (TypeError, ValueError, OverflowError, TimeoutError, OSError):
                return self.write({'error':'حقول غير صالحة'}, 400)
            self.write(out)
    return ThreadingHTTPServer(('127.0.0.1', port), Handler)


def main():
    arg = argparse.ArgumentParser()
    arg.add_argument('--port', type=int, default=8769)
    with make_server(arg.parse_args().port) as server:
        print(f'http://127.0.0.1:{server.server_port}', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
