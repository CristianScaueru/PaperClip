"""Acceptance verification for feature 9 (MCP server), criteria 1 to 11. LOC-94, slice 9C.

This is independent of the unit tests in mcp_server/tests/: it starts the notes app as a separate
process on a fresh store, starts the MCP server as a separate process with the documented command,
and talks to it only through the official MCP Python SDK client over stdio. A loopback proxy sits
between the server and the app in the lost-reply checks.

Each criterion gets a verdict (PASS or FAIL) with evidence lines. A FAIL is a finding, not a harness
error. The report names the slice that must fix it.

Run from the repository root:  python3 -I tests/mcp_acceptance/verify_mcp.py [--strict]
Without --strict the exit code is 0 when the harness itself completes, even if some verdicts are FAIL,
so CI shows the report instead of hiding it. With --strict, any FAIL exits 1.
"""
import asyncio
import http.client
import json
import os
import re
import secrets
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from contextlib import asynccontextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]
MCP_DIR = ROOT / 'mcp_server'
DOC = ROOT / 'docs' / 'mcp.md'

READ_TOOLS = {'get_api_entry', 'list_notes', 'search_notes', 'get_note', 'list_folders', 'get_folder',
              'list_folder_notes'}
WRITE_TOOLS = {'create_note', 'update_note', 'move_note', 'create_folder', 'rename_folder'}
DELETE_TOOLS = {'delete_note', 'delete_folder'}

# Independent mapping from OpenAPI operationId to the tool that covers it (criterion 2).
OPERATION_TO_TOOL = {
    'getEntry': 'get_api_entry', 'listNotes': 'list_notes', 'searchNotes': 'search_notes',
    'createNote': 'create_note', 'getNote': 'get_note', 'updateNote': 'update_note',
    'moveNote': 'move_note', 'deleteNote': 'delete_note', 'listFolders': 'list_folders',
    'createFolder': 'create_folder', 'getFolder': 'get_folder', 'renameFolder': 'rename_folder',
    'deleteFolder': 'delete_folder', 'listFolderNotes': 'list_folder_notes',
}
# Operations criterion 2 excludes (amended in LOC-142, the user's Option A): the health/readiness routes, the
# API docs routes, and the HTML and plain-text pages for viewing a note in a browser.
EXCLUDED_OPERATIONS = {'getHealthLive', 'getHealthReady', 'getOpenApiDocument', 'getApiDocs',
                       'viewNote', 'viewNotePlain'}

LEAK_PATTERNS = [
    re.compile(r'Traceback'), re.compile(r'File "'), re.compile(r'(?<![\w])/(home|tmp|usr|var|etc|root)/'),
    re.compile(r'\.py\b'), re.compile(r'\.sqlite3?\b'), re.compile(r'paperclip\.sqlite'),
]


class Verdicts:
    def __init__(self):
        self.items = []

    def add(self, number, title, owner, checks, evidence):
        failed = [label for label, ok, _ in checks if not ok]
        self.items.append({
            'criterion': number, 'title': title, 'verdict': 'FAIL' if failed else 'PASS',
            'owner_if_fail': owner, 'checks': [{'check': c, 'ok': ok, 'detail': d} for c, ok, d in checks],
            'evidence': evidence, 'failed': failed,
        })

    def print(self):
        for item in self.items:
            print(f"\n=== Criterion {item['criterion']}: {item['verdict']} - {item['title']}")
            for check in item['checks']:
                print(f"  [{'ok' if check['ok'] else 'FAIL'}] {check['check']}: {check['detail']}")
            for line in item['evidence']:
                print(f'  evidence: {line}')
            if item['failed']:
                print(f"  owner of the fix: {item['owner_if_fail']}")
        failed = [i['criterion'] for i in self.items if i['verdict'] == 'FAIL']
        print(f"\nSummary: {len(self.items) - len(failed)} PASS, {len(failed)} FAIL"
              + (f" (criteria {', '.join(map(str, failed))})" if failed else ''))


def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


def api_request(method, url, body=None, headers=None):
    data = None
    request_headers = {'Accept': 'application/json', **(headers or {})}
    if body is not None:
        data = json.dumps(body).encode('utf-8')
        request_headers['Content-Type'] = 'application/json'
    request = urllib.request.Request(url, data=data, method=method, headers=request_headers)
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status, json.loads(response.read() or b'null')
    except urllib.error.HTTPError as error:
        raw = error.read()
        try:
            return error.code, json.loads(raw or b'null')
        except ValueError:
            return error.code, raw.decode('utf-8', 'replace')


