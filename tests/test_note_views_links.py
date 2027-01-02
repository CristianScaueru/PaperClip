"""LOC-91 (8C): the create and edit responses carry the two view links.

Acceptance criterion 7 of feature 8 (docs/writing-notes.md, LOC-55). tests/test_note_views.py already covers the
single note, the full note in the collection, the list item and the search item. This module covers the create
(POST) and edit (PUT) responses, which the plan names explicitly. Collected by tests/run_api_suite.py.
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


class NoteViewLinksOnWrites(unittest.TestCase):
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
        body = json.dumps(data).encode() if data is not None else b''
        env = {'PATH_INFO': path, 'QUERY_STRING': '', 'REQUEST_METHOD': method,
               'wsgi.input': io.BytesIO(body), 'CONTENT_LENGTH': str(len(body)),
               'CONTENT_TYPE': 'application/json', **(headers or {})}
        captured = []
        output = b''.join(self.app(env, lambda status, h: captured.append((int(status.split()[0]), dict(h)))))
        status, response_headers = captured[0]
        return status, output, response_headers

    def assert_view_links(self, representation):
        links = {link['rel']: link for link in representation['links']}
        note_id = representation['id']
        self.assertEqual(links['view'], {'rel': 'view', 'href': f'/notes/{note_id}/view', 'method': 'GET'})
        self.assertEqual(links['view-plain'],
                         {'rel': 'view-plain', 'href': f'/notes/{note_id}/view/plain', 'method': 'GET'})
        self.assertTrue({'self', 'collection', 'edit', 'delete', 'move'} <= links.keys())

    def test_create_response_carries_the_view_links(self):
        status, body, _ = self.request('/api/v1/notes', 'POST', {'title': 'Created', 'content': 'body', 'folderId': None},
                                       {'HTTP_IDEMPOTENCY_KEY': str(uuid.uuid4())})
        self.assertEqual(status, 201)
        self.assert_view_links(json.loads(body))

    def test_edit_response_carries_the_view_links(self):
        status, body, _ = self.request('/api/v1/notes', 'POST', {'title': 'Edited', 'content': 'before', 'folderId': None},
                                       {'HTTP_IDEMPOTENCY_KEY': str(uuid.uuid4())})
        created = json.loads(body)
        etag = self.request(created['links'][0]['href'])[2]['ETag']
        status, body, _ = self.request(created['links'][0]['href'], 'PUT',
                                       {'title': 'Edited again', 'content': 'after'}, {'HTTP_IF_MATCH': etag})
        self.assertEqual(status, 200)
        self.assert_view_links(json.loads(body))


if __name__ == '__main__':
    unittest.main()
