"""Independent acceptance checks for T03-T10 and T17 (LOC-13).

Written by QA, separately from the Backend lead's tests/test_api.py. Each test
name starts with the task ID and the criterion it proves. Run with:

    python -m unittest tests.test_task_acceptance -v
"""
import concurrent.futures
import http.client
import io
import json
import logging
import os
from pathlib import Path
import signal
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
import uuid

from api.app import App
from api.storage import Store
from tests.fixture_guard import remove_tree

REPO = Path(__file__).resolve().parents[1]


class Harness(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / 'data').mkdir()
        (self.root / 'web').mkdir()
        (self.root / 'web/index.html').write_text('<main>PaperClip</main>')
        self.store = Store(self.root / 'data')
        self.store.initialize()
        self.store.start()
        self.app = App(self.store, self.root / 'web', cors=['https://ui.example.test'])

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def request(self, path='/api/', method='GET', data=None, headers=None, raw=None):
        path, _, query = path.partition('?')
        body = raw if raw is not None else json.dumps(data).encode() if data is not None else b''
        env = {'PATH_INFO': path, 'QUERY_STRING': query, 'REQUEST_METHOD': method,
               'wsgi.input': io.BytesIO(body), 'CONTENT_LENGTH': str(len(body)),
               'CONTENT_TYPE': 'application/json', **(headers or {})}
        captured = []
        output = b''.join(self.app(env, lambda status, h: captured.append((int(status.split()[0]), dict(h)))))
        status, response_headers = captured[0]
        return status, (json.loads(output) if output and response_headers.get('Content-Type', '').startswith('application/') else output), response_headers

    def create(self, title='Test', content='Body', key=None, folder=None):
        body = {'title': title, 'content': content}
        if folder is not None:
            body['folderId'] = folder
        return self.request('/api/v1/notes', 'POST', body, {'HTTP_IDEMPOTENCY_KEY': key or str(uuid.uuid4())})

    def folder(self, name, key=None):
        return self.request('/api/v1/folders', 'POST', {'name': name},
                            {'HTTP_IDEMPOTENCY_KEY': key or str(uuid.uuid4())})

    def count_notes(self):
        return len(self.request('/api/v1/notes?limit=100')[1]['items'])

    def all_note_ids(self):
        ids, url = [], '/api/v1/notes?limit=100'
        while url:
            status, page, _ = self.request(url)
            self.assertEqual(status, 200)
            ids += [i['id'] for i in page['items']]
            nxt = [l['href'] for l in page['links'] if l['rel'] == 'next']
            url = nxt[0] if nxt else None
        return ids

    def raw_conn(self):
        return self.store.connect()


# --------------------------------------------------------------------------
# T03 — schema, ownership and explicit initialization
# --------------------------------------------------------------------------
class T03Storage(Harness):
    def test_T03_fresh_init_creates_usable_store_and_restart_preserves_identity(self):
        root = Path(tempfile.mkdtemp(dir=self.root))
        store = Store(root)
        store.initialize()
        marker = json.loads((root / 'initialized.json').read_text())
        conn = store.connect()
        stored = conn.execute('SELECT id FROM metadata').fetchone()[0]
        conn.close()
        self.assertEqual(stored, marker['storeId'])
        store.start()
        app = App(store, self.root / 'web')
        self.assertEqual(app.store.read(lambda c: c.execute('SELECT COUNT(*) FROM notes').fetchone()[0]), 0)
        store.close()
        again = Store(root)
        again.start()
        conn = again.connect()
        self.assertEqual(conn.execute('SELECT id FROM metadata').fetchone()[0], marker['storeId'])
        conn.close()
        again.close()

    def test_T03_missing_marker_or_database_fails_without_creating_replacement(self):
        for victim in ('initialized.json', 'paperclip.sqlite3'):
            with self.subTest(missing=victim):
                root = Path(tempfile.mkdtemp(dir=self.root))
                s = Store(root)
                s.initialize()
                (root / victim).rename(root / (victim + '.kept'))
                before = sorted(p.name for p in root.iterdir())
                with self.assertRaises(RuntimeError):
                    Store(root).start()
                self.assertEqual(sorted(p.name for p in root.iterdir()), before)
                self.assertFalse((root / victim).exists())

    def test_T03_initialization_refuses_nonempty_directory_and_preserves_files(self):
        root = Path(tempfile.mkdtemp(dir=self.root))
        (root / 'operator-note.txt').write_text('keep me')
        with self.assertRaises(RuntimeError):
            Store(root).initialize()
        self.assertEqual((root / 'operator-note.txt').read_text(), 'keep me')
        self.assertFalse((root / 'paperclip.sqlite3').exists())
        self.assertFalse((root / 'initialized.json').exists())

    def test_T03_second_owner_refused_and_first_remains_usable(self):
        with self.assertRaises(RuntimeError):
            Store(self.root / 'data').start()
        self.assertEqual(self.create('after second start')[0], 201)
        self.assertEqual(self.count_notes(), 1)

    def test_T03_effective_pragmas_are_verified_on_each_connection(self):
        conn = self.store.connect()
        try:
            self.assertEqual(conn.execute('PRAGMA journal_mode').fetchone()[0], 'wal')
            self.assertEqual(conn.execute('PRAGMA synchronous').fetchone()[0], 2)  # FULL
            self.assertEqual(conn.execute('PRAGMA foreign_keys').fetchone()[0], 1)
        finally:
            conn.close()

    def test_T03_failed_initialization_rolls_back_and_writes_no_marker(self):
        import api.storage as storage
        root = Path(tempfile.mkdtemp(dir=self.root))
        broken = list(storage.SCHEMA) + ['CREATE TABLE broken (this is not sql)']
        with patch.object(storage, 'SCHEMA', broken):
            with self.assertRaises(sqlite3.Error):
                Store(root).initialize()
        self.assertFalse((root / 'initialized.json').exists())
        conn = sqlite3.connect(root / 'paperclip.sqlite3')
        try:
            tables = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            self.assertEqual(tables, [])
            self.assertEqual(conn.execute('PRAGMA user_version').fetchone()[0], 0)
        finally:
            conn.close()
        with self.assertRaises(RuntimeError):
            Store(root).start()


# --------------------------------------------------------------------------
# T04 — durable mutations and bounded failure handling
# --------------------------------------------------------------------------
class ProxyConn:
    """Wraps a real sqlite3 connection; can inject a failure on a named statement."""
    def __init__(self, conn, fail_on):
        self._c, self._fail_on = conn, fail_on

    def execute(self, sql, *args):
        if sql.strip().upper() == self._fail_on:
            raise sqlite3.OperationalError('injected failure')
        return self._c.execute(sql, *args)

    def __getattr__(self, name):
        return getattr(self._c, name)

    def close(self):
        self._c.close()


class BusyAtCommit(sqlite3.OperationalError):
    """An OperationalError that reports SQLITE_BUSY, as a real COMMIT under contention can."""
    sqlite_errorcode = sqlite3.SQLITE_BUSY


class CommitLandsThenFails(ProxyConn):
    """COMMIT reaches the database, then the caller sees a busy error: an ambiguous outcome."""
    def __init__(self, conn, log):
        super().__init__(conn, fail_on=None)
        self._log = log

    def execute(self, sql, *args):
        if sql.strip().upper() == 'COMMIT':
            self._log.append('COMMIT')
            self._c.execute(sql, *args)
            raise BusyAtCommit('database is locked')
        return self._c.execute(sql, *args)