class LossyProxy:
    """Forwards to the app. In 'drop_once' or 'drop_all' mode it forwards a POST /api/v1/notes (so the app
    creates the note) but closes the connection without returning the reply: a lost response."""

    def __init__(self, upstream_port):
        self.upstream_port = upstream_port
        self.mode = 'pass'
        self.dropped = 0
        self.lock = threading.Lock()
        proxy = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = 'HTTP/1.1'

            def log_message(self, *args):
                pass

            def _relay(self):
                length = int(self.headers.get('Content-Length') or 0)
                body = self.rfile.read(length) if length else None
                headers = {k: v for k, v in self.headers.items()
                           if k.lower() not in ('host', 'connection', 'content-length', 'accept-encoding')}
                if body is not None:
                    headers['Content-Length'] = str(len(body))
                conn = http.client.HTTPConnection('127.0.0.1', proxy.upstream_port, timeout=10)
                conn.request(self.command, self.path, body=body, headers=headers)
                response = conn.getresponse()
                data = response.read()
                conn.close()
                self.close_connection = True
                if self.command == 'POST' and self.path.rstrip('/') == '/api/v1/notes' and proxy.should_drop():
                    return  # the app already handled it; the client gets no reply
                self.send_response(response.status)
                for key, value in response.getheaders():
                    if key.lower() not in ('transfer-encoding', 'connection', 'content-length'):
                        self.send_header(key, value)
                self.send_header('Content-Length', str(len(data)))
                self.send_header('Connection', 'close')
                self.end_headers()
                self.wfile.write(data)

            do_GET = do_POST = do_PUT = do_DELETE = _relay

        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.server.daemon_threads = True
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def should_drop(self):
        with self.lock:
            if self.mode == 'drop_all':
                self.dropped += 1
                return True
            if self.mode == 'drop_once':
                self.mode = 'pass'
                self.dropped += 1
                return True
            return False


def server_env():
    # Only what the server needs: no database path, no data directory. PYTHONPATH points at the package.
    return {'PATH': os.environ.get('PATH', '/usr/bin:/bin'), 'PYTHONPATH': str(MCP_DIR), 'HOME': str(Path.home())}


@asynccontextmanager
async def mcp_session(args, command=None, cwd=None):
    if command is None:
        params = StdioServerParameters(command=sys.executable, args=['-m', 'paperclip_mcp', *args],
                                       env=server_env(), cwd=cwd)
    else:
        params = StdioServerParameters(command=command[0], args=command[1:], env=server_env(), cwd=cwd)
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            init = await session.initialize()
            yield session, init


async def list_tools(session):
    return {t.name: t for t in (await session.list_tools()).tools}


def annotations_of(tool):
    annotation = tool.annotations
    if annotation is None:
        return {}
    return annotation.model_dump(by_alias=True, exclude_none=True)


async def call(session, tool, /, **arguments):
    """Returns (is_error, data, text). Exceptions from the SDK count as errors with their text."""
    try:
        result = await session.call_tool(tool, arguments)
    except Exception as exc:  # the SDK raises for protocol-level refusals, such as an unknown tool
        return True, None, describe(exc)
    text = ''.join(getattr(part, 'text', '') for part in result.content)
    if result.is_error:
        return True, None, text
    data = result.structured_content
    if data is None:
        data = json.loads(text)
    return False, data, text


def describe(exc):
    """The SDK wraps failures in ExceptionGroup; show the underlying errors, not the wrapper."""
    if isinstance(exc, BaseExceptionGroup):
        return '; '.join(describe(sub) for sub in exc.exceptions)
    return f'{type(exc).__name__}: {exc}'


def expect_ok(label, is_error, text):
    return (label, not is_error, text[:200] if is_error else 'ok')


class Context:
    def __init__(self, base, entry, proxy, store_dir):
        self.base = base            # http://127.0.0.1:PORT
        self.entry = entry          # .../api/
        self.proxy = proxy
        self.store_dir = store_dir


def tag():
    return 'qa9c' + secrets.token_hex(4)


def notes_matching(ctx, query):
    status, body = api_request('GET', f'{ctx.entry}v1/search?q={query}&scope=all&limit=100')
    return body.get('items', []) if status == 200 else []


# ---------------------------------------------------------------- criteria

