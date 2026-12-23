"""Risk-only upstream read API, isolated from legacy CFamily/persistence routes."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
from urllib.parse import parse_qs, unquote, urlsplit

from .core import verify_bundle

FILE_RISK_PREFIX = '/api/mvp/v1/file-risk'
STATIC = Path(__file__).parent / 'static'


def filter_files(rows, query):
    if set(query) - {'repository', 'language', 'priority', 'sort', 'order'}:
        raise ValueError('Unknown file-risk filter')
    for key in ('repository', 'language', 'priority'):
        if key in query:
            value = query[key][0]
            field = 'repository_id' if key == 'repository' else key
            rows = [r for r in rows if (r['priority']['level'] if key == 'priority' else r[field]).lower() == value.lower()]
    sort, order = query.get('sort', ['path'])[0], query.get('order', ['asc'])[0]
    if sort not in ('path', 'debt', 'activity') or order not in ('asc', 'desc'):
        raise ValueError('Unsupported file-risk sort/order')
    if sort == 'path':
        return sorted(rows, key=lambda r: r['path'], reverse=order == 'desc')

    def value(row):
        return row['sonar']['maintainability_debt_minutes']['value'] if sort == 'debt' else row['git'].get('commits_90d')
    # Missing evidence stays last for either direction.
    return sorted([r for r in rows if value(r) is not None], key=value, reverse=order == 'desc') + [r for r in rows if value(r) is None]


def file_risk_files(registry, bundle_id, query):
    if not re.fullmatch(r'[0-9a-f]{64}', bundle_id):
        raise KeyError('Unknown file-risk bundle')
    bundles = file_risk_bundles(registry)
    if bundle_id not in bundles:
        raise KeyError('Unknown file-risk bundle')
    return filter_files(bundles[bundle_id]['files'], query)


def file_risk_bundles(registry):
    root = Path(registry).absolute()
    if not root.is_dir() or root.is_symlink():
        raise ValueError('Registry must be a real directory')
    bundles = {}
    for path in sorted(root.iterdir()):
        if path.name.startswith('.') or not path.is_dir() or path.is_symlink():
            continue
        manifest = path / 'manifest.json'
        if not manifest.is_file():
            continue
        raw = json.loads(manifest.read_text(encoding='utf-8'))
        if not isinstance(raw, dict):
            raise ValueError('Registry manifest must be an object')
        if raw.get('schema_version') != 'file-risk.v1':
            continue
        bundle = verify_bundle(path)
        identity = bundle['manifest']['bundle_id']
        if identity in bundles:
            raise ValueError('Duplicate file-risk bundle identity')
        bundles[identity] = bundle
    return bundles


def create_server(registry, host='127.0.0.1', port=8765):
    if host != '127.0.0.1':
        raise ValueError('Server binds only to 127.0.0.1')
    root = Path(registry).absolute()
    if not root.is_dir() or root.is_symlink():
        raise ValueError('Existing registry directory required')

    class Handler(BaseHTTPRequestHandler):
        server_version = 'FileRiskLocal/1'

        def log_message(self, *args):
            pass

        def respond(self, status, obj, content_type='application/json; charset=utf-8'):
            body = obj if isinstance(obj, bytes) else json.dumps(obj, allow_nan=False).encode()
            self.send_response(status)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.headers.get('Host', '').split(':')[0] not in ('127.0.0.1', 'localhost'):
                return self.respond(403, {'error': 'Local Host required'})
            try:
                parts = urlsplit(self.path)
                path = unquote(parts.path)
                query = parse_qs(parts.query, keep_blank_values=True, strict_parsing=True, max_num_fields=8)
                if any(len(v) != 1 for v in query.values()):
                    raise ValueError('Duplicate query parameter')
                if path in ('/', '/file-risk'):
                    path = '/file-risk.html'
                assets = {'/file-risk.html': ('file-risk.html', 'text/html'),
                          '/file-risk.js': ('file-risk.js', 'text/javascript'), '/style.css': ('style.css', 'text/css')}
                if path in assets:
                    if query:
                        raise ValueError('Static assets take no query')
                    name, mime = assets[path]
                    return self.respond(200, (STATIC / name).read_bytes(), mime + '; charset=utf-8')
                if not path.startswith(FILE_RISK_PREFIX + '/'):
                    return self.respond(404, {'error': 'Unknown route'})
                route = path[len(FILE_RISK_PREFIX) + 1:].split('/')
                try:
                    bundles = file_risk_bundles(root)  # verify every request, no stale cache
                except (ValueError, OSError, TypeError, KeyError):
                    return self.respond(409, {'error': 'Corrupt or incomplete file-risk bundle'})
                if route == ['bundles']:
                    if query:
                        raise ValueError('File-risk bundle list takes no query')
                    return self.respond(200, [b['manifest'] for b in bundles.values()])
                if len(route) < 2 or route[0] != 'bundles' or route[1] not in bundles:
                    return self.respond(404, {'error': 'Unknown file-risk bundle'})
                bundle = bundles[route[1]]
                if len(route) == 2:
                    if query:
                        raise ValueError('File-risk bundle metadata takes no query')
                    return self.respond(200, bundle['manifest'])
                if len(route) < 3 or route[2] != 'files':
                    return self.respond(404, {'error': 'Unknown file-risk route'})
                rows = bundle['files']
                if len(route) == 3:
                    if set(query) - {'repository', 'language', 'priority', 'sort', 'order'}:
                        raise ValueError('Unknown file-risk filter')
                    for key in ('repository', 'language', 'priority'):
                        if key in query:
                            value = query[key][0]
                            field = 'repository_id' if key == 'repository' else key
                            rows = [r for r in rows if (r['priority']['level'] if key == 'priority' else r[field]).lower() == value.lower()]
                    sort, order = query.get('sort', ['path'])[0], query.get('order', ['asc'])[0]
                    if sort not in ('path', 'debt', 'activity', 'review') or order not in ('asc', 'desc'):
                        raise ValueError('Unsupported file-risk sort/order')
                    if sort == 'path':
                        rows = sorted(rows, key=lambda r: r['path'], reverse=order == 'desc')
                    else:
                        def value(row):
                            if sort == 'review':
                                return row['priority'].get('score')
                            return row['sonar']['maintainability_debt_minutes']['value'] if sort == 'debt' else row['git'].get('commits_90d')
                        # Missing evidence stays last for either direction.
                        rows = sorted([r for r in rows if value(r) is not None], key=value, reverse=order == 'desc') + [r for r in rows if value(r) is None]
                    return self.respond(200, rows)
                if len(route) == 4:
                    if query:
                        raise ValueError('File details take no query')
                    row = next((r for r in rows if r['file_id'] == route[3]), None)
                    return self.respond(200, row) if row else self.respond(404, {'error': 'Unknown file'})
                return self.respond(404, {'error': 'Unknown file-risk route'})
            except (ValueError, TypeError, KeyError, IndexError):
                return self.respond(422, {'error': 'Invalid request'})
            except OSError:
                return self.respond(409, {'error': 'Artifact unavailable'})

        def mutation(self):
            self.close_connection = True
            self.respond(405, {'error': 'GET only'})

        do_POST = do_PUT = do_PATCH = do_DELETE = do_HEAD = do_OPTIONS = do_TRACE = do_CONNECT = mutation

    return ThreadingHTTPServer((host, port), Handler)


def register_fastapi_routes(app):
    """Expose the same read-only bundle endpoint through the existing AI service."""
    from fastapi import HTTPException, Request

    def load_registry():
        try:
            return file_risk_bundles(os.getenv('FILE_RISK_REGISTRY', '/var/lib/trace/file-risk'))
        except (OSError, ValueError, TypeError, KeyError) as exc:
            raise HTTPException(status_code=409, detail='File-risk bundle unavailable') from exc

    @app.get(FILE_RISK_PREFIX + '/bundles')
    def get_file_risk_bundles(request: Request):
        if request.url.query:
            raise HTTPException(status_code=422, detail='File-risk bundle list takes no query')
        return [bundle['manifest'] for bundle in load_registry().values()]

    @app.get(FILE_RISK_PREFIX + '/bundles/{bundle_id}')
    def get_file_risk_bundle(bundle_id: str, request: Request):
        if request.url.query:
            raise HTTPException(status_code=422, detail='File-risk bundle metadata takes no query')
        if not re.fullmatch(r'[0-9a-f]{64}', bundle_id):
            raise HTTPException(status_code=404, detail='Unknown file-risk bundle')
        bundle = load_registry().get(bundle_id)
        if bundle is None:
            raise HTTPException(status_code=404, detail='Unknown file-risk bundle')
        return bundle['manifest']

    @app.get(FILE_RISK_PREFIX + '/bundles/{bundle_id}/files')
    def get_file_risk_bundle_files(bundle_id: str, request: Request):
        if not re.fullmatch(r'[0-9a-f]{64}', bundle_id):
            raise HTTPException(status_code=404, detail='Unknown file-risk bundle')
        bundle = load_registry().get(bundle_id)
        if bundle is None:
            raise HTTPException(status_code=404, detail='Unknown file-risk bundle')
        try:
            query = parse_qs(request.url.query, keep_blank_values=True,
                             strict_parsing=True, max_num_fields=8)
            if any(len(values) != 1 for values in query.values()):
                raise ValueError('Duplicate query parameter')
            return filter_files(bundle['files'], query)
        except (ValueError, TypeError, IndexError):
            raise HTTPException(status_code=422, detail='Invalid file-risk request')