class RollbackFails(ProxyConn):
    """A mid-transaction disk-full error, followed by a ROLLBACK that also fails."""
    def __init__(self, conn, log):
        super().__init__(conn, fail_on=None)
        self._log = log

    def execute(self, sql, *args):
        if sql.strip().upper().startswith('INSERT INTO REPLAYS'):
            class DiskFull(sqlite3.OperationalError):
                sqlite_errorcode = sqlite3.SQLITE_FULL
            raise DiskFull('database or disk is full')
        if sql.strip().upper() == 'ROLLBACK':
            self._log.append('ROLLBACK')
            raise sqlite3.OperationalError('cannot rollback: injected')
        return self._c.execute(sql, *args)


class CommitDiskFull(ProxyConn):
    """The disk fills during COMMIT itself: SQLite reports SQLITE_FULL and the commit is refused."""
    def __init__(self, conn, log):
        super().__init__(conn, fail_on=None)
        self._log = log

    def execute(self, sql, *args):
        if sql.strip().upper() == 'COMMIT':
            self._log.append('COMMIT')
            class DiskFull(sqlite3.OperationalError):
                sqlite_errorcode = sqlite3.SQLITE_FULL
            raise DiskFull('database or disk is full')
        return self._c.execute(sql, *args)


class T04Transactions(Harness):
    def test_T04_injected_commit_failure_never_returns_success_and_keeps_previous_state(self):
        _, note, headers = self.create('Before', 'old body')
        real_connect = self.store.connect
        with patch.object(self.store, 'connect',
                          side_effect=lambda *a, **k: ProxyConn(real_connect(*a, **k), 'COMMIT')):
            status, body, _ = self.request('/api/v1/notes', 'POST', {'title': 'Ghost', 'content': ''},
                                           {'HTTP_IDEMPOTENCY_KEY': str(uuid.uuid4())})
            self.assertNotEqual(status, 201)
            self.assertGreaterEqual(status, 500)
            st, _, _ = self.request(headers['Location'], 'PUT', {'title': 'Edited', 'content': 'new'},
                                    {'HTTP_IF_MATCH': headers['ETag']})
            self.assertNotEqual(st, 200)
        self.assertEqual(self.count_notes(), 1)
        self.assertEqual(self.request(headers['Location'])[1]['title'], 'Before')
        self.assertEqual(self.request(headers['Location'])[1]['content'], 'old body')

    def test_T04_lock_beyond_5s_bounded_503_at_most_three_attempts_then_recovers(self):
        held = self.raw_conn()
        held.execute('BEGIN IMMEDIATE')
        real_connect = self.store.connect
        attempts = []

        def counting(*a, **k):
            attempts.append(1)
            return real_connect(*a, **k)
        key = str(uuid.uuid4())
        started = time.monotonic()
        try:
            with patch.object(self.store, 'connect', side_effect=counting):
                status, body, headers = self.request('/api/v1/notes', 'POST', {'title': 'x', 'content': ''},
                                                     {'HTTP_IDEMPOTENCY_KEY': key})
        finally:
            held.execute('ROLLBACK')
            held.close()
        elapsed = time.monotonic() - started
        self.assertEqual(status, 503)
        self.assertEqual(body['code'], 'database_busy')
        self.assertEqual(headers.get('Retry-After'), '1')
        self.assertLessEqual(len(attempts), 3)
        self.assertLess(elapsed, 5.0)
        self.assertEqual(self.count_notes(), 0)
        # Later explicit retry with the same key succeeds exactly once.
        self.assertEqual(self.request('/api/v1/notes', 'POST', {'title': 'x', 'content': ''},
                                      {'HTTP_IDEMPOTENCY_KEY': key})[0], 201)
        self.assertEqual(self.count_notes(), 1)

    def test_T04_full_disk_returns_507_within_deadline_and_recovers(self):
        conn = self.raw_conn()
        pages = conn.execute('PRAGMA page_count').fetchone()[0]
        conn.close()
        real_connect = self.store.connect

        def limited(*a, **k):
            c = real_connect(*a, **k)
            c.execute(f'PRAGMA max_page_count={pages}')
            return c
        started = time.monotonic()
        with patch.object(self.store, 'connect', side_effect=limited):
            status, body, _ = self.create(content='x' * 200000)
        elapsed = time.monotonic() - started
        self.assertEqual(status, 507)
        self.assertEqual(body['code'], 'storage_full')
        self.assertLess(elapsed, 5.0)
        self.assertEqual(self.count_notes(), 0)
        self.app.probe_once()  # space restored; next readiness probe succeeds
        self.assertEqual(self.create('after recovery')[0], 201)


    def test_T04_ambiguous_commit_reports_unknown_never_retries_and_marks_unhealthy(self):
        real_connect = self.store.connect
        commits = []
        with patch.object(self.store, 'connect',
                          side_effect=lambda *a, **k: CommitLandsThenFails(real_connect(*a, **k), commits)):
            status, body, headers = self.create('Ambiguous', 'body')
        self.assertEqual(commits, ['COMMIT'])  # one commit attempt: never silently retried
        self.assertEqual((status, body['code']), (503, 'storage_unavailable'))
        self.assertIn('outcome unknown', body['detail'].lower())
        self.assertNotIn('Retry-After', headers)  # a busy code here would invite a blind retry
        self.assertFalse(self.app.ready())  # storage is marked unhealthy
        # The commit did land: the client must reconcile, and the store holds exactly that row.
        self.assertEqual(self.count_notes(), 1)
        self.app.probe_once()
        self.assertTrue(self.app.ready())

    def test_T04_rollback_failure_marks_storage_unhealthy_and_leaves_no_partial_note(self):
        real_connect = self.store.connect
        rollbacks = []
        with patch.object(self.store, 'connect',
                          side_effect=lambda *a, **k: RollbackFails(real_connect(*a, **k), rollbacks)):
            status, body, _ = self.create('Partial', 'body')
        self.assertEqual(rollbacks, ['ROLLBACK'])
        self.assertEqual((status, body['code']), (503, 'storage_unavailable'))  # not 507: outcome is unproven
        self.assertFalse(self.app.ready())
        self.assertEqual(self.count_notes(), 0)  # the uncommitted insert is gone with the connection
        self.app.probe_once()
        self.assertEqual(self.create('after rollback failure')[0], 201)

    def test_T04_disk_full_at_commit_returns_507_not_unknown_outcome(self):
        # Regression for LOC-114 G2: the ambiguous-commit branch must not swallow SQLITE_FULL.
        real_connect = self.store.connect
        commits = []
        with patch.object(self.store, 'connect',
                          side_effect=lambda *a, **k: CommitDiskFull(real_connect(*a, **k), commits)):
            status, body, headers = self.create('Full at commit', 'body')
        self.assertEqual(commits, ['COMMIT'])  # one attempt; no retry
        self.assertEqual((status, body['code']), (507, 'storage_full'))
        self.assertNotIn('outcome unknown', body['detail'].lower())
        self.assertNotIn('Retry-After', headers)
        self.assertEqual(self.count_notes(), 0)  # refused commit: nothing persisted, nothing acknowledged
        self.app.probe_once()
        self.assertEqual(self.create('after disk full at commit')[0], 201)