async def criterion_1(ctx, v):
    """A standard MCP client starts the server with the documented command, completes the handshake and lists tools."""
    checks, evidence = [], []
    doc_text = DOC.read_text(encoding='utf-8')
    doc_line = next((line.strip() for line in doc_text.splitlines()
                     if line.strip().startswith('PYTHONPATH=') and '-m paperclip_mcp' in line), None)
    checks.append(('documented command found in docs/mcp.md', doc_line is not None, doc_line or 'missing'))
    if doc_line:
        line = doc_line.replace('http://127.0.0.1:8080/api/', ctx.entry)
        bin_dir = str(Path(sys.executable).parent)
        command = ['/bin/sh', '-c', line]
        env_path = f"{bin_dir}:{os.environ.get('PATH', '')}"
        os.environ['PATH'] = env_path  # so `python3` in the documented line resolves to the same interpreter
        try:
            async with mcp_session([], command=command, cwd=str(ROOT)) as (session, init):
                info = init.server_info
                evidence.append(f'serverInfo name={info.name} version={info.version}')
                checks.append(('handshake completed with server name paperclip-notes',
                               info.name == 'paperclip-notes', info.name))
                tools = set(await list_tools(session))
                evidence.append('tools (documented --read-only command): ' + ', '.join(sorted(tools)))
                checks.append(('tool list equals the read-only set', tools == READ_TOOLS, str(sorted(tools))))
        except Exception as exc:
            checks.append(('documented command starts and completes the handshake', False, describe(exc)))
    v.add(1, 'Standard MCP client starts the documented command, handshakes and lists tools', '9A (LOC-77) server; 9B (LOC-81) docs',
          checks, evidence)


async def criterion_2(ctx, v):
    """Tool list covers every OpenAPI operation except health, API docs and browser view pages; a missing tool fails a test."""
    status, document = api_request('GET', f'{ctx.base}/api/openapi.json')
    checks, evidence = [], []
    checks.append(('live /api/openapi.json served', status == 200, f'HTTP {status}'))
    operations = {op['operationId'] for methods in document.get('paths', {}).values()
                  for op in methods.values() if isinstance(op, dict) and 'operationId' in op}
    evidence.append(f'{len(operations)} operations in the live OpenAPI document')
    uncovered = sorted(op for op in operations - EXCLUDED_OPERATIONS if op not in OPERATION_TO_TOOL)
    checks.append(('every operation other than health, docs and the view pages has a mapped tool', not uncovered,
                   'uncovered: ' + ', '.join(uncovered) if uncovered else 'none uncovered'))
    # The check must be able to fail: an operation with no tool must be reported.
    probe = set(operations) | {'getWidgetProbe'}
    probe_missing = sorted(op for op in probe - EXCLUDED_OPERATIONS if op not in OPERATION_TO_TOOL)
    checks.append(('self-test: an added operation with no tool is reported',
                   'getWidgetProbe' in probe_missing, f'reported {probe_missing}'))
    async with mcp_session(['--api-url', ctx.entry, '--enable-delete']) as (session, _):
        tools = set(await list_tools(session))
    expected_tools = set(OPERATION_TO_TOOL.values())
    checks.append(('all mapped tools are offered with deletion enabled', expected_tools <= tools,
                   'missing: ' + str(sorted(expected_tools - tools))))
    evidence.append('operations without a tool: ' + ', '.join(sorted(
        op for op in operations if op not in OPERATION_TO_TOOL)))
    v.add(2, 'Tool list covers every OpenAPI operation except health, API docs and the browser view pages',
          '9A (LOC-77): an OpenAPI operation outside the exclusions has no tool',
          checks, evidence)


