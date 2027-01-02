import concurrent.futures
import io
import json
from pathlib import Path
import re
import signal
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
import uuid
from api import __version__
from api.app import App
from api.storage import Store


class ApiTests(unittest.TestCase):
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
        return status, json.loads(output) if output else None, response_headers

    def create(self, title='Test', content='Body', key=None, folder=None):
        return self.request('/api/v1/notes', 'POST', {'title': title, 'content': content, 'folderId': folder},
                            {'HTTP_IDEMPOTENCY_KEY': key or str(uuid.uuid4())})

    def folder(self, name):
        return self.request('/api/v1/folders', 'POST', {'name': name}, {'HTTP_IDEMPOTENCY_KEY': str(uuid.uuid4())})

    def test_discovery_crud_and_stale_writes(self):
        self.assertEqual(self.request()[0], 200)
        status, note, headers = self.create('  Unicode 📝  ', '# body\n\n    indent\n')
        self.assertEqual(status, 201)
        self.assertEqual(note['title'], 'Unicode 📝')
        url = headers['Location']
        self.assertEqual(self.request(url)[1], note)
        put = self.request(url, 'PUT', {'title': 'New', 'content': ''}, {'HTTP_IF_MATCH': headers['ETag']})
        self.assertEqual(put[0], 200)
        self.assertNotEqual(put[2]['ETag'], headers['ETag'])
        self.assertEqual(self.request(url, 'DELETE', headers={'HTTP_IF_MATCH': headers['ETag']})[0], 412)
        self.assertEqual(self.request(url, 'DELETE')[0], 428)
        self.assertEqual(self.request(url, 'DELETE', headers={'HTTP_IF_MATCH': '*'})[0], 400)
        self.assertEqual(self.request(url, 'DELETE', headers={'HTTP_IF_MATCH': put[2]['ETag']})[0], 204)
        self.assertEqual(self.request(url)[0], 404)
        self.assertEqual(self.request(url, 'PUT', {'title': 'Ghost', 'content': ''}, {'HTTP_IF_MATCH': put[2]['ETag']})[0], 404)

    def test_replay_survives_restart_edit_and_delete(self):
        key = str(uuid.uuid4())
        original = self.create(key=key)
        self.store.close()
        self.store.start()
        replay = self.create(key=key)
        self.assertEqual(original[:2], replay[:2])
        self.assertEqual(original[2]['ETag'], replay[2]['ETag'])
        self.assertEqual(self.create(title='Different', key=key)[0], 409)
        self.request(original[2]['Location'], 'DELETE', headers={'HTTP_IF_MATCH': original[2]['ETag']})
        self.assertEqual(self.create(key=key)[:2], original[:2])
        self.assertEqual(self.request(original[2]['Location'])[0], 404)
        self.assertEqual(len(self.request('/api/v1/notes')[1]['items']), 0)

    def test_concurrent_equal_creates_and_competing_updates(self):
        key = str(uuid.uuid4())
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
            results = list(pool.map(lambda _: self.create(key=key), range(5)))
        self.assertEqual({r[0] for r in results}, {201})
        self.assertEqual(len({r[1]['id'] for r in results}), 1)
        headers = results[0][2]
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda n: self.request(headers['Location'], 'PUT',
                       {'title': str(n), 'content': str(n)}, {'HTTP_IF_MATCH': headers['ETag']}), range(2)))
        self.assertEqual(sorted(r[0] for r in results), [200, 412])

    def test_validation_atomicity_and_transport(self):
        self.assertEqual(self.create(title='')[1]['title'], 'Untitled note')
        self.assertEqual(self.create(title='📝'*200)[0], 201)
        self.assertEqual(self.create(title='📝'*201)[0], 422)
        self.assertEqual(self.create(title='a\nb')[0], 422)
        self.assertEqual(self.create(content='📝'*262145)[0], 413)  # JSON escaping transport limit first
        data = json.dumps({'title': 'x', 'content': '📝'*262145}, ensure_ascii=False).encode()
        self.assertEqual(self.request('/api/v1/notes', 'POST', raw=data)[0], 422)
        for data in ({'title': 'x'}, {'title': 'x', 'content': None}, {'title': 'x', 'content': '', 'id': 'x'}):
            self.assertEqual(self.request('/api/v1/notes', 'POST', data)[0], 422)
        self.assertEqual(self.request('/api/v1/notes', 'POST', raw=b'{"title":"x","title":"y","content":""}')[0], 400)
        self.assertEqual(self.request('/api/v1/notes', 'POST', raw=b'{')[0], 400)
        self.assertEqual(self.request('/api/v1/notes', 'POST', {}, {'CONTENT_TYPE': 'text/plain'})[0], 415)
        self.assertEqual(self.request('/api/v1/notes', 'PATCH')[0], 405)
        self.assertEqual(self.request('/api/v1/notes?unknown=1')[0], 400)
        self.assertEqual(self.request('/api/', headers={'HTTP_ACCEPT': 'text/html'})[0], 406)

    def test_folders_moves_search_and_membership_preservation(self):
        _, folder, fh = self.folder(' Work ')
        self.assertEqual(self.folder('work')[0], 409)
        self.assertEqual(self.folder('Unfiled')[0], 422)
        _, note, nh = self.create('Straße', 'literal a*b text', folder=folder['id'])
        search = self.request('/api/v1/search?q=STRASSE')[1]['items']
        self.assertEqual([n['id'] for n in search], [note['id']])
        self.assertEqual(len(self.request('/api/v1/search?q=a%2Ab')[1]['items']), 1)
        self.assertEqual(len(self.request('/api/v1/search?q=a.*b')[1]['items']), 0)
        self.assertEqual(self.request(fh['Location'], 'DELETE', headers={'HTTP_IF_MATCH': fh['ETag']})[0], 409)
        edited = self.request(nh['Location'], 'PUT', {'title': 'Changed', 'content': 'Saved'}, {'HTTP_IF_MATCH': nh['ETag']})
        self.assertEqual(edited[1]['folderId'], folder['id'])
        moved = self.request(nh['Location'] + '/folder', 'PUT', {'folderId': None}, {'HTTP_IF_MATCH': edited[2]['ETag']})
        self.assertEqual(moved[1]['content'], 'Saved')
        self.assertEqual(len(self.request('/api/v1/search?scope=unfiled')[1]['items']), 1)
        self.assertEqual(self.request(fh['Location'], 'DELETE', headers={'HTTP_IF_MATCH': fh['ETag']})[0], 204)

    def test_keyset_pagination_deleted_boundary_and_context(self):
        notes = [self.create(title=str(i)) for i in range(5)]
        page = self.request('/api/v1/notes?limit=2')[1]
        next_url = next(l['href'] for l in page['links'] if l['rel'] == 'next')
        self.request(notes[1][2]['Location'], 'DELETE', headers={'HTTP_IF_MATCH': notes[1][2]['ETag']})
        following = self.request(next_url)[1]
        self.assertEqual([i['id'] for i in following['items']], [n[1]['id'] for n in notes[2:4]])
        self.assertEqual(self.request(next_url.replace('limit=2', 'limit=3'))[0], 400)
        self.assertEqual(self.request('/api/v1/notes?cursor=garbage')[0], 400)

    def test_cors_denies_actual_mutation(self):
        denied = self.request('/api/v1/notes', 'POST', {'title': 'x', 'content': ''},
                              {'HTTP_ORIGIN': 'https://evil.test', 'HTTP_IDEMPOTENCY_KEY': str(uuid.uuid4())})
        self.assertEqual(denied[0], 403)
        self.assertNotIn('Access-Control-Allow-Origin', denied[2])
        allowed = self.request('/api/v1/notes', 'OPTIONS', headers={'HTTP_ORIGIN': 'https://ui.example.test', 'HTTP_ACCESS_CONTROL_REQUEST_METHOD': 'POST'})
        self.assertEqual(allowed[0], 204)
        self.assertEqual(allowed[2]['Access-Control-Allow-Origin'], 'https://ui.example.test')
        self.assertNotIn('Access-Control-Allow-Credentials', allowed[2])

    def test_contention_bounded_and_recovers(self):
        conn = self.store.connect()
        conn.execute('BEGIN IMMEDIATE')
        started = time.monotonic()
        try:
            result = self.create()
            self.assertEqual(result[0], 503)
            self.assertEqual(result[1]['code'], 'database_busy')
            self.assertLess(time.monotonic()-started, 5)
        finally:
            conn.close()
        self.assertEqual(self.create()[0], 201)

    def test_failed_transaction_rolls_back_all_fields(self):
        _, note, headers = self.create()
        def failed(conn):
            conn.execute('UPDATE notes SET title="partial" WHERE id=?', (note['id'],))
            raise RuntimeError('simulated failure')
        with self.assertRaises(RuntimeError):
            self.store.write(failed)
        self.assertEqual(self.request(headers['Location'])[1], note)

    def test_full_disk_maps_507_without_acknowledgement(self):
        conn = self.store.connect()
        # Real SQLite page exhaustion on a disposable database.
        pages = conn.execute('PRAGMA page_count').fetchone()[0]
        conn.execute(f'PRAGMA max_page_count={pages}')
        real_connect = self.store.connect
        def limited(*args, **kwargs):
            c = real_connect(*args, **kwargs)
            c.execute(f'PRAGMA max_page_count={pages}')
            return c
        try:
            with patch.object(self.store, 'connect', side_effect=limited):
                result = self.create(content='x'*200000)
            self.assertEqual(result[0], 507)
            self.assertEqual(len(self.request('/api/v1/notes')[1]['items']), 0)
            self.assertFalse(self.app.ready())
        finally:
            conn.close()
        self.app.probe_once()
        self.assertTrue(self.app.ready())

    def test_startup_safety_and_schema(self):
        with self.assertRaises(RuntimeError):
            Store(self.root / 'data').start()
        self.store.close()
        with self.assertRaises(RuntimeError):
            self.store.initialize()
        self.store.marker.rename(self.root / 'marker-kept')
        with self.assertRaises(RuntimeError):
            self.store.start()
        (self.root / 'marker-kept').rename(self.store.marker)
        conn = self.store.connect()
        conn.execute('PRAGMA user_version=999')
        conn.close()
        with self.assertRaises(RuntimeError):
            self.store.start()

    def test_shutdown_blocks_writes(self):
        self.app.stopping.set()
        self.assertEqual(self.request('/health/ready')[0], 503)
        self.assertEqual(self.create()[0], 503)
        self.assertEqual(self.request('/health/live')[0], 200)

    def test_shutdown_write_refusal_uses_temporarily_unavailable(self):
        self.app.stopping.set()
        status, doc, _ = self.create()
        self.assertEqual(status, 503)
        self.assertEqual(doc['code'], 'temporarily_unavailable')
        self.assertTrue(doc['retryable'])

    def test_unready_storage_write_refusal_keeps_storage_unavailable(self):
        self.app.last_probe = 0
        status, doc, _ = self.create()
        self.assertEqual(status, 503)
        self.assertEqual(doc['code'], 'storage_unavailable')

    def test_disallowed_origin_message_names_public_origin_setting(self):
        status, doc, _ = self.request('/api/v1/notes', 'POST', {'title': 'x', 'content': 'y', 'folderId': None},
                                      {'HTTP_ORIGIN': 'https://evil.example.test',
                                       'HTTP_IDEMPOTENCY_KEY': 'k' * 16})
        self.assertEqual(status, 403)
        self.assertEqual(doc['code'], 'origin_not_allowed')
        self.assertIn('PAPERCLIP_PUBLIC_ORIGIN', doc['detail'])
        self.assertNotIn('evil.example.test', doc['detail'])