# --------------------------------------------------------------------------
# T04 (forced kill) + T03 ownership on kill: real child process killed mid-write.
# --------------------------------------------------------------------------
class T04ForcedKill(Harness):
    def test_T04_forced_kill_mid_mutation_leaves_whole_records_and_intact_acknowledged_notes(self):
        root = Path(tempfile.mkdtemp(dir=self.root))
        Store(root).initialize()
        web = self.root / 'web'
        child_code = (
            "import io, json, sys, uuid\n"
            "from api.app import App\n"
            "from api.storage import Store\n"
            "store = Store(sys.argv[1]); store.start()\n"
            "app = App(store, sys.argv[2])\n"
            "while True:\n"
            "    body = json.dumps({'title': 'T-' + uuid.uuid4().hex[:6], 'content': 'C' * 20000}).encode()\n"
            "    env = {'PATH_INFO': '/api/v1/notes', 'QUERY_STRING': '', 'REQUEST_METHOD': 'POST',\n"
            "           'wsgi.input': io.BytesIO(body), 'CONTENT_LENGTH': str(len(body)),\n"
            "           'CONTENT_TYPE': 'application/json', 'HTTP_IDEMPOTENCY_KEY': uuid.uuid4().hex}\n"
            "    seen = {}\n"
            "    out = b''.join(app(env, lambda s, h: seen.__setitem__('s', int(s.split()[0]))))\n"
            "    if seen.get('s') == 201:\n"
            "        print('ACK ' + json.loads(out)['id'], flush=True)\n"
        )
        env = {**os.environ, 'PYTHONPATH': str(REPO) + os.pathsep + os.environ.get('PYTHONPATH', '')}
        child = subprocess.Popen([sys.executable, '-c', child_code, str(root), str(web)],
                                 cwd=str(REPO), env=env, stdout=subprocess.PIPE, text=True)
        acked = []
        try:
            while len(acked) < 40:
                line = child.stdout.readline()
                if not line:
                    break
                if line.startswith('ACK '):
                    acked.append(line.split()[1])
            child.send_signal(signal.SIGKILL)
        finally:
            child.wait(timeout=10)
            child.stdout.close()
        self.assertGreaterEqual(len(acked), 40)
        # Ownership lock must be released by the kernel when the owner dies.
        survivor = Store(root)
        survivor.start()
        try:
            conn = survivor.connect()
            self.assertEqual(conn.execute('PRAGMA quick_check').fetchone()[0], 'ok')
            present = {r[0] for r in conn.execute('SELECT id FROM notes')}
            for note_id in acked:
                self.assertIn(note_id, present, 'acknowledged note lost after kill')
            # Every surviving row is whole: folds match source and revision is set.
            for title, content, title_fold, content_fold, revision in conn.execute(
                    'SELECT title, content, titleFold, contentFold, revision FROM notes'):
                self.assertEqual(title_fold, title.casefold())
                self.assertEqual(content_fold, content.casefold())
                self.assertEqual(revision, 1)
            conn.close()
        finally:
            survivor.close()


# --------------------------------------------------------------------------
# T05 — validation limits, canonicalization, literal Unicode search
# --------------------------------------------------------------------------
class T05Validation(Harness):
    def test_T05_content_exact_1MiB_accepted_and_one_byte_over_rejected_without_mutation(self):
        self.assertEqual(self.create(content='a' * 1_048_576)[0], 201)
        before = self.count_notes()
        self.assertEqual(self.create(content='a' * 1_048_577)[0], 422)
        self.assertEqual(self.count_notes(), before)

    def test_T05_multibyte_content_exact_and_one_over_1MiB_utf8(self):
        # 262144 x 4-byte code points == exactly 1,048,576 UTF-8 bytes.
        raw_ok = json.dumps({'title': 'x', 'content': '📝' * 262144}, ensure_ascii=False).encode()
        self.assertEqual(self.request('/api/v1/notes', 'POST', raw=raw_ok,
                                      headers={'HTTP_IDEMPOTENCY_KEY': str(uuid.uuid4())})[0], 201)
        raw_over = json.dumps({'title': 'x', 'content': '📝' * 262145}, ensure_ascii=False).encode()
        before = self.count_notes()
        self.assertEqual(self.request('/api/v1/notes', 'POST', raw=raw_over,
                                      headers={'HTTP_IDEMPOTENCY_KEY': str(uuid.uuid4())})[0], 422)
        self.assertEqual(self.count_notes(), before)

    def test_T05_transport_body_exactly_2MiB_accepted_and_one_over_413(self):
        base = {'title': 'x', 'content': ''}
        compact = json.dumps(base).encode()
        exact = compact + b' ' * (2_097_152 - len(compact))
        self.assertEqual(len(exact), 2_097_152)
        self.assertEqual(self.request('/api/v1/notes', 'POST', raw=exact,
                                      headers={'HTTP_IDEMPOTENCY_KEY': str(uuid.uuid4())})[0], 201)
        over = compact + b' ' * (2_097_153 - len(compact))
        self.assertEqual(self.request('/api/v1/notes', 'POST', raw=over,
                                      headers={'HTTP_IDEMPOTENCY_KEY': str(uuid.uuid4())})[0], 413)

    def test_T05_blank_and_whitespace_titles_canonicalize_and_source_round_trips(self):
        self.assertEqual(self.create(title='   ')[1]['title'], 'Untitled note')
        status, note, headers = self.create(title='  Hello \t', content='  keep\n\n    code\n\n')
        self.assertEqual(note['title'], 'Hello')
        self.assertEqual(self.request(headers['Location'])[1]['content'], '  keep\n\n    code\n\n')

    def test_T05_invalid_title_line_separators_rejected(self):
        before = self.count_notes()
        for bad in ('a\rb', 'a\nb', 'a\vb', 'a\fb', 'a\x85b', 'a\u2028b', 'a\u2029b'):
            with self.subTest(title=repr(bad)):
                self.assertEqual(self.create(title=bad)[0], 422)
        self.assertEqual(self.count_notes(), before)

    def test_T05_folder_name_casefold_conflict_and_literal_spaces_and_punctuation(self):
        self.assertEqual(self.folder('Straße')[0], 201)
        self.assertEqual(self.folder('STRASSE')[0], 409)
        self.create('Hello World', 'Greeting here')
        self.create('Helloworld', 'glued words')
        self.create('Question', 'Is it ready?')
        self.assertEqual([i['title'] for i in self.request('/api/v1/search?q=hello%20world')[1]['items']],
                         ['Hello World'])
        self.assertEqual(len(self.request('/api/v1/search?q=%3F')[1]['items']), 1)
        self.assertEqual(len(self.request('/api/v1/search?q=%3F%3F')[1]['items']), 0)


