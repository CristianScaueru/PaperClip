"""Public WSGI API, deliberately independent from the web implementation."""
import base64
import json
import logging
import mimetypes
from pathlib import Path
import re
import sqlite3
import threading
import time
from urllib.parse import parse_qs, urlencode, urlsplit
import uuid
from http import HTTPStatus
from .contract import (BODY_LIMIT, CURSOR_MAX, IDEMPOTENCY_KEY_PATTERN, PAGE_DEFAULT, PAGE_MAX, PAGE_MIN,
                       SEARCH_SCOPES, link, now, parse_json, precondition, representation, tag, validate)
from .openapi import DOCS_PATH, DOCUMENT_PATH, document_bytes
from .swagger import DOCS_CSP, DOCS_PAGE
from .storage import Problem
from .telemetry import Telemetry


def origin(value):
    parsed = urlsplit(value)
    if (parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username
            or parsed.password or parsed.path or parsed.query or parsed.fragment or '*' in value):
        raise ValueError('Configure exact HTTP(S) origins without paths or wildcards.')
    return value


CSP = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'none'; object-src 'none'; "
       "base-uri 'none'; frame-ancestors 'none'")


ID_PATTERN = r'[a-zA-Z0-9_-]+'  # a resource id in a path


class Route:
    """One row of the route table. `template` is the public path shape, where `{id}` is a resource id."""
    __slots__ = ('template', 'pattern', 'methods', 'handler', 'kind', 'sub')

    def __init__(self, template, methods, handler, kind=None, sub=None):
        self.template = template
        self.pattern = re.compile(template.replace('{id}', '(' + ID_PATTERN + ')'))
        self.methods = tuple(methods)
        self.handler = handler  # entry | search | collection | item | move | folder_notes
        self.kind, self.sub = kind, sub


# Every /api route, declared once. A path that matches no row is 404; a matched path whose method is
# not in its row is 405 with that row's Allow header. Paths are matched in full, never by prefix.
# api/openapi.py generates the published description from this table; a row without an entry in its
# OPERATIONS table fails generation (and CI), so a route cannot ship undocumented.
ROUTES = (
    Route('/api/', ('GET',), 'entry'),
    Route('/api/v1/search', ('GET',), 'search'),
    Route('/api/v1/notes', ('GET', 'POST'), 'collection', kind='notes'),
    Route('/api/v1/folders', ('GET', 'POST'), 'collection', kind='folders'),
    Route('/api/v1/notes/{id}', ('GET', 'PUT', 'DELETE'), 'item', kind='notes'),
    Route('/api/v1/folders/{id}', ('GET', 'PUT', 'DELETE'), 'item', kind='folders'),
    Route('/api/v1/notes/{id}/folder', ('PUT',), 'move', kind='notes', sub='folder'),
    Route('/api/v1/folders/{id}/notes', ('GET',), 'folder_notes', kind='folders', sub='notes'),
)
LIST_HANDLERS = ('search', 'collection', 'folder_notes')


def query_names(route, method):
    """The query parameters this route accepts for this method; any other name is 400."""
    if route.handler not in LIST_HANDLERS or method != 'GET':
        return set()
    return {'limit', 'cursor'} | ({'q', 'scope'} if route.handler == 'search' else set())


def body_kind(route):
    """The `validate` kind for a POST or PUT body on this route."""
    return 'move' if route.sub == 'folder' else route.kind


def match_route(path):
    """Return (route, captured id groups) for an /api path, or (None, ()) when no route matches."""
    for route in ROUTES:
        found = route.pattern.fullmatch(path)
        if found:
            return route, found.groups()
    return None, ()


CSP = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'none'; object-src 'none'; "
       "base-uri 'none'; frame-ancestors 'none'")