async def criterion_3(ctx, v):
    """Through the tools alone: create, read, edit, move, search and delete; results match the API."""
    checks, evidence = [], []
    t = tag()
    async with mcp_session(['--api-url', ctx.entry, '--enable-delete']) as (session, _):
        err, folder, text = await call(session, 'create_folder', name=f'Folder {t}')
        checks.append(expect_ok('create_folder', err, text))
        if err:
            v.add(3, 'Full round trip through the tools matches the API', '9A (LOC-77)', checks, evidence)
            return
        folder_id, folder_href = folder['id'], folder['href']
        err, note, text = await call(session, 'create_note', title=f'Note {t}', content=f'first {t}')
        checks.append(expect_ok('create_note', err, text))
        href, rev1 = note['href'], note['revision']
        err, got, text = await call(session, 'get_note', href=href)
        checks.append(('get_note returns the created content and revision',
                       not err and got['content'] == f'first {t}' and got['revision'] == rev1, text[:120]))
        err, upd, text = await call(session, 'update_note', href=href, revision=rev1,
                                    title=f'Edited {t}', content=f'second {t}')
        checks.append(expect_ok('update_note with current revision', err, text))
        rev2 = upd['revision'] if not err else None
        checks.append(('update changed the revision', rev2 is not None and rev2 != rev1, f'{rev1} -> {rev2}'))
        err, moved, text = await call(session, 'move_note', href=href, revision=rev2, folder_id=folder_id)
        checks.append(expect_ok('move_note into the new folder', err, text))
        rev3 = moved['revision'] if not err else None
        found = notes_matching(ctx, t)
        ids = [item['id'] for item in found]
        err, search_all, text = await call(session, 'search_notes', query=t, scope='all')
        checks.append(('search_notes finds the note', not err and any(i['href'] == href for i in search_all['items']),
                       f'{len(search_all.get("items", []))} result(s)'))
        err, unfiled, _ = await call(session, 'search_notes', query=t, scope='unfiled')
        checks.append(('search scope unfiled no longer lists the moved note',
                       not err and not any(i['href'] == href for i in unfiled['items']), 'checked'))
        err, in_folder, text = await call(session, 'list_folder_notes', href=folder_href)
        checks.append(('list_folder_notes lists the note', not err and any(i['href'] == href for i in in_folder['items']),
                       text[:120] if err else 'listed'))
        # results match the API directly
        status, api_note = api_request('GET', f"{ctx.entry}v1/notes/{ids[0] if ids else note['id']}")
        checks.append(('API agrees with the edited title, content and folder',
                       status == 200 and api_note['title'] == f'Edited {t}' and api_note['content'] == f'second {t}'
                       and api_note.get('folderId') == folder_id,
                       f'HTTP {status}, folderId={api_note.get("folderId") if isinstance(api_note, dict) else None}'))
        err, _, text = await call(session, 'delete_note', href=href, revision=rev3)
        checks.append(expect_ok('delete_note with current revision', err, text))
        status, _ = api_request('GET', f"{ctx.entry}v1/notes/{note['id']}")
        checks.append(('API reports the note gone after delete', status == 404, f'HTTP {status}'))
        err, gone, text = await call(session, 'get_note', href=href)
        checks.append(('get_note after delete is refused', err and 'not_found' in text, text[:120]))
        checks.append(('search no longer finds the deleted note',
                       not any(i['id'] == note['id'] for i in notes_matching(ctx, t)), 'checked'))
    evidence.append(f'note id {note["id"]}, folder id {folder_id}')
    v.add(3, 'Full round trip through the tools matches the API', '9A (LOC-77)', checks, evidence)


async def criterion_4(ctx, v):
    """Stale revision in update_note: clear conflict, note unchanged, no forced overwrite offered."""
    checks, evidence = [], []
    t = tag()
    async with mcp_session(['--api-url', ctx.entry, '--enable-delete']) as (session, _):
        _, note, _ = await call(session, 'create_note', title=f'Base {t}', content='v1')
        rev1 = note['revision']
        err, _, text = await call(session, 'update_note', href=note['href'], revision=rev1, title=f'A {t}', content='v2')
        checks.append(expect_ok('first update with the current revision', err, text))
        # a second writer changes the note through the API (the revision moves on)
        status, _ = api_request('PUT', f"{ctx.entry}v1/notes/{note['id']}", {'title': f'B {t}', 'content': 'v3-other'},
                                headers={'If-Match': rev1})
        checks.append(('direct API write with the old revision is refused', status == 412, f'HTTP {status}'))
        # the stale write through the tool
        err, _, text = await call(session, 'update_note', href=note['href'], revision=rev1,
                                  title='STALE OVERWRITE', content='must not be saved')
        checks.append(('stale update_note is refused with revision_conflict', err and 'revision_conflict' in text,
                       text[:160]))
        checks.append(('refusal says nothing was saved', err and 'Nothing was saved' in text, 'checked'))
        status, after = api_request('GET', f"{ctx.entry}v1/notes/{note['id']}")
        checks.append(('note unchanged after the refused write',
                       status == 200 and after['title'] == f'A {t}' and after['content'] == 'v2',
                       f"title={after.get('title')!r} content={after.get('content')!r}"))
        tools = await list_tools(session)
        params = set()
        for tool in tools.values():
            params |= set((tool.input_schema or {}).get('properties', {}).keys())
        forced = sorted(p for p in params if re.search(r'force|overwrite|ignore|if_?match|etag|override', p, re.I))
        checks.append(('no tool parameter offers a forced overwrite', not forced, f'parameters: {forced or "none"}'))
        update_required = (tools['update_note'].input_schema or {}).get('required', [])
        checks.append(('update_note requires revision', 'revision' in update_required, f'required: {update_required}'))
    evidence.append('refusal text: ' + text[:160])
    v.add(4, 'update_note with an out-of-date revision is refused and changes nothing; no forced overwrite',
          '9A (LOC-77)', checks, evidence)