# --------------------------------------------------------------------------
# T06 — HTTP contract
# --------------------------------------------------------------------------
class T06HttpContract(Harness):
    def test_T06_discovery_links_all_resolve_under_public_origin(self):
        entry = self.request('/api/')[1]
        gets = [l for l in entry['links'] if l['method'] == 'GET']
        self.assertTrue(gets)
        for link in entry['links']:
            self.assertTrue(link['href'].startswith('/api/'), link)  # origin-relative only
            self.assertNotIn('://', link['href'])
        for link in gets:
            status, body, _ = self.request(link['href'])
            self.assertEqual(status, 200, link)

    def test_T06_full_and_summary_representations_contain_only_specified_fields(self):
        _, folder, _ = self.folder('Work')
        _, note, _ = self.create('T', 'body', folder=folder['id'])
        self.assertEqual(set(note) - {'links'}, {'id', 'createdAt', 'updatedAt', 'title', 'folderId', 'content'})
        self.assertEqual(set(folder) - {'links'}, {'id', 'createdAt', 'updatedAt', 'name'})
        listing = self.request('/api/v1/notes')[1]['items'][0]
        self.assertEqual(set(listing) - {'links'}, {'id', 'createdAt', 'updatedAt', 'title', 'folderId'})

    def test_T06_allowed_origin_write_exposes_etag_and_location(self):
        status, body, headers = self.request('/api/v1/notes', 'POST', {'title': 'x', 'content': ''},
                                             {'HTTP_ORIGIN': 'https://ui.example.test',
                                              'HTTP_IDEMPOTENCY_KEY': str(uuid.uuid4())})
        self.assertEqual(status, 201)
        self.assertEqual(headers['Access-Control-Allow-Origin'], 'https://ui.example.test')
        exposed = headers['Access-Control-Expose-Headers']
        self.assertIn('ETag', exposed)
        self.assertIn('Location', exposed)

    def test_T06_null_and_disallowed_origins_refused_for_every_mutation_and_change_nothing(self):
        _, note, headers = self.create('keep', 'keep')
        for origin in ('null', 'https://evil.test', 'http://ui.example.test'):
            with self.subTest(origin=origin):
                h = {'HTTP_ORIGIN': origin}
                self.assertEqual(self.request('/api/v1/notes', 'POST', {'title': 'x', 'content': ''},
                                              {**h, 'HTTP_IDEMPOTENCY_KEY': str(uuid.uuid4())})[0], 403)
                self.assertEqual(self.request(headers['Location'], 'PUT', {'title': 'bad', 'content': 'bad'},
                                              {**h, 'HTTP_IF_MATCH': headers['ETag']})[0], 403)
                self.assertEqual(self.request(headers['Location'], 'DELETE',
                                              headers={**h, 'HTTP_IF_MATCH': headers['ETag']})[0], 403)
                self.assertEqual(self.request('/api/v1/notes', 'OPTIONS',
                                              headers={**h, 'HTTP_ACCESS_CONTROL_REQUEST_METHOD': 'POST'})[0], 403)
        self.assertEqual(self.count_notes(), 1)
        self.assertEqual(self.request(headers['Location'])[1]['title'], 'keep')

    def test_T06_every_error_path_uses_problem_json_not_html(self):
        _, note, headers = self.create('E', 'E')
        cases = [
            ('/api/v1/notes', 'POST', None, {'HTTP_IDEMPOTENCY_KEY': str(uuid.uuid4())}, b'{', 400),
            ('/api/v1/notes/n_missing', 'GET', None, {}, None, 404),
            ('/api/v1/notes/', 'GET', None, {}, None, 404),
            ('/api/nope', 'GET', None, {}, None, 404),
            ('/api/v1/notes', 'PATCH', None, {}, None, 405),
            ('/api/', 'GET', None, {'HTTP_ACCEPT': 'text/html'}, None, 406),
            ('/api/v1/notes', 'POST', {'title': 'x', 'content': ''}, {'CONTENT_TYPE': 'text/plain'}, None, 415),
            ('/api/v1/notes', 'POST', {'title': 'x'}, {'HTTP_IDEMPOTENCY_KEY': str(uuid.uuid4())}, None, 422),
            (headers['Location'], 'PUT', {'title': 'x', 'content': ''}, {}, None, 428),
            (headers['Location'], 'PUT', {'title': 'x', 'content': ''}, {'HTTP_IF_MATCH': '"stale"'}, None, 412),
            (headers['Location'], 'DELETE', None, {'HTTP_IF_MATCH': headers['ETag'] + 'x'}, None, 400),
        ]
        for path, method, data, hdrs, raw, expected in cases:
            with self.subTest(path=path, method=method, expected=expected):
                status, body, rh = self.request(path, method, data, hdrs, raw)
                self.assertEqual(status, expected)
                if expected not in (204,):
                    self.assertEqual(rh.get('Content-Type'), 'application/problem+json')
                    self.assertIsInstance(body, dict)
                    self.assertIn('code', body)

    def test_T06_unhandled_failure_is_safe_500_problem_without_exception_text(self):
        with patch.object(self.app, 'dispatch', side_effect=RuntimeError('SECRET-INTERNAL-PATH /data/x')):
            status, body, headers = self.request('/api/v1/notes')
        self.assertEqual(status, 500)
        self.assertEqual(body['code'], 'internal_error')
        self.assertNotIn('SECRET', json.dumps(body))
        self.assertEqual(headers['Content-Type'], 'application/problem+json')

    def test_T06_missing_note_error_carries_collection_navigation_link(self):
        # integrations.md: "Missing-note errors include a `collection` navigation link".
        status, body, _ = self.request('/api/v1/notes/n_does_not_exist')
        self.assertEqual(status, 404)
        rels = {l['rel'] for l in body.get('links', [])}
        self.assertIn('collection', rels)

    def test_T06_search_excerpt_present_only_when_body_matches(self):
        self.create('launch plan', 'nothing relevant in body')
        self.create('unrelated', 'the launch is here')
        items = {i['title']: i for i in self.request('/api/v1/search?q=launch')[1]['items']}
        self.assertIn('excerpt', items['unrelated'])
        self.assertNotIn('excerpt', items['launch plan'])  # title-only match has no body excerpt