class App:
    def __init__(self, store, assets, public_origin='http://localhost:8080', cors=(), telemetry=None):
        self.store, self.assets = store, Path(assets).resolve()
        self.openapi = document_bytes()  # generated from ROUTES and api/contract.py, see api/openapi.py
        self.origins = {origin(public_origin), *(origin(v) for v in cors)}
        self.stopping = threading.Event()
        self._idle = threading.Condition()
        self._active = 0
        self.last_probe = 0
        self.probe_code = 'storage_unavailable'
        self.telemetry = telemetry or Telemetry.disabled()
        self.telemetry.bind_app(store, self.ready)
        self.probe_once()

    def probe_once(self):
        with self.telemetry.tracer.start_as_current_span('readiness.probe'):
            try:
                if not (self.assets / 'index.html').is_file():
                    raise Problem(503, 'assets_missing', 'Web assets missing.')
                self.store.probe()
                self.last_probe = time.monotonic()
                self.probe_code = 'ready'
            except (Problem, OSError, RuntimeError) as exc:
                self.last_probe = 0
                self.probe_code = getattr(exc, 'code', 'storage_unavailable')

    def probe_loop(self):
        while not self.stopping.wait(5):
            self.probe_once()

    def ready(self):
        return not self.stopping.is_set() and time.monotonic() - self.last_probe < 10

    def drain(self, timeout):
        """Wait until no request is inside the app, or until timeout. True when idle."""
        deadline = time.monotonic() + timeout
        with self._idle:
            while self._active:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return False
                self._idle.wait(remaining)
        return True

    def __call__(self, env, start_response):
        with self._idle:
            self._active += 1
        try:
            with self.telemetry.request(env) as request:
                def capture(status, headers, *exc_info):
                    request.status = int(status[:3])
                    return start_response(status, headers, *exc_info)
                body = self._handle(env, capture)
                request.response_bytes = sum(len(chunk) for chunk in body)
                return body
        finally:
            with self._idle:
                self._active -= 1
                self._idle.notify_all()

    def _handle(self, env, start_response):
        request_id = 'req-' + uuid.uuid4().hex
        env['paperclip.request_id'] = request_id  # telemetry: span and access record only
        headers = {'Cache-Control': 'no-store', 'X-Request-Id': request_id,
                   'X-Content-Type-Options': 'nosniff', 'Referrer-Policy': 'no-referrer'}
        status, doc = 500, None
        try:
            supplied_origin = env.get('HTTP_ORIGIN')
            if env['PATH_INFO'].startswith('/api'):
                headers['Vary'] = 'Origin'
                if supplied_origin:
                    if supplied_origin not in self.origins:
                        raise Problem(403, 'origin_not_allowed', 'Origin not allowed. Operator: add this exact origin to PAPERCLIP_PUBLIC_ORIGIN or PAPERCLIP_CORS_ALLOWED_ORIGINS.')
                    headers.update({'Access-Control-Allow-Origin': supplied_origin,
                                    'Access-Control-Expose-Headers': 'ETag, Location, Retry-After'})
                accept = env.get('HTTP_ACCEPT', '*/*')
                if env['PATH_INFO'] != DOCS_PATH and not any(t.split(';')[0].strip() in ('*/*', 'application/*', 'application/json')
                           and not re.search(r';\s*q=0(?:\.0*)?(?:;|$)', t) for t in accept.split(',')):
                    raise Problem(406, 'not_acceptable', 'Request application/json.')
            status, doc, extra = self.dispatch(env)
            headers.update(extra)
        except Problem as exc:
            status = exc.status
            env['paperclip.problem'] = exc.code
            headers['Content-Type'] = 'application/problem+json'
            if exc.code == 'database_busy':
                headers['Retry-After'] = '1'
            if exc.code in ('storage_full', 'storage_unavailable'):
                self.last_probe = 0
                self.probe_code = exc.code
            doc = {'type': 'about:blank', 'title': HTTPStatus(status).phrase,
                   'status': status, 'code': exc.code, 'detail': exc.detail,
                   'requestId': request_id, 'retryable': status in (503, 507)}
            if exc.errors is not None:
                doc['errors'] = exc.errors
            if exc.code == 'not_found' and env['PATH_INFO'].startswith('/api/v1/'):
                # integrations.md: missing-note errors carry a `collection` navigation link.
                collection = '/api/v1/folders' if env['PATH_INFO'].startswith('/api/v1/folders') else '/api/v1/notes'
                doc['links'] = [link('collection', collection)]
            if exc.code == 'method_not_allowed':
                headers['Allow'] = exc.detail
        except Exception:
            # No payloads, query strings, exception text, or filesystem paths in logs.
            logging.error('request_failed requestId=%s', request_id)
            env['paperclip.problem'] = 'internal_error'
            headers['Content-Type'] = 'application/problem+json'
            doc = {'type': 'about:blank', 'title': 'Internal Server Error', 'status': 500,
                   'code': 'internal_error', 'detail': 'Unexpected failure. Reconcile uncertain writes.',
                   'requestId': request_id, 'retryable': False}
        if isinstance(doc, bytes):
            body = doc
        elif doc is None:
            body = b''
        else:
            headers.setdefault('Content-Type', 'application/json')
            body = json.dumps(doc, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
        headers['Content-Length'] = str(len(body))
        start_response(f'{status} {HTTPStatus(status).phrase}', list(headers.items()))
        return [body if env['REQUEST_METHOD'] != 'HEAD' else b'']

    def dispatch(self, env):
        path, method = env['PATH_INFO'], env['REQUEST_METHOD']
        if path in ('/health/live', '/health/ready'):
            if method != 'GET':
                raise Problem(405, 'method_not_allowed', 'GET')
            ready = path.endswith('live') or self.ready()
            return (200 if ready else 503), {'status': 'ok' if ready else self.probe_code}, {}
        if not path.startswith('/api'):
            if method not in ('GET', 'HEAD'):
                raise Problem(405, 'method_not_allowed', 'GET, HEAD')
            view = re.fullmatch(r'/notes/([a-zA-Z0-9_-]+)/view(/plain)?', path)
            if view:
                return self.note_view(view.group(1), bool(view.group(2)))
            file = (self.assets / path.lstrip('/')).resolve()
            if not file.is_relative_to(self.assets):
                raise Problem(404, 'not_found', 'Not found.')
            if not file.is_file():
                if path != '/' and not re.fullmatch(r'/notes/[a-zA-Z0-9_-]+', path):
                    raise Problem(404, 'not_found', 'Not found.')
                file = self.assets / 'index.html'
            return 200, file.read_bytes(), {'Content-Type': mimetypes.guess_type(file)[0] or 'application/octet-stream',
                'Content-Security-Policy': CSP}
        if path in (DOCUMENT_PATH, DOCS_PATH):
            if method != 'GET':
                raise Problem(405, 'method_not_allowed', 'GET')
            if path == DOCS_PATH:
                return 200, DOCS_PAGE, {'Content-Type': 'text/html; charset=utf-8', 'Content-Security-Policy': DOCS_CSP}
            return 200, self.openapi, {'Content-Type': 'application/json'}
        route, groups = match_route(path)
        if route is None:
            raise Problem(404, 'not_found', 'Resource not found.')
        env['paperclip.route'] = route.template  # request-scoped: the matched route template
        if route.kind:
            env['paperclip.kind'] = route.kind  # telemetry labels only
        kind, sub, methods = route.kind, route.sub, route.methods
        resource_id = groups[0] if groups else None
        search = route.handler == 'search'
        allowed = ', '.join((*methods, 'OPTIONS'))
        if method == 'OPTIONS':
            requested_headers = env.get('HTTP_ACCESS_CONTROL_REQUEST_HEADERS', '').lower().split(',')
            if any(h.strip() and h.strip() not in ('content-type', 'if-match', 'idempotency-key', 'accept') for h in requested_headers):
                raise Problem(400, 'invalid_request', 'Unsupported preflight headers.')
            if env.get('HTTP_ACCESS_CONTROL_REQUEST_METHOD', methods[0]) not in methods:
                raise Problem(405, 'method_not_allowed', allowed)
            return 204, None, {'Allow': allowed, 'Access-Control-Allow-Methods': allowed,
                               'Access-Control-Allow-Headers': 'Content-Type, If-Match, Idempotency-Key, Accept'}
        if method not in methods:
            raise Problem(405, 'method_not_allowed', allowed)
        query = parse_qs(env.get('QUERY_STRING', ''), keep_blank_values=True)
        if any(len(v) != 1 for v in query.values()):
            raise Problem(400, 'invalid_request', 'Duplicate query parameters.')
        query = {k: v[0] for k, v in query.items()}
        is_list = route.handler in LIST_HANDLERS
        if query.keys() - query_names(route, method):
            raise Problem(400, 'invalid_request', 'Unsupported query parameter.')
        if route.handler == 'entry':
            return 200, {'apiVersion': '1', 'links': [link('self', '/api/'),
                link('notes', '/api/v1/notes'), link('create-note', '/api/v1/notes', 'POST'),
                link('folders', '/api/v1/folders'), link('create-folder', '/api/v1/folders', 'POST'),
                link('search', '/api/v1/search'), link('unfiled', '/api/v1/search?scope=unfiled'),
                link('service-desc', DOCUMENT_PATH), link('service-doc', DOCS_PATH)]}, {}
        if method == 'GET':
            if is_list:
                return self.store.read(lambda conn: self.listing(conn, path, query, kind, resource_id, search))
            row = self.store.read(lambda conn: self.get(conn, kind, resource_id))
            return 200, representation(row, kind), {'ETag': tag(row)}
        if not self.ready():
            if self.stopping.is_set():
                raise Problem(503, 'temporarily_unavailable', 'Service is shutting down. Retry later.')
            raise Problem(503, 'storage_unavailable', 'Service is not ready for writes.')
        data = None
        if method in ('POST', 'PUT'):
            if env.get('CONTENT_TYPE', '').split(';')[0].strip().lower() != 'application/json':
                raise Problem(415, 'unsupported_media_type', 'Use application/json.')
            try:
                size = int(env.get('CONTENT_LENGTH') or '0')
            except ValueError:
                raise Problem(400, 'invalid_request', 'Invalid content length.') from None
            if size > BODY_LIMIT:
                raise Problem(413, 'body_too_large', 'Request exceeds 2 MiB.')
            raw = env['wsgi.input'].read(min(size, BODY_LIMIT + 1))
            data = parse_json(raw)
            canonical = validate(data, body_kind(route), method == 'POST')
        else:
            canonical = None
        return self.store.write(lambda conn: self.mutate(conn, method, kind, resource_id, sub,
                                                          data, canonical, env))

    def note_view(self, note_id, plain):
        """`/notes/{id}/view` serves the web app shell; `/plain` serves the saved Markdown source as text.

        Both read storage directly and are not sharing features: they return whatever the API returns.
        An unknown or deleted note gets 404 (plain: the usual problem document; view: the app shell, which
        shows its own "Note not found" message). Only GET and HEAD reach here; `_handle` strips the body for HEAD.
        """
        if plain:
            row = self.store.read(lambda conn: self.get(conn, 'notes', note_id))
            return 200, row['content'].encode('utf-8'), {'Content-Type': 'text/plain; charset=utf-8',
                                                          'Content-Security-Policy': CSP}
        shell = (self.assets / 'index.html').read_bytes()
        try:
            self.store.read(lambda conn: self.get(conn, 'notes', note_id))
        except Problem as exc:
            if exc.code != 'not_found':
                raise
            return 404, shell, {'Content-Type': 'text/html; charset=utf-8', 'Content-Security-Policy': CSP}
        return 200, shell, {'Content-Type': 'text/html; charset=utf-8', 'Content-Security-Policy': CSP}

    @staticmethod
    def get(conn, kind, resource_id):
        row = conn.execute(f'SELECT * FROM {kind} WHERE id=?', (resource_id,)).fetchone()
        if row is None:
            raise Problem(404, 'not_found', 'Resource not found. It may have been deleted.')
        return row

    def mutate(self, conn, method, kind, resource_id, sub, original, data, env):
        if method == 'POST':
            key = env.get('HTTP_IDEMPOTENCY_KEY', '')
            if not re.fullmatch(IDEMPOTENCY_KEY_PATTERN, key):
                raise Problem(400, 'invalid_request', 'Supply a 16–128 character Idempotency-Key.')
            equality = dict(original)
            if kind == 'notes':
                equality.setdefault('folderId', None)
            payload = json.dumps(equality, sort_keys=True, ensure_ascii=True)
            replay = conn.execute('SELECT * FROM replays WHERE scope=? AND key=?', (kind, key)).fetchone()
            # Retaining indefinitely is intentional in v1: exceeds the 24-hour minimum.
            if replay:
                if replay['payload'] != payload:
                    raise Problem(409, 'idempotency_conflict', 'Key already used for different values.')
                env['paperclip.event'] = 'replayed'
                return tuple(json.loads(replay['response']))
            resource_id = ('n_' if kind == 'notes' else 'f_') + uuid.uuid4().hex
            stamp = now()
            if kind == 'notes':
                if data['folderId'] is not None:
                    self.get(conn, 'folders', data['folderId'])
                conn.execute('INSERT INTO notes VALUES (?,?,?,?,?,?,?,?,?)',
                    (resource_id, data['title'], data['content'], data['folderId'], 1, stamp, stamp,
                     data['title'].casefold(), data['content'].casefold()))
            else:
                self.folder_unique(conn, data['name'])
                conn.execute('INSERT INTO folders VALUES (?,?,?,?,?,?)',
                             (resource_id, data['name'], data['name'].casefold(), 1, stamp, stamp))
            row = self.get(conn, kind, resource_id)
            env['paperclip.event'] = 'created'
            result = (201, representation(row, kind), {'Location': '/api/v1/' + kind + '/' + resource_id, 'ETag': tag(row)})
            conn.execute('INSERT INTO replays VALUES (?,?,?,?,?)',
                         (kind, key, payload, json.dumps(result), time.time()))
            return result
        row = self.get(conn, kind, resource_id)
        precondition(env.get('HTTP_IF_MATCH'), row)
        if method == 'DELETE':
            if kind == 'folders' and conn.execute('SELECT 1 FROM notes WHERE folderId=? LIMIT 1', (resource_id,)).fetchone():
                raise Problem(409, 'folder_not_empty', 'Move these notes first.')
            conn.execute(f'DELETE FROM {kind} WHERE id=?', (resource_id,))
            env['paperclip.event'] = 'deleted'
            return 204, None, {}
        stamp = now()
        if sub == 'folder':
            if data['folderId'] is not None:
                self.get(conn, 'folders', data['folderId'])
            conn.execute('UPDATE notes SET folderId=?, updatedAt=?, revision=revision+1 WHERE id=?',
                         (data['folderId'], stamp, resource_id))
            env['paperclip.event'] = 'moved'
        elif kind == 'notes':
            conn.execute('UPDATE notes SET title=?, content=?, titleFold=?, contentFold=?, updatedAt=?, revision=revision+1 WHERE id=?',
                         (data['title'], data['content'], data['title'].casefold(), data['content'].casefold(), stamp, resource_id))
        else:
            self.folder_unique(conn, data['name'], resource_id)
            conn.execute('UPDATE folders SET name=?, folded=?, updatedAt=?, revision=revision+1 WHERE id=?',
                         (data['name'], data['name'].casefold(), stamp, resource_id))
        row = self.get(conn, kind, resource_id)
        env.setdefault('paperclip.event', 'updated')
        return 200, representation(row, kind), {'ETag': tag(row)}

    @staticmethod
    def folder_unique(conn, name, resource_id=''):
        if conn.execute('SELECT 1 FROM folders WHERE folded=? AND id<>?', (name.casefold(), resource_id)).fetchone():
            raise Problem(409, 'folder_name_conflict', 'A folder with this name already exists.')

    def listing(self, conn, path, query, kind, folder, search):
        try:
            limit = int(query.get('limit', str(PAGE_DEFAULT)))
            if not PAGE_MIN <= limit <= PAGE_MAX:
                raise ValueError()
        except ValueError:
            raise Problem(400, 'invalid_request', 'Limit must be 1–100.') from None
        q, scope = query.get('q', '').strip(), query.get('scope', SEARCH_SCOPES[0])
        if scope not in SEARCH_SCOPES:
            raise Problem(400, 'invalid_request', 'Invalid search scope.')
        table = 'notes' if search or folder else kind
        if folder:
            self.get(conn, 'folders', folder)
        field = 'folded' if table == 'folders' else 'updatedAt' if search or folder else 'createdAt'
        descending = field == 'updatedAt'
        context = [path, q, scope, limit, field]
        where, params = [], []
        if folder:
            where.append('folderId=?')
            params.append(folder)
        if scope == 'unfiled':
            where.append('folderId IS NULL')
        if q:
            where.append('(instr(titleFold,?)>0 OR instr(contentFold,?)>0)')
            params.extend([q.casefold(), q.casefold()])
        if 'cursor' in query:
            try:
                raw = query['cursor']
                if len(raw) > CURSOR_MAX:
                    raise ValueError()
                cursor = json.loads(base64.urlsafe_b64decode(raw + '=' * (-len(raw) % 4)))
                if cursor['context'] != context or not all(isinstance(cursor[k], str) for k in ('value', 'id')):
                    raise ValueError()
                where.append(f'({field} {"<" if descending else ">"} ? OR ({field}=? AND id>?))')
                params.extend([cursor['value'], cursor['value'], cursor['id']])
            except (ValueError, KeyError, TypeError):
                raise Problem(400, 'invalid_request', 'Cursor does not match this query.') from None
        sql = f'SELECT * FROM {table}' + (' WHERE ' + ' AND '.join(where) if where else '')
        sql += f' ORDER BY {field} {"DESC" if descending else "ASC"}, id ASC LIMIT ?'
        rows = conn.execute(sql, (*params, limit + 1)).fetchall()
        items = [representation(row, table, summary=True) for row in rows[:limit]]
        if search and q:
            for item, row in zip(items, rows):
                # Map folded offsets back to source code points (e.g. ß -> ss).
                offset = row['contentFold'].find(q.casefold())
                index, folded_count = 0, 0
                while offset >= 0 and index < len(row['content']) and folded_count < offset:
                    folded_count += len(row['content'][index].casefold())
                    index += 1
                if offset >= 0:  # title-only matches carry no body excerpt
                    item['excerpt'] = row['content'][max(0, index-40):index+160]
                item['links'].append(link('open', '/notes/' + row['id']))
        first_query = {k: v for k, v in query.items() if k != 'cursor'}
        url = lambda values: path + ('?' + urlencode(values) if values else '')
        links = [link('self', url(query)), link('first', url(first_query))]
        links += [link('item', '/api/v1/' + table + '/' + item['id']) for item in items]
        if path == '/api/v1/notes':
            links.append(link('create-note', path, 'POST'))
        if path == '/api/v1/folders':
            links.append(link('create-folder', path, 'POST'))
        if len(rows) > limit:
            last = rows[limit-1]
            token = base64.urlsafe_b64encode(json.dumps({'context': context, 'value': last[field], 'id': last['id']}).encode()).decode().rstrip('=')
            links.append(link('next', url({**first_query, 'cursor': token})))
        return 200, {'items': items, 'links': links}, {}