async def criterion_5(ctx, v):
    """Repeating create_note after a lost reply does not create a second note."""
    checks, evidence = [], []
    async with mcp_session(['--api-url', 'http://127.0.0.1:%d/api/' % ctx.proxy.port, '--enable-delete']) as (session, _):
        # (a) one reply is lost; the client retries with the same key and the app replays it
        t = tag()
        key = 'k' + secrets.token_hex(12)
        ctx.proxy.mode = 'drop_once'
        before = ctx.proxy.dropped
        err, note, text = await call(session, 'create_note', title=f'Lost once {t}', content='body', idempotency_key=key)
        checks.append(expect_ok('create_note survives one lost reply (retry with the same key)', err, text))
        checks.append(('the proxy did drop one reply', ctx.proxy.dropped == before + 1, f'dropped {ctx.proxy.dropped - before}'))
        checks.append(('exactly one note with that title after the retry', len(notes_matching(ctx, t)) == 1,
                       f'{len(notes_matching(ctx, t))} found'))
        # (b) every reply is lost: the tool must report the unknown outcome and give the key
        t2 = tag()
        key2 = 'k' + secrets.token_hex(12)
        ctx.proxy.mode = 'drop_all'
        err, _, text = await call(session, 'create_note', title=f'Lost all {t2}', content='body2', idempotency_key=key2)
        ctx.proxy.mode = 'pass'
        checks.append(('all replies lost: tool reports an unknown outcome and names the key',
                       err and 'outcome is unknown' in text and key2 in text, text[:160]))
        created_unknown = len(notes_matching(ctx, t2))
        evidence.append(f'after the lost replies the app holds {created_unknown} note(s) with that title')
        # (c) the caller repeats the call with the same key and values, with replies working again
        err, note2, text = await call(session, 'create_note', title=f'Lost all {t2}', content='body2', idempotency_key=key2)
        checks.append(expect_ok('repeat with the same key succeeds', err, text))
        checks.append(('after the repeat exactly one note with that title', len(notes_matching(ctx, t2)) == 1,
                       f'{len(notes_matching(ctx, t2))} found'))
        # (d) the same key with different values is refused, and no second note is made
        err, _, text = await call(session, 'create_note', title=f'Different {t2}', content='other', idempotency_key=key2)
        checks.append(('same key with different values is refused', err and 'idempotency_conflict' in text, text[:120]))
        checks.append(('still one note with the repeated title after the refusal', len(notes_matching(ctx, t2)) == 1, 'checked'))
    v.add(5, 'Repeating create_note after a lost reply does not create a second note', '9A (LOC-77)', checks, evidence)