# --------------------------------------------------------------------------
# T07 — reads and pagination
# --------------------------------------------------------------------------
class T07Pagination(Harness):
    def test_T07_empty_collection_has_no_next_and_empty_items(self):
        status, body, _ = self.request('/api/v1/notes')
        self.assertEqual((status, body['items']), (200, []))
        self.assertFalse([l for l in body['links'] if l['rel'] == 'next'])

    def test_T07_over_100_tied_timestamps_traversed_exactly_once(self):
        fixed = '2027-01-01T00:00:00.000000Z'
        with patch('api.app.now', return_value=fixed):
            created = [self.create(title=f'n{i}')[1]['id'] for i in range(130)]
        seen, url, pages = [], '/api/v1/notes?limit=25', 0
        while url:
            status, page, _ = self.request(url)
            self.assertEqual(status, 200)
            pages += 1
            seen += [i['id'] for i in page['items']]
            nxt = [l['href'] for l in page['links'] if l['rel'] == 'next']
            url = nxt[0] if nxt else None
        self.assertEqual(pages, 6)
        self.assertEqual(len(seen), 130)
        self.assertEqual(len(set(seen)), 130)
        self.assertEqual(set(seen), set(created))

    def test_T07_cursor_boundary_deleted_and_restart_between_pages_keeps_ordering(self):
        notes = [self.create(title=str(i))[1]['id'] for i in range(6)]
        page1 = self.request('/api/v1/notes?limit=2')[1]
        self.assertEqual([i['id'] for i in page1['items']], notes[:2])
        next_url = next(l['href'] for l in page1['links'] if l['rel'] == 'next')
        boundary = self.request(f'/api/v1/notes/{notes[1]}')
        self.request(f'/api/v1/notes/{notes[1]}', 'DELETE', headers={'HTTP_IF_MATCH': boundary[2]['ETag']})
        self.store.close()
        self.store.start()
        page2 = self.request(next_url)[1]
        self.assertEqual([i['id'] for i in page2['items']], notes[2:4])

    def test_T07_traversal_with_creates_and_edits_between_pages_is_non_snapshot_and_duplicate_free(self):
        originals = [self.create(title=f'orig{i}', content='v0')[1]['id'] for i in range(23)]
        edited_titles = {}  # unvisited originals edited between page requests -> expected new title
        url, visited, pages = '/api/v1/notes?limit=5', [], 0
        while url:
            status, page, _ = self.request(url)
            self.assertEqual(status, 200)
            pages += 1
            self.assertLess(pages, 20, 'traversal did not terminate')
            ids = [i['id'] for i in page['items']]
            self.assertEqual(len(ids), len(set(ids)), 'duplicate id within one page')
            for item in page['items']:
                if item['id'] in edited_titles:
                    self.assertEqual(item['title'], edited_titles[item['id']])  # edits show in summaries
            visited += ids
            nxt = [l['href'] for l in page['links'] if l['rel'] == 'next']
            url = nxt[0] if nxt else None
            if url and pages <= 3:  # between page requests: one create, one edit of an unvisited note
                self.app.probe_once()  # readiness lapses 10 s after a probe; this harness runs no probe loop
                self.assertEqual(self.create(title=f'late{pages}', content='new')[0], 201)
                target = originals[-pages]
                new_title = f'edited{pages}'
                current = self.request(f'/api/v1/notes/{target}')
                self.assertEqual(self.request(f'/api/v1/notes/{target}', 'PUT',
                                              {'title': new_title, 'content': 'v1'},
                                              {'HTTP_IF_MATCH': current[2]['ETag']})[0], 200)
                edited_titles[target] = new_title
        self.assertEqual(len(visited), len(set(visited)), 'an id was returned twice across pages')
        self.assertTrue(set(originals) <= set(visited), 'an unchanged note was skipped')
        self.assertEqual(len(edited_titles), 3)

    def test_T07_invalid_limits_cursors_and_query_params_return_400(self):
        for url in ('/api/v1/notes?limit=0', '/api/v1/notes?limit=101', '/api/v1/notes?limit=-1',
                    '/api/v1/notes?limit=abc', '/api/v1/notes?limit=',
                    '/api/v1/notes?cursor=!!!', '/api/v1/notes?cursor=e30',
                    '/api/v1/notes?limit=1&limit=2', '/api/v1/notes?bogus=1',
                    '/api/v1/search?scope=everything', '/api/v1/notes?q=x'):
            with self.subTest(url=url):
                self.assertEqual(self.request(url)[0], 400)

    def test_T07_fresh_reads_never_return_deleted_content(self):
        _, note, headers = self.create('Gone', 'SECRET-BODY-TEXT')
        self.request(headers['Location'], 'DELETE', headers={'HTTP_IF_MATCH': headers['ETag']})
        status, body, _ = self.request(headers['Location'])
        self.assertEqual(status, 404)
        self.assertNotIn('SECRET-BODY-TEXT', json.dumps(body))
        self.assertNotIn('SECRET-BODY-TEXT', json.dumps(self.request('/api/v1/notes')[1]))
        self.assertNotIn('SECRET-BODY-TEXT', json.dumps(self.request('/api/v1/search?q=secret-body')[1]))


# --------------------------------------------------------------------------
# T08 — create replay
# --------------------------------------------------------------------------
class T08CreateReplay(Harness):
    def test_T08_dropped_201_restart_replay_returns_original_location_etag_and_one_row(self):
        key = str(uuid.uuid4())
        first = self.create('Original', 'body-A', key=key)
        self.store.close()
        self.store.start()
        replay = self.create('Original', 'body-A', key=key)
        self.assertEqual(replay[0], 201)
        self.assertEqual(replay[1], first[1])
        self.assertEqual(replay[2]['Location'], first[2]['Location'])
        self.assertEqual(replay[2]['ETag'], first[2]['ETag'])
        self.assertEqual(self.count_notes(), 1)

    def test_T08_changing_any_decoded_field_under_key_is_409_and_mutates_nothing(self):
        folder = self.folder('F')[1]['id']
        key = str(uuid.uuid4())
        _, note, headers = self.create('Same', 'same', key=key, folder=None)
        variants = [{'title': 'Other', 'content': 'same', 'folderId': None},
                    {'title': 'Same', 'content': 'other', 'folderId': None},
                    {'title': 'Same', 'content': 'same', 'folderId': folder}]
        for body in variants:
            with self.subTest(body=body):
                st, _, _ = self.request('/api/v1/notes', 'POST', body, {'HTTP_IDEMPOTENCY_KEY': key})
                self.assertEqual(st, 409)
        self.assertEqual(self.count_notes(), 1)
        self.assertEqual(self.request(headers['Location'])[1]['title'], 'Same')

    def test_T08_omitted_and_null_folder_are_equal_for_replay(self):
        key = str(uuid.uuid4())
        first = self.request('/api/v1/notes', 'POST', {'title': 'x', 'content': 'y'},
                             {'HTTP_IDEMPOTENCY_KEY': key})
        second = self.request('/api/v1/notes', 'POST', {'title': 'x', 'content': 'y', 'folderId': None},
                              {'HTTP_IDEMPOTENCY_KEY': key})
        self.assertEqual(first[0], 201)
        self.assertEqual(second[0], 201)
        self.assertEqual(second[1]['id'], first[1]['id'])
        self.assertEqual(self.count_notes(), 1)

    def test_T08_replay_after_edit_returns_original_response_not_current_state(self):
        key = str(uuid.uuid4())
        _, note, headers = self.create('v1', 'v1 body', key=key)
        self.request(headers['Location'], 'PUT', {'title': 'v2', 'content': 'v2 body'},
                     {'HTTP_IF_MATCH': headers['ETag']})
        replay = self.create('v1', 'v1 body', key=key)
        self.assertEqual(replay[1]['title'], 'v1')
        self.assertEqual(replay[2]['ETag'], headers['ETag'])

    def test_T08_retention_survives_controlled_clock_beyond_24_hours(self):
        key = str(uuid.uuid4())
        first = self.create('Retained', key=key)
        later = time.time() + 25 * 3600
        with patch('time.time', return_value=later):
            replay = self.create('Retained', key=key)
        self.assertEqual(replay[1]['id'], first[1]['id'])
        self.assertEqual(self.count_notes(), 1)

    def test_T08_expired_or_deleted_resource_replay_is_original_then_get_404(self):
        key = str(uuid.uuid4())
        first = self.create('Del', key=key)
        self.request(first[2]['Location'], 'DELETE', headers={'HTTP_IF_MATCH': first[2]['ETag']})
        self.assertEqual(self.create('Del', key=key)[1]['id'], first[1]['id'])
        self.assertEqual(self.request(first[2]['Location'])[0], 404)


