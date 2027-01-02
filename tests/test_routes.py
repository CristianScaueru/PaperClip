"""Walks the API route table (api/app.py ROUTES) and checks each row against the dispatcher.

Collected by tests/run_api_suite.py like every other tests/test_*.py module, so CI's `api` job runs it.
"""
import io
import json
from pathlib import Path
import tempfile
import unittest
import uuid

from api.app import ROUTES, App, match_route
from api.storage import Store

ALL_METHODS = ('GET', 'HEAD', 'POST', 'PUT', 'DELETE', 'PATCH', 'OPTIONS')


class RouteTableTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / 'data').mkdir()
        (self.root / 'web').mkdir()
        (self.root / 'web/index.html').write_text('<main>PaperClip</main>')
        self.store = Store(self.root / 'data')
        self.store.initialize()
        self.store.start()
        self.app = App(self.store, self.root / 'web')
        self.seed()

    def seed(self):
        # Real ids so item and folder routes are exercised against existing rows.
        self.folder = self.json_of(self.request('/api/v1/folders', 'POST', {'name': 'Route folder ' + uuid.uuid4().hex},
                                                {'HTTP_IDEMPOTENCY_KEY': str(uuid.uuid4())}))['id']
        self.note = self.json_of(self.request('/api/v1/notes', 'POST', {'title': 'Route note', 'content': 'x', 'folderId': None},
                                              {'HTTP_IDEMPOTENCY_KEY': str(uuid.uuid4())}))['id']

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    @staticmethod
    def json_of(result):
        return json.loads(result[1]) if result[1] else None

    def request(self, path, method='GET', data=None, headers=None):
        path, _, query = path.partition('?')
        body = json.dumps(data).encode() if data is not None else b''
        env = {'PATH_INFO': path, 'QUERY_STRING': query, 'REQUEST_METHOD': method,
               'wsgi.input': io.BytesIO(body), 'CONTENT_LENGTH': str(len(body)),
               'CONTENT_TYPE': 'application/json', **(headers or {})}
        captured = []
        output = b''.join(self.app(env, lambda status, h: captured.append((int(status.split()[0]), dict(h)))))
        status, response_headers = captured[0]
        return status, output, response_headers, env

    def concrete(self, template):
        """Fill `{id}` with a real id of the right kind for this template."""
        if template.startswith('/api/v1/folders'):
            return template.replace('{id}', self.folder)
        return template.replace('{id}', self.note)

    def test_templates_are_unique_and_every_row_matches_itself(self):
        templates = [route.template for route in ROUTES]
        self.assertEqual(len(templates), len(set(templates)))
        for route in ROUTES:
            with self.subTest(template=route.template):
                matched, _ = match_route(self.concrete(route.template))
                self.assertIs(matched, route)

    def test_every_route_is_reachable_with_each_declared_method(self):
        for route in ROUTES:
            self.seed()  # earlier methods may delete the rows later routes need
            for method in route.methods:
                with self.subTest(template=route.template, method=method):
                    status, _, headers, _ = self.request(self.concrete(route.template), method)
                    self.assertNotEqual(status, 405)
                    self.assertNotEqual(status, 404)

    def test_undeclared_methods_answer_405_with_exact_allow_header(self):
        for route in ROUTES:
            allowed = ', '.join((*route.methods, 'OPTIONS'))
            for method in ALL_METHODS:
                if method in route.methods or method == 'OPTIONS':
                    continue
                with self.subTest(template=route.template, method=method):
                    status, body, headers, _ = self.request(self.concrete(route.template), method)
                    self.assertEqual(status, 405)
                    self.assertEqual(headers['Allow'], allowed)
                    if method != 'HEAD':  # HEAD responses carry no body by design
                        self.assertEqual(json.loads(body)['code'], 'method_not_allowed')

    def test_options_preflight_advertises_each_route_methods(self):
        for route in ROUTES:
            with self.subTest(template=route.template):
                status, _, headers, _ = self.request(self.concrete(route.template), 'OPTIONS')
                self.assertEqual(status, 204)
                self.assertEqual(headers['Allow'], ', '.join((*route.methods, 'OPTIONS')))

    def test_unknown_paths_and_invalid_sub_resources_are_404(self):
        for path in ['/api/v2/notes', '/api/v1', '/api/v1/search/', '/api/v1/notes/', '/api/x', '/apix',
                     f'/api/v1/notes/{self.note}/notes', f'/api/v1/folders/{self.folder}/folder',
                     f'/api/v1/folders/{self.folder}/notes/extra', f'/api/v1/notes/{self.note}/folder/extra',
                     '/api/v1/notes/a%20b', '/api/v1/notes//x']:
            with self.subTest(path=path):
                self.assertIsNone(match_route(path)[0])
                status, body, headers, _ = self.request(path, 'GET')
                self.assertEqual(status, 404)
                self.assertEqual(json.loads(body)['code'], 'not_found')
                self.assertNotIn('Allow', headers)

    def test_matched_request_exposes_its_route_template(self):
        cases = {
            '/api/': '/api/',
            '/api/v1/search': '/api/v1/search',
            '/api/v1/notes': '/api/v1/notes',
            f'/api/v1/notes/{self.note}': '/api/v1/notes/{id}',
            f'/api/v1/folders/{self.folder}/notes': '/api/v1/folders/{id}/notes',
        }
        for path, template in cases.items():
            with self.subTest(path=path):
                _, _, _, env = self.request(path, 'GET')
                self.assertEqual(env['paperclip.route'], template)

    def test_route_template_is_absent_for_non_api_and_health_paths(self):
        for path in ['/', '/health/live', '/api/v1/nope']:
            with self.subTest(path=path):
                _, _, _, env = self.request(path, 'GET')
                self.assertNotIn('paperclip.route', env)

    def test_folder_notes_listing_and_move_still_route_to_their_handlers(self):
        status, body, _, _ = self.request(f'/api/v1/folders/{self.folder}/notes', 'GET')
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)['items'], [])
        status, _, headers, _ = self.request(f'/api/v1/notes/{self.note}/folder', 'PUT', {'folderId': self.folder},
                                             {'HTTP_IF_MATCH': '*'})
        self.assertNotEqual(status, 405)
        self.assertNotEqual(status, 404)


if __name__ == '__main__':
    unittest.main()