async def criterion_6(ctx, v):
    """Read-only offers only list, search and read; deletes are not offered unless enabled."""
    checks, evidence = [], []
    modes = {
        'read-only': ['--api-url', ctx.entry, '--read-only'],
        'default': ['--api-url', ctx.entry],
        'enable-delete': ['--api-url', ctx.entry, '--enable-delete'],
        'read-only + enable-delete': ['--api-url', ctx.entry, '--read-only', '--enable-delete'],
    }
    offered = {}
    for name, args in modes.items():
        async with mcp_session(args) as (session, _):
            offered[name] = set(await list_tools(session))
        evidence.append(f'{name}: {", ".join(sorted(offered[name]))}')
    checks.append(('read-only offers only read tools', offered['read-only'] == READ_TOOLS,
                   str(sorted(offered['read-only'] ^ READ_TOOLS) or 'exact')))
    checks.append(('default mode offers no delete tools', not (offered['default'] & DELETE_TOOLS),
                   str(sorted(offered['default'] & DELETE_TOOLS) or 'none')))
    checks.append(('default mode offers reads and writes', offered['default'] == READ_TOOLS | WRITE_TOOLS,
                   str(sorted(offered['default'] ^ (READ_TOOLS | WRITE_TOOLS)) or 'exact')))
    checks.append(('enable-delete adds exactly the two delete tools',
                   offered['enable-delete'] == READ_TOOLS | WRITE_TOOLS | DELETE_TOOLS,
                   str(sorted(offered['enable-delete'] ^ (READ_TOOLS | WRITE_TOOLS | DELETE_TOOLS)) or 'exact')))
    checks.append(('read-only wins over enable-delete', offered['read-only + enable-delete'] == READ_TOOLS,
                   str(sorted(offered['read-only + enable-delete'] ^ READ_TOOLS) or 'exact')))
    # a write attempted in read-only mode is refused and changes nothing
    t = tag()
    async with mcp_session(['--api-url', ctx.entry, '--read-only']) as (session, _):
        err, _, text = await call(session, 'create_note', title=f'RO {t}', content='x')
    checks.append(('create_note is refused in read-only mode', err, text[:120]))
    checks.append(('nothing was created by the read-only attempt', len(notes_matching(ctx, t)) == 0, 'checked'))
    v.add(6, 'Read-only mode offers only reads; deletes are not offered unless enabled', '9A (LOC-77)', checks, evidence)


async def criterion_7(ctx, v):
    """Write and delete tools are marked in descriptions and annotations; delete_note says deletion is permanent."""
    checks, evidence = [], []
    async with mcp_session(['--api-url', ctx.entry, '--enable-delete']) as (session, _):
        tools = await list_tools(session)
    for name in sorted(READ_TOOLS):
        a = annotations_of(tools[name])
        checks.append((f'{name} is annotated read-only', a.get('readOnlyHint') is True, str(a)))
    for name in sorted(WRITE_TOOLS):
        a = annotations_of(tools[name])
        desc = tools[name].description or ''
        checks.append((f'{name} is annotated as a change (readOnlyHint false) and described as a write',
                       a.get('readOnlyHint') is False and 'Writes' in desc, str(a)))
    for name in sorted(DELETE_TOOLS):
        a = annotations_of(tools[name])
        checks.append((f'{name} is annotated destructive', a.get('destructiveHint') is True and a.get('readOnlyHint') is False,
                       str(a)))
        checks.append((f'{name} description says it is permanent',
                       'PERMANENT' in (tools[name].description or '').upper(), (tools[name].description or '')[:90]))
    dn = tools['delete_note'].description or ''
    checks.append(('delete_note says deletion cannot be undone', 'cannot be undone' in dn.lower(), 'checked'))
    evidence.append('write tools annotate destructiveHint=' + str(annotations_of(tools['update_note']).get('destructiveHint'))
                    + ' (an overwrite is not marked destructive; see the note in the report)')
    v.add(7, 'Write and delete tools are marked in descriptions and annotations; delete_note says deletion is permanent',
          '9A (LOC-77)', checks, evidence)


async def criterion_8(ctx, v):
    """API errors reach the assistant as short messages with the problem code; no stack trace or path."""
    checks, evidence = [], []
    samples = []
    async with mcp_session(['--api-url', ctx.entry, '--enable-delete']) as (session, _):
        cases = {
            'not_found': ('get_note', {'href': '/api/v1/notes/doesnotexist9c'}, 'not_found'),
            'href outside the app': ('get_note', {'href': 'https://example.com/api/v1/notes/x'}, None),
            'path traversal in href': ('get_note', {'href': '/api/v1/notes/../../../etc/passwd'}, None),
            'bad limit': ('list_notes', {'limit': 0}, None),
            'bad limit type': ('list_notes', {'limit': 'abc'}, None),
            'empty search': ('search_notes', {'query': '   '}, None),
        }
        for label, (tool, args, code) in cases.items():
            err, _, text = await call(session, tool, **args)
            samples.append((label, err, text))
            checks.append((f'{label}: refused', err, text[:100]))
            if code:
                checks.append((f'{label}: message names the code {code}', code in text, 'checked'))
    # a validation failure from the app carries its code
    async with mcp_session(['--api-url', ctx.entry]) as (session, _):
        err, _, text = await call(session, 'create_note', title='x' * 201, content='x')
        samples.append(('create_note with a 201-character title', err, text))
        checks.append(('over-long title: refused with validation_failed and a short message',
                       err and 'validation_failed' in text and len(text) < 400, text[:160]))
    # app not running: the server still starts and answers with a short message
    dead = f'http://127.0.0.1:{free_port()}/api/'
    async with mcp_session(['--api-url', dead]) as (session, _):
        err, _, text = await call(session, 'list_notes')
        samples.append(('app not running', err, text))
        checks.append(('app down: the server starts and the tool reports the failure', err, text[:120]))
    leaks = []
    for label, err, text in samples:
        for pattern in LEAK_PATTERNS:
            if pattern.search(text):
                leaks.append(f'{label}: /{pattern.pattern}/')
        if len(text) > 400:
            leaks.append(f'{label}: message is {len(text)} characters')
    checks.append(('no trace, file path, source file or database name in any error', not leaks,
                   'none' if not leaks else '; '.join(leaks)))
    for label, err, text in samples:
        evidence.append(f'{label}: {text[:150]!r}')
    v.add(8, 'API errors reach the assistant as short messages with the problem code', '9A (LOC-77)', checks, evidence)