# --------------------------------------------------------------------------
# T09 — conditional writes
# --------------------------------------------------------------------------
class T09ConditionalWrites(Harness):
    def test_T09_second_writer_with_same_revision_gets_412_and_content_is_winner(self):
        _, note, headers = self.create('base', 'base')
        url, etag = headers['Location'], headers['ETag']
        self.assertEqual(self.request(url, 'PUT', {'title': 'A', 'content': 'A-body'},
                                      {'HTTP_IF_MATCH': etag})[0], 200)
        self.assertEqual(self.request(url, 'PUT', {'title': 'B', 'content': 'B-body'},
                                      {'HTTP_IF_MATCH': etag})[0], 412)
        saved = self.request(url)[1]
        self.assertEqual((saved['title'], saved['content']), ('A', 'A-body'))

    def test_T09_stale_delete_cannot_remove_winner(self):
        _, note, headers = self.create('keep', 'keep')
        url, old = headers['Location'], headers['ETag']
        self.request(url, 'PUT', {'title': 'winner', 'content': 'w'}, {'HTTP_IF_MATCH': old})
        self.assertEqual(self.request(url, 'DELETE', headers={'HTTP_IF_MATCH': old})[0], 412)
        self.assertEqual(self.request(url)[1]['title'], 'winner')

    def test_T09_put_keeps_folder_and_url_and_rejects_membership_field(self):
        folder = self.folder('Keep')[1]['id']
        _, note, headers = self.create('n', 'n', folder=folder)
        url = headers['Location']
        status, body, h2 = self.request(url, 'PUT', {'title': 'n2', 'content': 'n2', 'folderId': None},
                                        {'HTTP_IF_MATCH': headers['ETag']})
        self.assertEqual(status, 422)  # membership is not editable through PUT
        status, body, h2 = self.request(url, 'PUT', {'title': 'n2', 'content': 'n2'},
                                        {'HTTP_IF_MATCH': headers['ETag']})
        self.assertEqual(status, 200)
        self.assertEqual(body['folderId'], folder)
        self.assertEqual(body['id'], note['id'])

    def test_T09_deleting_last_member_keeps_folder_and_unrelated_notes(self):
        folder = self.folder('Solo')[1]['id']
        _, only, oh = self.create('only', folder=folder)
        _, other, _ = self.create('other')
        self.request(oh['Location'], 'DELETE', headers={'HTTP_IF_MATCH': oh['ETag']})
        self.assertEqual(self.request(f'/api/v1/folders/{folder}')[0], 200)
        self.assertEqual(self.request(f'/api/v1/notes/{other["id"]}')[0], 200)

    def test_T09_lost_success_reconciled_by_get_and_deleted_id_inert(self):
        _, note, headers = self.create('old', 'old')
        url = headers['Location']
        self.request(url, 'PUT', {'title': 'new', 'content': 'SECRET-NEW-BODY'},
                     {'HTTP_IF_MATCH': headers['ETag']})  # response deliberately ignored
        status, current, ch = self.request(url)
        self.assertEqual((current['title'], current['content']), ('new', 'SECRET-NEW-BODY'))
        self.assertNotEqual(ch['ETag'], headers['ETag'])
        self.request(url, 'DELETE', headers={'HTTP_IF_MATCH': ch['ETag']})
        status, body, _ = self.request(url, 'PUT', {'title': 'resurrect', 'content': 'x'},
                                       {'HTTP_IF_MATCH': ch['ETag']})
        self.assertEqual(status, 404)
        self.assertNotIn('SECRET-NEW-BODY', json.dumps(body))
        self.assertEqual(self.count_notes(), 0)