class ProcessLogTests(unittest.TestCase):
    """Runs `python -m api` the way an operator does and checks its console output."""
    LINE = r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d{3} (INFO|ERROR) '

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.repo = Path(__file__).resolve().parents[1]
        (self.root / 'web').mkdir()
        (self.root / 'web/index.html').write_text('<main>PaperClip</main>')

    def tearDown(self):
        self.tmp.cleanup()

    @staticmethod
    def free_port():
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            return sock.getsockname()[1]

    def api(self, *args, **kwargs):
        return subprocess.Popen([sys.executable, '-m', 'api', *args], cwd=self.repo,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, **kwargs)

    def test_startup_failure_logs_one_timestamped_reason_without_traceback(self):
        missing = self.root / 'missing-data'
        proc = self.api('serve', '--data', str(missing), '--assets', str(self.root / 'web'),
                        '--port', str(self.free_port()))
        _, err = proc.communicate(timeout=60)
        self.assertEqual(proc.returncode, 1)
        self.assertNotIn('Traceback', err)
        lines = [line for line in err.splitlines() if line.strip()]
        self.assertEqual(len(lines), 1, err)
        self.assertRegex(lines[0], self.LINE + r'startup_failed reason=Data directory missing')
        self.assertNotIn(str(missing), err)

    def test_normal_start_logs_one_timestamped_line_with_version(self):
        data = self.root / 'data'
        data.mkdir()
        init = subprocess.run([sys.executable, '-m', 'api', 'init', '--data', str(data)],
                              cwd=self.repo, capture_output=True, text=True, timeout=60)
        self.assertEqual(init.returncode, 0, init.stderr)
        log = self.root / 'serve.log'
        with log.open('w') as sink:
            proc = subprocess.Popen([sys.executable, '-m', 'api', 'serve', '--data', str(data),
                                     '--assets', str(self.root / 'web'), '--port', str(self.free_port())],
                                    cwd=self.repo, stdout=sink, stderr=subprocess.STDOUT, text=True)
            try:
                deadline = time.monotonic() + 30
                while time.monotonic() < deadline and 'listening on port' not in log.read_text():
                    self.assertIsNone(proc.poll(), log.read_text())
                    time.sleep(0.1)
            finally:
                proc.send_signal(signal.SIGTERM)
                proc.wait(timeout=30)
        text = log.read_text()
        lines = [line for line in text.splitlines() if 'listening on port' in line]
        self.assertEqual(len(lines), 1, text)
        self.assertRegex(lines[0], self.LINE + r'PaperClip API ' + re.escape(__version__) + r' listening on port \d+$')
        self.assertNotIn('Traceback', text)

    @staticmethod
    def private_address():
        """A non-loopback address of this host, or None when there is none to test with."""
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            try:
                sock.connect(('192.0.2.1', 9))  # UDP connect sends nothing; it only picks a route
            except OSError:
                return None
            address = sock.getsockname()[0]
        return None if address.startswith('127.') else address

    def serve_listening(self, *extra):
        """Starts `serve` with the given options and returns the port once it logs readiness."""
        data = self.root / 'data'
        if not data.exists():
            data.mkdir()
            init = subprocess.run([sys.executable, '-m', 'api', 'init', '--data', str(data)],
                                  cwd=self.repo, capture_output=True, text=True, timeout=60)
            self.assertEqual(init.returncode, 0, init.stderr)
        port = self.free_port()
        log = self.root / f'serve-{port}.log'
        sink = log.open('w')
        proc = subprocess.Popen([sys.executable, '-m', 'api', 'serve', '--data', str(data),
                                 '--assets', str(self.root / 'web'), '--port', str(port), *extra],
                                cwd=self.repo, stdout=sink, stderr=subprocess.STDOUT, text=True)

        def stop():
            if proc.poll() is None:
                proc.send_signal(signal.SIGTERM)
                proc.wait(timeout=30)
            sink.close()
        self.addCleanup(stop)
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline and 'listening on port' not in log.read_text():
            self.assertIsNone(proc.poll(), log.read_text())
            time.sleep(0.1)
        self.assertIn('listening on port', log.read_text())
        return port

    @staticmethod
    def reachable(address, port):
        try:
            with socket.create_connection((address, port), timeout=5):
                return True
        except OSError:
            return False

    def test_bare_serve_listens_on_loopback_only(self):
        port = self.serve_listening()
        self.assertTrue(self.reachable('127.0.0.1', port))
        address = self.private_address()
        if address is None:
            self.skipTest('no non-loopback address on this host to prove refusal against')
        self.assertFalse(self.reachable(address, port), f'bare serve accepted a connection on {address}')

    def test_explicit_host_listens_on_all_interfaces(self):
        port = self.serve_listening('--host', '0.0.0.0')
        self.assertTrue(self.reachable('127.0.0.1', port))
        address = self.private_address()
        if address is None:
            self.skipTest('no non-loopback address on this host to prove reachability against')
        self.assertTrue(self.reachable(address, port), f'--host 0.0.0.0 refused a connection on {address}')


if __name__ == '__main__':
    unittest.main()
