"""Independent-client tests: the example client talks to the real App, with injected faults."""
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit
from wsgiref.simple_server import WSGIRequestHandler, make_server

from api.app import App
from api.storage import Store

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                'examples', 'python_client'))
import paperclip_client as pc  # noqa: E402
import smoke  # noqa: E402

ENTRY = 'http://paperclip.test/api/'
HEADER_NAMES = {'Idempotency-Key': 'HTTP_IDEMPOTENCY_KEY', 'If-Match': 'HTTP_IF_MATCH',
                'Accept': 'HTTP_ACCEPT'}


class LocalTransport:
    """Calls the App in-process. Faults simulate a proxy 50x or a response lost after commit."""

    def __init__(self, app):
        self.app = app
        self.plan = []  # (method, action); '*' matches any method; consumed in order
        self.calls = []

    def fail_next(self, method, action):
        self.plan.append((method, action))

    def _take(self, method):
        for index, (planned, action) in enumerate(self.plan):
            if planned in (method, '*'):
                del self.plan[index]
                return action
        return None

    def __call__(self, method, url, headers, body):
        self.calls.append(method)
        action = self._take(method)
        if action in ('502', '503', '504'):  # the proxy answered; the app never saw the request
            return int(action), {'Content-Type': 'text/html'}, b'<html>gateway</html>'
        if action == '503-retry-after-7':
            return 503, {'Content-Type': 'text/html', 'Retry-After': '7'}, b'<html>busy</html>'
        parts = urlsplit(url)
        environ = {'PATH_INFO': parts.path, 'QUERY_STRING': parts.query, 'REQUEST_METHOD': method,
                   'wsgi.input': io.BytesIO(body or b''), 'CONTENT_LENGTH': str(len(body or b'')),
                   'CONTENT_TYPE': headers.get('Content-Type', '')}
        for name, value in headers.items():
            if name in HEADER_NAMES:
                environ[HEADER_NAMES[name]] = value
        captured = []
        payload = b''.join(self.app(environ, lambda status, h: captured.append((int(status.split()[0]), dict(h)))))
        status, response_headers = captured[0]
        if action == 'drop-after-commit':  # the change is saved but the client never sees the reply
            raise pc.TransportError('connection reset after commit')
        return status, response_headers, payload


class ClientTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        (root / 'data').mkdir()
        (root / 'web').mkdir()
        (root / 'web/index.html').write_text('<main>PaperClip</main>')
        self.store = Store(root / 'data')
        self.store.initialize()
        self.store.start()
        self.app = App(self.store, root / 'web')
        self.transport = LocalTransport(self.app)
        self.sleeps = []
        self.client = pc.PaperClip(ENTRY, transport=self.transport, sleep=self.sleeps.append,
                                   jitter=lambda: 0.0)

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def stored_notes(self):
        return self.store.read(lambda c: c.execute('SELECT COUNT(*) FROM notes').fetchone()[0])

    def test_entry_discovery_and_full_cycle_uses_only_returned_links(self):
        rels = {link['rel'] for link in self.client.entry['links']}
        self.assertTrue({'notes', 'create-note', 'folders', 'create-folder', 'search'} <= rels)
        folder = self.client.create_folder('Inbox')
        note = self.client.create_note('Straße', 'body with ß', folder_id=folder.id)
        self.assertEqual(note.doc['folderId'], folder.id)
        edited = self.client.update_note(note, 'Plan', 'Straße edited')
        self.assertNotEqual(edited.etag, note.etag)
        self.assertEqual(self.client.get(edited).doc['title'], 'Plan')
        found = [item['id'] for item in self.client.iter_items(self.client.search('STRASSE'))]
        self.assertEqual(found, [note.id])
        loose = self.client.create_note('Loose', 'x')
        moved = self.client.move_note(loose, folder.id)
        self.assertEqual(moved.doc['folderId'], folder.id)
        self.assertEqual({item['id'] for item in self.client.iter_items(self.client.notes_in_folder(folder))},
                         {note.id, loose.id})
        self.client.delete(moved)
        self.client.delete(edited)
        self.assertTrue(self.client.deleted(moved))
        self.client.delete(self.client.get(folder))
        self.assertEqual(self.stored_notes(), 0)

    def test_dropped_keyed_post_is_retried_with_same_key_and_creates_one_note(self):
        self.transport.fail_next('POST', 'drop-after-commit')
        note = self.client.create_note('Once', 'only once')
        self.assertEqual(self.transport.calls.count('POST'), 2)
        self.assertEqual(self.sleeps, [1.0])
        self.assertEqual(self.stored_notes(), 1)
        self.assertEqual(self.client.get(note).doc['title'], 'Once')

    def test_gateway_503_on_get_is_retried_with_doubling_backoff(self):
        folder = self.client.create_folder('Retry')
        for _ in range(2):
            self.transport.fail_next('GET', '503')
        self.assertEqual(self.client.get(folder).doc['name'], 'Retry')
        self.assertEqual(self.sleeps, [1.0, 2.0])

    def test_retry_after_header_overrides_backoff(self):
        folder = self.client.create_folder('Busy')
        self.transport.fail_next('GET', '503-retry-after-7')
        self.client.get(folder)
        self.assertEqual(self.sleeps, [7.0])

    def test_retries_are_bounded_to_three_and_then_report_uncertainty(self):
        for _ in range(4):
            self.transport.fail_next('POST', '502')
        with self.assertRaises(pc.UncertainOutcome):
            self.client.create_note('Never', 'sent')
        self.assertEqual(self.transport.calls.count('POST'), 4)  # one attempt plus three retries
        self.assertEqual(self.sleeps, [1.0, 2.0, 4.0])
        self.assertEqual(self.stored_notes(), 0)

    def test_put_is_never_resent_automatically_and_reconciliation_detects_saved_write(self):
        note = self.client.create_note('Before', 'old body')
        self.transport.fail_next('PUT', 'drop-after-commit')
        with self.assertRaises(pc.UncertainOutcome):
            self.client.update_note(note, 'After', 'new body')
        self.assertEqual(self.transport.calls.count('PUT'), 1)
        saved, current = self.client.reconcile_update(note, 'After', 'new body')
        self.assertTrue(saved)
        self.assertNotEqual(current.etag, note.etag)

    def test_reconciliation_reports_unsaved_write_so_caller_may_resend(self):
        note = self.client.create_note('Before', 'old body')
        self.transport.fail_next('PUT', '504')
        with self.assertRaises(pc.UncertainOutcome):
            self.client.update_note(note, 'After', 'new body')
        saved, current = self.client.reconcile_update(note, 'After', 'new body')
        self.assertFalse(saved)
        self.assertEqual(current.etag, note.etag)
        self.assertEqual(self.client.update_note(current, 'After', 'new body').doc['title'], 'After')

    def test_stale_if_match_is_raised_once_and_never_overwrites(self):
        note = self.client.create_note('Original', 'body')
        self.client.update_note(note, 'Newer', 'body')
        puts_before = self.transport.calls.count('PUT')
        with self.assertRaises(pc.ApiError) as raised:
            self.client.update_note(note, 'Stale', 'overwrite')
        self.assertEqual(raised.exception.status, 412)
        self.assertEqual(raised.exception.code, 'revision_conflict')
        self.assertEqual(self.transport.calls.count('PUT') - puts_before, 1)  # no automatic resend
        self.assertEqual(self.client.get(note).doc['title'], 'Newer')

    def test_problem_document_fields_are_exposed(self):
        with self.assertRaises(pc.ApiError) as raised:
            self.client.create_note('x' * 201, 'body')
        self.assertEqual(raised.exception.status, 422)
        self.assertEqual(raised.exception.code, 'validation_failed')
        self.assertEqual(raised.exception.problem['errors'][0]['pointer'], '/title')

    def test_non_json_proxy_error_is_reported_without_echoing_body(self):
        for _ in range(4):
            self.transport.fail_next('GET', '502')
        with self.assertRaises(pc.UncertainOutcome) as raised:
            self.client.list_notes()
        self.assertNotIn('gateway', str(raised.exception))

    def test_missing_required_link_fails_clearly(self):
        with self.assertRaises(pc.MissingLink) as raised:
            self.client._rel({'links': []}, 'edit', 'PUT')
        self.assertIn("'edit'", str(raised.exception))

    def test_pagination_follows_next_links_to_the_end(self):
        for index in range(3):
            self.client.create_note(f'Page {index}', 'x')
        pages = self.client.list_notes(limit=1)
        titles = [item['title'] for item in self.client.iter_items(pages)]
        self.assertEqual(sorted(titles), ['Page 0', 'Page 1', 'Page 2'])

    def test_smoke_script_cleans_up_only_its_own_data(self):
        self.client.create_note('Existing user note', 'keep me')
        logs = []
        with patch.object(smoke, 'PaperClip', lambda url: self.client):
            smoke.run(ENTRY, log=logs.append)
        self.assertIn('smoke test passed', logs)
        self.assertEqual(self.stored_notes(), 1)
        self.assertFalse(any('Straße' in line for line in logs))


class RealHttpTests(unittest.TestCase):
    """Exercise the default urllib transport against a real socket server."""

    def test_default_transport_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'data').mkdir()
            (root / 'web').mkdir()
            (root / 'web/index.html').write_text('<main>PaperClip</main>')
            store = Store(root / 'data')
            store.initialize()
            store.start()
            try:
                app = App(store, root / 'web')

                class Quiet(WSGIRequestHandler):
                    def log_message(self, *args):
                        pass

                server = make_server('127.0.0.1', 0, app, handler_class=Quiet)
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    base = f'http://127.0.0.1:{server.server_port}/api/'
                    client = pc.PaperClip(base)
                    note = client.create_note('Over HTTP', 'socket body')
                    self.assertEqual(client.get(note).doc['title'], 'Over HTTP')
                    client.delete(client.get(note))
                finally:
                    server.shutdown()
                    server.server_close()
            finally:
                store.close()


if __name__ == '__main__':
    unittest.main()