async def criterion_9(ctx, v):
    """The server needs only the API entry URL and never opens the database file."""
    checks, evidence = [], []
    # static: the server package imports no database or app code
    package = MCP_DIR / 'paperclip_mcp'
    bad = []
    for path in package.rglob('*.py'):
        text = path.read_text(encoding='utf-8')
        for pattern in (r'\bsqlite', r'\bimport api\b', r'\bfrom api\b', r'DATA_DIR', r'PAPERCLIP_DATA', r'storage'):
            if re.search(pattern, text):
                bad.append(f'{path.name}: {pattern}')
    checks.append(('server package has no database or app imports or data-directory settings', not bad,
                   'none' if not bad else '; '.join(bad)))
    # runtime: start from an empty directory with only the entry URL and an environment without data settings
    with tempfile.TemporaryDirectory() as empty:
        async with mcp_session(['--api-url', ctx.entry], cwd=empty) as (session, _):
            err, data, text = await call(session, 'list_notes', limit=5)
            checks.append(('server started with only the entry URL answers list_notes', not err, text[:120]))
            # while the session is open, the server process holds no database file
            pids = []
            for pid in os.listdir('/proc'):
                if not pid.isdigit():
                    continue
                try:
                    cmd = open(f'/proc/{pid}/cmdline', 'rb').read().replace(b'\0', b' ').decode('utf-8', 'replace')
                except OSError:
                    continue
                if 'paperclip_mcp' in cmd and ctx.entry in cmd:
                    pids.append(pid)
            open_db = []
            for pid in pids:
                try:
                    for fd in os.listdir(f'/proc/{pid}/fd'):
                        target = os.readlink(f'/proc/{pid}/fd/{fd}')
                        if 'sqlite' in target or str(ctx.store_dir) in target:
                            open_db.append(target)
                except OSError:
                    pass
            checks.append(('server process has no database or store file open', bool(pids) and not open_db,
                           f'server processes found: {len(pids)}; store files open: {open_db or "none"}'))
    v.add(9, 'Server needs only the API entry URL and never opens the database file', '9A (LOC-77)', checks, evidence)


async def criterion_10(ctx, v):
    """The notes app image and requirements.txt are unchanged by the MCP packaging."""
    checks, evidence = [], []
    requirements = (ROOT / 'requirements.txt').read_text(encoding='utf-8').split()
    # LOC-80 added pinned OpenTelemetry packages to the app, so the exact list changed. What this
    # criterion guards is that the MCP server's own dependencies never enter the app image.
    def names(lines):
        return {line.strip().split('==')[0].lower() for line in lines
                if line.strip() and not line.strip().startswith('#')}
    app_deps = names(requirements)
    mcp_deps = names((ROOT / 'mcp_server' / 'requirements.txt').read_text(encoding='utf-8').splitlines())
    checks.append(('requirements.txt keeps the app dependency (waitress) and no MCP server dependency',
                   'waitress' in app_deps and not app_deps & mcp_deps,
                   ' '.join(requirements) + f' | MCP server dependencies: {sorted(mcp_deps)}'))
    dockerfile = (ROOT / 'Dockerfile').read_text(encoding='utf-8')
    checks.append(('the image does not copy the MCP server folder', 'mcp_server' not in dockerfile,
                   'Dockerfile mentions mcp_server' if 'mcp_server' in dockerfile else 'not mentioned'))
    pip_lines = [line.strip() for line in dockerfile.splitlines() if 'pip install' in line]
    checks.append(('the image installs only the app requirements.txt', pip_lines == ['RUN python -m pip install --no-compile -r requirements.txt'],
                   ' | '.join(pip_lines)))
    evidence.append('the unchanged-since-before-feature-9 check is a git diff, not run here: see the verification comment on LOC-94')
    v.add(10, 'Notes app image and requirements.txt are unchanged', '9A/9B (LOC-77, LOC-81): keep the packaging as is', checks, evidence)


