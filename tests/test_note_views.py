"""Read-only note addresses: /notes/{id}/view (app shell) and /notes/{id}/view/plain (saved Markdown).

Collected by tests/run_api_suite.py like every other tests/test_*.py module. Runs without containers.
"""
import io
import json
from pathlib import Path
import tempfile
import unittest
import uuid

from api.app import App
from api.storage import Store

SHELL = b'<main>PaperClip</main>'


class NoteViewTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / 'data').mkdir()
        (self.root / 'web').mkdir()
        (self.root / 'web/index.html').write_bytes(SHELL)
        self.store = Store(self.root / 'data')
        self.store.initialize()
        self.store.start()
        self.app = App(self.store, self.root / 'web')

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def request(self, path, method='GET', data=None, headers=None):
        path, _, query = path.partition('?')
        body = json.dumps(data).encode() if data is not None else b''
        env = {'PATH_INFO': path, 'QUERY_STRING': query, 'REQUEST_METHOD': method,
               'wsgi.input': io.BytesIO(body), 'CONTENT_LENGTH': str(len(body)),
               'CONTENT_TYPE': 'application/json', **(headers or {})}
        captured = []
        output = b''.join(self.app(env, lambda status, h: captured.append((int(status.split()[0]), dict(h)))))
        status, response_headers = captured[0]
        return status, output, response_headers

    def create(self, title, content):
        status, body, _ = self.request('/api/v1/notes', 'POST', {'title': title, 'content': content, 'folderId': None},
                                       {'HTTP_IDEMPOTENCY_KEY': str(uuid.uuid4())})
        self.assertEqual(status, 201)
        return json.loads(body)

    def delete(self, note):
        status, _, _ = self.request(note['links'][0]['href'], 'DELETE', headers={'HTTP_IF_MATCH': self.etag(note)})
        self.assertEqual(status, 204)

    def etag(self, note):
        return self.request(note['links'][0]['href'])[2]['ETag']

    # --- plain ---------------------------------------------------------------------------------

    def test_plain_returns_the_saved_source_byte_for_byte(self):
        content = '# Title\n\nCafé ☕ and <script>alert(1)</script>\n\n- item\n'
        note = self.create('Plain', content)
        status, body, headers = self.request(f'/notes/{note["id"]}/view/plain')
        api_content = json.loads(self.request(note['links'][0]['href'])[1])['content']
        self.assertEqual(status, 200)
        self.assertEqual(headers['Content-Type'], 'text/plain; charset=utf-8')
        self.assertEqual(headers['X-Content-Type-Options'], 'nosniff')
        self.assertEqual(body, api_content.encode('utf-8'))
        self.assertEqual(body, content.encode('utf-8'))

    def test_plain_of_an_empty_note_is_an_empty_body(self):
        note = self.create('Empty', '')
        status, body, headers = self.request(f'/notes/{note["id"]}/view/plain')
        self.assertEqual((status, body), (200, b''))
        self.assertEqual(headers['Content-Type'], 'text/plain; charset=utf-8')

    def test_plain_unknown_and_deleted_notes_return_404(self):
        note = self.create('Gone', 'text')
        self.delete(note)
        for note_id in (note['id'], 'n_does_not_exist'):
            with self.subTest(note_id=note_id):
                status, body, headers = self.request(f'/notes/{note_id}/view/plain')
                self.assertEqual(status, 404)
                self.assertEqual(json.loads(body)['code'], 'not_found')
                self.assertEqual(headers['Content-Type'], 'application/problem+json')

    # --- view ----------------------------------------------------------------------------------

    def test_view_serves_the_app_shell_for_an_existing_note(self):
        note = self.create('Shell', 'body')
        status, body, headers = self.request(f'/notes/{note["id"]}/view')
        self.assertEqual((status, body), (200, SHELL))
        self.assertEqual(headers['Content-Type'], 'text/html; charset=utf-8')

    def test_view_unknown_and_deleted_notes_return_404_with_the_shell(self):
        note = self.create('Gone', 'text')
        self.delete(note)
        for note_id in (note['id'], 'n_does_not_exist'):
            with self.subTest(note_id=note_id):
                status, body, headers = self.request(f'/notes/{note_id}/view')
                self.assertEqual((status, body), (404, SHELL))
                self.assertEqual(headers['Content-Type'], 'text/html; charset=utf-8')

    def test_view_and_plain_carry_the_strict_content_security_policy(self):
        note = self.create('Policy', 'text')
        for path in (f'/notes/{note["id"]}/view', f'/notes/{note["id"]}/view/plain'):
            with self.subTest(path=path):
                headers = self.request(path)[2]
                self.assertIn("script-src 'self'", headers['Content-Security-Policy'])
                self.assertIn("img-src 'none'", headers['Content-Security-Policy'])

    def test_only_get_and_head_are_served(self):
        note = self.create('Methods', 'text')
        for path in (f'/notes/{note["id"]}/view', f'/notes/{note["id"]}/view/plain'):
            for method in ('POST', 'PUT', 'DELETE', 'PATCH'):
                with self.subTest(path=path, method=method):
                    status, _, headers = self.request(path, method)
                    self.assertEqual(status, 405)
                    self.assertEqual(headers['Allow'], 'GET, HEAD')

    def test_head_has_headers_and_no_body(self):
        note = self.create('Head', 'text')
        status, body, headers = self.request(f'/notes/{note["id"]}/view/plain', 'HEAD')
        self.assertEqual((status, body), (200, b''))
        self.assertEqual(headers['Content-Length'], str(len(b'text')))

    def test_unrelated_paths_under_a_note_stay_404(self):
        note = self.create('Paths', 'text')
        for path in (f'/notes/{note["id"]}/view/', f'/notes/{note["id"]}/views', f'/notes/{note["id"]}/view/plain/x',
                     f'/notes/{note["id"]}/edit'):
            with self.subTest(path=path):
                self.assertEqual(self.request(path)[0], 404)

    # --- links ---------------------------------------------------------------------------------

    def test_every_note_representation_carries_the_two_view_links(self):
        note = self.create('Links', 'text')
        self.assertIn('view', {link['rel'] for link in note['links']})
        status, body, _ = self.request(note['links'][0]['href'])
        full = json.loads(body)
        listing = json.loads(self.request('/api/v1/notes?limit=100')[1])
        search = json.loads(self.request('/api/v1/search?q=Links')[1])
        found = [item for item in listing['items'] if item['id'] == note['id']]
        hit = [item for item in search['items'] if item['id'] == note['id']]
        self.assertTrue(found and hit)
        for representation in (note, full, found[0], hit[0]):
            with self.subTest(id=representation['id']):
                links = {link['rel']: link for link in representation['links']}
                self.assertEqual(links['view'], {'rel': 'view', 'href': f'/notes/{note["id"]}/view', 'method': 'GET'})
                self.assertEqual(links['view-plain'],
                                 {'rel': 'view-plain', 'href': f'/notes/{note["id"]}/view/plain', 'method': 'GET'})
                # Existing relations are unchanged.
                self.assertTrue({'self', 'collection', 'edit', 'delete', 'move'} <= links.keys())

    def test_view_links_point_at_routes_that_serve_the_note(self):
        note = self.create('Resolves', 'Markdown')
        links = {link['rel']: link['href'] for link in note['links']}
        self.assertEqual(self.request(links['view-plain'])[1], b'Markdown')
        self.assertEqual(self.request(links['view'])[1], SHELL)

    def test_folders_do_not_get_note_view_links(self):
        folder = json.loads(self.request('/api/v1/folders', 'POST', {'name': 'Views ' + uuid.uuid4().hex},
                                         {'HTTP_IDEMPOTENCY_KEY': str(uuid.uuid4())})[1])
        self.assertNotIn('view', {link['rel'] for link in folder['links']})


if __name__ == '__main__':
    unittest.main()