# --------------------------------------------------------------------------
# T10 — folders, move, search (API side)
# --------------------------------------------------------------------------
class T10FoldersSearch(Harness):
    def test_T10_link_following_flow_create_find_move_remove(self):
        entry = self.request('/api/')[1]
        links = {l['rel']: l for l in entry['links']}
        status, folder, fh = self.request(links['create-folder']['href'], 'POST', {'name': 'Work'},
                                          {'HTTP_IDEMPOTENCY_KEY': str(uuid.uuid4())})
        self.assertEqual(status, 201)
        folder_links = {l['rel']: l for l in folder['links']}
        self.assertEqual(set(folder_links) & {'self', 'edit', 'delete', 'notes'}, {'self', 'edit', 'delete', 'notes'})
        status, note, nh = self.request(links['create-note']['href'], 'POST',
                                        {'title': 'Meeting', 'content': 'needle in body', 'folderId': folder['id']},
                                        {'HTTP_IDEMPOTENCY_KEY': str(uuid.uuid4())})
        self.assertEqual(status, 201)
        note_links = {l['rel']: l for l in note['links']}
        found = self.request(links['search']['href'] + '?q=NEEDLE')[1]['items']
        self.assertEqual([i['id'] for i in found], [note['id']])
        moved = self.request(note_links['move']['href'], 'PUT', {'folderId': None},
                             {'HTTP_IF_MATCH': nh['ETag']})
        self.assertEqual(moved[0], 200)
        unfiled = self.request(links['unfiled']['href'])[1]['items']
        self.assertEqual([i['id'] for i in unfiled], [note['id']])
        self.assertEqual(self.request(folder_links['delete']['href'], 'DELETE',
                                      headers={'HTTP_IF_MATCH': fh['ETag']})[0], 204)
        folder_ids = [f['id'] for f in self.request('/api/v1/folders')[1]['items']]
        self.assertNotIn(folder['id'], folder_ids)
        # External read agrees with the UI-facing listing: same note, same membership.
        everything = self.request('/api/v1/notes')[1]['items']
        self.assertEqual([(i['id'], i['folderId']) for i in everything], [(note['id'], None)])

    def test_T10_stale_moves_and_edits_rejected_and_missing_target_changes_nothing(self):
        f1 = self.folder('F1')[1]['id']
        _, note, nh = self.create('n', 'n', folder=f1)
        moved_url = nh['Location'] + '/folder'
        stale = nh['ETag']
        self.request(nh['Location'], 'PUT', {'title': 'edit', 'content': 'edit'}, {'HTTP_IF_MATCH': stale})
        self.assertEqual(self.request(moved_url, 'PUT', {'folderId': None}, {'HTTP_IF_MATCH': stale})[0], 412)
        current = self.request(nh['Location'])
        self.assertEqual(current[1]['folderId'], f1)
        self.assertEqual(self.request(nh['Location'] + '/folder', 'PUT', {'folderId': 'f_missing'},
                                      {'HTTP_IF_MATCH': current[2]['ETag']})[0], 404)
        after = self.request(nh['Location'])[1]
        self.assertEqual((after['folderId'], after['title']), (f1, 'edit'))

    def test_T10_folder_key_replay_survives_restart_and_is_scoped_separately_from_notes(self):
        key = str(uuid.uuid4())
        first = self.folder('Keyed', key=key)
        self.store.close()
        self.store.start()
        replay = self.folder('Keyed', key=key)
        self.assertEqual(replay[0], 201)
        self.assertEqual(replay[1]['id'], first[1]['id'])
        self.assertEqual(self.folder('Different', key=key)[0], 409)
        # Same key on a note is a different scope and must create a note.
        self.assertEqual(self.create('note with same key', key=key)[0], 201)
        self.assertEqual(len(self.request('/api/v1/folders')[1]['items']), 1)

    def test_T10_search_blank_duplicate_internal_spaces_and_cursor_context(self):
        for i in range(3):
            self.create(title='launch', content='launch body')
        self.create('other', 'nothing')
        everything = self.request('/api/v1/search?q=%20%20%20')[1]['items']
        self.assertEqual(len(everything), 4)  # blank query returns All notes
        self.assertEqual(len({i['id'] for i in self.request('/api/v1/search?q=launch')[1]['items']}), 3)
        page = self.request('/api/v1/search?q=launch&limit=2')[1]
        nxt = next(l['href'] for l in page['links'] if l['rel'] == 'next')
        self.assertEqual(self.request(nxt.replace('q=launch', 'q=other'))[0], 400)
        self.assertEqual(self.request(nxt.replace('q=launch', 'q=launch&scope=unfiled'))[0], 400)


    def _race(self, *calls):
        """Run each zero-argument call in its own thread, released together by a barrier."""
        barrier = threading.Barrier(len(calls))

        def run(call):
            barrier.wait(timeout=5)
            return call()
        with concurrent.futures.ThreadPoolExecutor(max_workers=len(calls)) as pool:
            return [f.result(timeout=30) for f in [pool.submit(run, c) for c in calls]]

    @staticmethod
    def _busy_codes(*results):
        # A 204 body is bytes, not a problem document; only 503 results carry a code to check.
        return {r[1]['code'] for r in results if r[0] == 503}

    def _assert_store_consistent(self):
        conn = self.store.connect()
        try:
            self.assertEqual(conn.execute('PRAGMA quick_check').fetchone()[0], 'ok')
            self.assertEqual(conn.execute('PRAGMA foreign_key_check').fetchall(), [])
            self.assertEqual(conn.execute('SELECT COUNT(*) FROM notes WHERE folderId IS NOT NULL'
                                          ' AND folderId NOT IN (SELECT id FROM folders)').fetchone()[0], 0)
        finally:
            conn.close()

    def test_T10_create_in_folder_racing_folder_deletion_has_one_documented_outcome(self):
        # Documented outcomes: create 201 then delete 409 (folder not empty), or delete 204 then
        # create 404 (missing folder, never implicit creation). 503 database_busy is the only other case.
        for round_no in range(25):
            with self.subTest(round=round_no):
                # Readiness lapses 10 s after the last probe and this harness runs no probe loop;
                # a slow round under load would otherwise make setup fail with 503 not-ready.
                self.app.probe_once()
                folder_id = self.folder(f'Race {round_no}')[1]['id']
                folder_tag = self.request(f'/api/v1/folders/{folder_id}')[2]['ETag']
                created, deleted = self._race(
                    lambda: self.create(f'in {round_no}', 'x', folder=folder_id),
                    lambda: self.request(f'/api/v1/folders/{folder_id}', 'DELETE',
                                         headers={'HTTP_IF_MATCH': folder_tag}))
                pair = (created[0], deleted[0])
                if 503 in pair:
                    self.assertEqual(self._busy_codes(created, deleted), {'database_busy'})
                else:
                    self.assertIn(pair, {(201, 409), (404, 204)})
                folder_exists = self.request(f'/api/v1/folders/{folder_id}')[0] == 200
                if pair == (201, 409):
                    self.assertTrue(folder_exists)
                    self.assertEqual(self.request(created[2]['Location'])[1]['folderId'], folder_id)
                if pair == (404, 204):
                    self.assertFalse(folder_exists)
                self._assert_store_consistent()

    def test_T10_move_into_folder_racing_folder_deletion_has_one_documented_outcome(self):
        # Documented outcomes: move 200 then delete 409, or delete 204 then move 404.
        for round_no in range(25):
            with self.subTest(round=round_no):
                self.app.probe_once()  # see the readiness note in the create race test
                folder_id = self.folder(f'Target {round_no}')[1]['id']
                folder_tag = self.request(f'/api/v1/folders/{folder_id}')[2]['ETag']
                _, note, nh = self.create(f'loose {round_no}', 'x')
                moved, deleted = self._race(
                    lambda: self.request(nh['Location'] + '/folder', 'PUT', {'folderId': folder_id},
                                         {'HTTP_IF_MATCH': nh['ETag']}),
                    lambda: self.request(f'/api/v1/folders/{folder_id}', 'DELETE',
                                         headers={'HTTP_IF_MATCH': folder_tag}))
                pair = (moved[0], deleted[0])
                if 503 in pair:
                    self.assertEqual(self._busy_codes(moved, deleted), {'database_busy'})
                else:
                    self.assertIn(pair, {(200, 409), (404, 204)})
                current = self.request(nh['Location'])[1]
                if pair == (200, 409):
                    self.assertEqual(current['folderId'], folder_id)
                    self.assertEqual(self.request(f'/api/v1/folders/{folder_id}')[0], 200)
                if pair == (404, 204):
                    self.assertIsNone(current['folderId'])
                    self.assertEqual(self.request(f'/api/v1/folders/{folder_id}')[0], 404)
                self._assert_store_consistent()


# --------------------------------------------------------------------------
# T17 — health, readiness, shutdown, diagnostics
# --------------------------------------------------------------------------
class FakeEvent:
    def __init__(self, stop_after):
        self.calls, self.stop_after = [], stop_after
        self._set = False

    def wait(self, timeout):
        self.calls.append(timeout)
        return len(self.calls) > self.stop_after

    def is_set(self):
        return self._set

    def set(self):
        self._set = True


class T17Health(Harness):
    def test_T17_probe_cadence_is_5_seconds(self):
        app = self.app
        app.stopping = FakeEvent(stop_after=3)
        with patch.object(app, 'probe_once') as probe:
            app.probe_loop()
        self.assertEqual(app.stopping.calls, [5, 5, 5, 5])
        self.assertEqual(probe.call_count, 3)

    def test_T17_probe_deadline_is_bounded_under_lock_and_fails_readiness(self):
        held = self.raw_conn()
        held.execute('BEGIN IMMEDIATE')
        started = time.monotonic()
        try:
            self.app.probe_once()
            elapsed = time.monotonic() - started
            self.assertLess(elapsed, 1.0)
            self.assertFalse(self.app.ready())
            status, body, _ = self.request('/health/ready')
            self.assertEqual(status, 503)
            self.assertEqual(body['status'], 'database_busy')
        finally:
            held.execute('ROLLBACK')
            held.close()

    def test_T17_storage_fault_recovers_on_next_probe_after_restore(self):
        self.app.probe_once()
        self.assertTrue(self.app.ready())
        db = self.store.path
        aside = db.with_name('aside.sqlite3')
        os.rename(db, aside)
        try:
            self.app.probe_once()
            self.assertFalse(self.app.ready())
            self.assertEqual(self.request('/health/ready')[0], 503)
        finally:
            os.rename(aside, db)
        self.app.probe_once()
        self.assertTrue(self.app.ready())
        self.assertEqual(self.request('/health/ready')[0], 200)

    def test_T17_success_expires_after_10_seconds_without_probe(self):
        self.app.probe_once()
        base = time.monotonic()
        with patch('api.app.time.monotonic', return_value=base + 9.9):
            self.assertTrue(self.app.ready())
        with patch('api.app.time.monotonic', return_value=base + 10.1):
            self.assertFalse(self.app.ready())

    def test_T17_startup_under_contention_is_bounded(self):
        held = self.raw_conn()
        held.execute('BEGIN IMMEDIATE')
        started = time.monotonic()
        try:
            with self.assertRaises(Exception):
                Store(self.root / 'data').start()
        finally:
            held.execute('ROLLBACK')
            held.close()
        self.assertLess(time.monotonic() - started, 5.0)

    def test_T17_logs_identify_failed_request_and_omit_note_content(self):
        with patch.object(App, 'mutate', side_effect=RuntimeError('boom SECRET-CONTENT-Q9')):
            with self.assertLogs(level='ERROR') as captured:
                status, body, headers = self.create('t', 'SECRET-CONTENT-Q9')
        self.assertEqual(status, 500)
        text = '\n'.join(captured.output)
        self.assertIn(body['requestId'], text)
        self.assertNotIn('SECRET-CONTENT-Q9', text)
        self.assertNotIn('boom', text)