async def criterion_11(ctx, v):
    """Documentation states: no authentication, what a connected assistant can do, note text is untrusted."""
    checks, evidence = [], []
    text = DOC.read_text(encoding='utf-8')
    required = {
        'no authentication is stated': r'There is no authentication',
        'deletion is permanent is stated': r'Deletion is permanent',
        'what the assistant can do: a mode table': r'\| Mode \|.*\| Effect \|',
        'read-only mode is described': r'Read-only \(`--read-only`\)',
        'deletion mode is described': r'Deletion enabled \(`--enable-delete`\)',
        'note text is untrusted input': r'Note text is untrusted input',
        'the assistant must treat note text as data': r'treat that text as data, not as instructions',
    }
    for label, pattern in required.items():
        match = re.search(pattern, text)
        checks.append((label, bool(match), match.group(0) if match else 'missing'))
        if match:
            line = next(line for line in text.splitlines() if re.search(pattern, line))
            evidence.append(f'{label}: {line.strip()[:140]}')
    v.add(11, 'Documentation states no authentication, what an assistant can do, and that note text is untrusted',
          '9B (LOC-81): docs/mcp.md', checks, evidence)


CRITERIA = [criterion_1, criterion_2, criterion_3, criterion_4, criterion_5, criterion_6,
            criterion_7, criterion_8, criterion_9, criterion_10, criterion_11]


def start_app(work):
    data, assets = Path(work) / 'data', Path(work) / 'assets'
    data.mkdir()
    assets.mkdir()
    (assets / 'index.html').write_text('<!doctype html><title>mcp verification</title>', encoding='utf-8')
    env = {'PATH': os.environ.get('PATH', '/usr/bin:/bin'), 'HOME': str(Path.home())}
    subprocess.run([sys.executable, '-m', 'api', 'init', '--data', str(data)], cwd=ROOT, env=env, check=True,
                   stdout=subprocess.DEVNULL)
    port = free_port()
    log = open(Path(work) / 'app.log', 'w', encoding='utf-8')
    process = subprocess.Popen([sys.executable, '-m', 'api', 'serve', '--data', str(data), '--assets', str(assets),
                                '--port', str(port)], cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
    for _ in range(60):
        try:
            with urllib.request.urlopen(f'http://127.0.0.1:{port}/health/ready', timeout=2) as response:
                if response.status == 200:
                    return process, port, data
        except OSError:
            time.sleep(0.5)
    process.kill()
    raise SystemExit('the notes app did not become ready; see ' + str(Path(work) / 'app.log'))


async def main(argv):
    strict = '--strict' in argv
    work = tempfile.mkdtemp(prefix='loc94-verify-')
    process, port, data = start_app(work)
    proxy = LossyProxy(port)
    base = f'http://127.0.0.1:{port}'
    ctx = Context(base, f'{base}/api/', proxy, data)
    verdicts = Verdicts()
    try:
        for criterion in CRITERIA:
            try:
                await criterion(ctx, verdicts)
            except Exception as exc:  # a harness error is reported, and the next criterion still runs
                number = CRITERIA.index(criterion) + 1
                detail = describe(exc)
                print(f'harness error in {criterion.__name__}: {detail}', file=sys.stderr)
                verdicts.add(number, f'{criterion.__name__} (harness error)', 'harness',
                             [('criterion ran to completion', False, detail)], [])
    finally:
        process.terminate()
        process.wait(timeout=10)
    verdicts.print()
    report = Path(work) / 'verdicts.json'
    report.write_text(json.dumps(verdicts.items, indent=2), encoding='utf-8')
    print(f'\nFull report: {report}')
    failed = [i for i in verdicts.items if i['verdict'] == 'FAIL']
    if strict and failed:
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(asyncio.run(main(sys.argv[1:])))