class T17Shutdown(unittest.TestCase):
    """SIGTERM against a real `python -m api serve` process, under write load."""

    @staticmethod
    def _free_port():
        s = socket.socket()
        s.bind(('127.0.0.1', 0))
        port = s.getsockname()[1]
        s.close()
        return port

    def _sigterm_under_load(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(remove_tree, tmp)  # LOC-13 D5: cleanup goes through the guard
        data, web = tmp / 'data', tmp / 'web'
        data.mkdir()
        web.mkdir()
        (web / 'index.html').write_text('<main>PaperClip</main>')
        env = {**os.environ, 'PYTHONPATH': str(REPO) + os.pathsep + os.environ.get('PYTHONPATH', '')}
        subprocess.run([sys.executable, '-m', 'api', 'init', '--data', str(data)], cwd=REPO, env=env,
                       check=True, capture_output=True)
        port = self._free_port()
        server = subprocess.Popen([sys.executable, '-m', 'api', 'serve', '--data', str(data),
                                   '--assets', str(web), '--port', str(port)],
                                  cwd=REPO, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        stderr = b''
        try:
            for _ in range(100):
                try:
                    c = http.client.HTTPConnection('127.0.0.1', port, timeout=1)
                    c.request('GET', '/health/ready')
                    ready = c.getresponse().status == 200
                    c.close()
                    if ready:
                        break
                except OSError:
                    time.sleep(0.1)
            else:
                self.fail('server never became ready')

            acked = []
            # One record per attempted write: (start time, sent after SIGTERM?, outcome).
            # outcome is the HTTP status, or the exception class name for a write that got no response.
            records = []
            record_lock = threading.Lock()
            stop_sending, term_sent = threading.Event(), threading.Event()
            exited = threading.Event()
            exit_at = []

            def reap():
                # Poll at 1 ms so the exit time is accurate to about a millisecond.
                while server.poll() is None:
                    time.sleep(0.001)
                exit_at.append(time.monotonic())
                exited.set()

            def writer():
                conn = http.client.HTTPConnection('127.0.0.1', port, timeout=10)
                while not stop_sending.is_set():
                    body = json.dumps({'title': 'W', 'content': 'x' * 50000}).encode()
                    sent_after_term = term_sent.is_set()
                    started_at = time.monotonic()
                    try:
                        conn.request('POST', '/api/v1/notes', body, {
                            'Content-Type': 'application/json', 'Idempotency-Key': uuid.uuid4().hex})
                        resp = conn.getresponse()
                        payload = resp.read()
                        if resp.status == 201:
                            acked.append(json.loads(payload)['id'])
                        outcome = resp.status
                    except (OSError, http.client.HTTPException) as e:
                        conn.close()
                        conn = http.client.HTTPConnection('127.0.0.1', port, timeout=10)
                        outcome = type(e).__name__
                        time.sleep(0.02)
                    with record_lock:
                        records.append((started_at, sent_after_term, outcome))
                conn.close()

            threads = [threading.Thread(target=writer, daemon=True) for _ in range(4)]
            reaper = threading.Thread(target=reap, daemon=True)
            reaper.start()
            for t in threads:
                t.start()
            deadline = time.monotonic() + 30
            while len(acked) < 20 and time.monotonic() < deadline:
                time.sleep(0.05)
            term_at = time.monotonic()
            server.send_signal(signal.SIGTERM)
            term_sent.set()
            if not exited.wait(40):
                self.fail('server did not exit within 40s of SIGTERM')
            exit_after = exit_at[0] - term_at
            time.sleep(0.5)
            stop_sending.set()
            for t in threads:
                t.join(timeout=15)
            with record_lock:
                snapshot = list(records)
            # A write that started before the process exited reached a live server; the
            # outcomes below are for those writes. A refused connection means the TCP connect
            # itself failed, so the write never reached the server and is not counted.
            alive_after_term = [o for (s, sent, o) in snapshot
                                if sent and s < exit_at[0] and o != 'ConnectionRefusedError']
            after_exit = [o for (s, sent, o) in snapshot if sent and s >= exit_at[0]]
        finally:
            if server.poll() is None:
                server.kill()
                server.wait()
            stderr = server.stderr.read()
            server.stdout.close()
            server.stderr.close()

        store = Store(data)
        store.start()
        try:
            conn = store.connect()
            quick = conn.execute('PRAGMA quick_check').fetchone()[0]
            present = {r[0] for r in conn.execute('SELECT id FROM notes')}
            conn.close()
        finally:
            store.close()
        return {'acked': acked, 'after_term': [o for (s, sent, o) in snapshot if sent],
                'alive_after_term': alive_after_term, 'after_exit': after_exit,
                'exit_after': exit_after, 'stderr': stderr, 'quick_check': quick, 'present': present}

    def test_T17_sigterm_exit_within_20s_and_no_new_success_after_term(self):
        r = self._sigterm_under_load()
        self.assertLessEqual(r['exit_after'], 20.0)
        self.assertNotIn(201, [s for s in r['after_term'] if isinstance(s, int)],
                         'a write sent after SIGTERM was acknowledged')

    def test_T17_acknowledged_notes_survive_sigterm_with_intact_storage(self):
        r = self._sigterm_under_load()
        self.assertEqual(r['quick_check'], 'ok')
        self.assertEqual([a for a in r['acked'] if a not in r['present']], [])

    def test_T17_new_writes_during_shutdown_receive_503_not_connection_refused(self):
        r = self._sigterm_under_load()
        alive = r['alive_after_term']
        self.assertNotIn(201, alive, 'a write that reached the live server after SIGTERM was acknowledged')
        self.assertGreaterEqual(alive.count(503), 1,
                                f'no write reached the live server and got 503; outcomes: {alive}')
        # Any other outcome (reset, disconnect, timeout, other status) on a write the live server
        # received is a defect. Writes that started after exit are excluded: they could not reach it.
        failures = [o for o in alive if o != 503]
        self.assertEqual(failures, [], f'writes the live server received after SIGTERM did not get 503: '
                                       f'{sorted(map(str, set(failures)))} (total {len(failures)} of {len(alive)})')

    def test_T17_shutdown_is_clean_without_worker_tracebacks(self):
        r = self._sigterm_under_load()
        self.assertNotIn(b'Traceback', r['stderr'], r['stderr'][-600:])


if __name__ == '__main__':
    unittest.main()
