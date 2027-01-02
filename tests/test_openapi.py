"""OpenAPI document checks (LOC-73, slice 6A).

- Document: valid OpenAPI 3.1 (openapi-spec-validator), served byte for byte at GET /api/openapi.json,
  entry links service-desc and service-doc, and the description tells clients to start at /api/.
- Route table: the document lists exactly the routes the app serves (api/app.py ROUTES plus
  api/openapi.py OFF_TABLE_ROUTES), and every listed route answers.
- Contract: a valid request to each operation returns a status, headers and body that the document
  describes, and so do the 400, 403, 404, 405, 406, 412, 422 and 428 cases.
- Examples: every operation has a request in examples/http with a matching `# Operation:` id.

openapi-spec-validator and jsonschema are test-only packages (requirements-test.txt). On a machine
without them the validator and contract tests skip. With PAPERCLIP_REQUIRE_OPENAPI_TOOLS=1 (set by CI)
they fail instead, so they cannot drop out silently.
"""
import io
import json
import os
import re
import tempfile
import unittest
import uuid
from pathlib import Path

from api.app import ROUTES, App
from api.openapi import DOCS_PATH, DOCUMENT_PATH, OFF_TABLE_ROUTES
from api.storage import Store

ROOT = Path(__file__).resolve().parent.parent
DOCUMENT_BYTES = (ROOT / 'api' / 'openapi.json').read_bytes()
DOC = json.loads(DOCUMENT_BYTES)
HTTP_METHODS = ('get', 'put', 'post', 'delete')
REQUIRE_TOOLS = os.environ.get('PAPERCLIP_REQUIRE_OPENAPI_TOOLS') == '1'
try:
    import jsonschema
    from openapi_spec_validator import validate as validate_document
    TOOLS_MISSING = None
except ImportError as missing:  # test-only packages, see requirements-test.txt
    TOOLS_MISSING = str(missing)


def documented_operations():
    for path, item in DOC['paths'].items():
        for method in HTTP_METHODS:
            if method in item:
                yield item[method]['operationId'], method.upper(), path, item[method]


OPERATIONS = {op_id: (method, path, op) for op_id, method, path, op in documented_operations()}


def resolve(node):
    """Follow local $ref pointers inside the document."""
    while isinstance(node, dict) and '$ref' in node:
        target = DOC
        for part in node['$ref'][2:].split('/'):
            target = target[part]
        node = target
    return node


def matches_documented(method, href):
    """True when an href from a link is one of the documented paths for this method (query ignored)."""
    href = href.split('?', 1)[0]
    for _, doc_method, path, _ in documented_operations():
        if doc_method != method:
            continue
        pattern = '^' + re.sub(r'\\\{id\\\}', '[^/]+', re.escape(path)) + '$'
        if re.match(pattern, href):
            return True
    return False


class ApiCase(unittest.TestCase):
    """Runs the real WSGI app in-process against a temporary store, as tests/test_routes.py does."""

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
        self.app.probe_once()

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def call(self, method, path, body=None, headers=None):
        path, _, query = path.partition('?')
        raw = json.dumps(body).encode() if body is not None else b''
        env = {'PATH_INFO': path, 'QUERY_STRING': query, 'REQUEST_METHOD': method,
               'wsgi.input': io.BytesIO(raw), 'CONTENT_LENGTH': str(len(raw)),
               'CONTENT_TYPE': 'application/json', 'HTTP_ACCEPT': 'application/json'}
        for name, value in (headers or {}).items():
            env['HTTP_' + name.upper().replace('-', '_')] = value
        captured = []
        out = b''.join(self.app(env, lambda status, h: captured.append(
            (int(status.split()[0]), {k.lower(): v for k, v in h}))))
        status, response_headers = captured[0]
        return status, response_headers, out

    def create_note(self, title='Contract note', content='Body', folder_id=None):
        status, headers, raw = self.call('POST', '/api/v1/notes',
                                         {'title': title, 'content': content, 'folderId': folder_id},
                                         {'Idempotency-Key': str(uuid.uuid4())})
        self.assertEqual(status, 201, raw)
        return json.loads(raw)

    def create_folder(self, name=None):
        status, headers, raw = self.call('POST', '/api/v1/folders',
                                         {'name': name or 'Contract ' + uuid.uuid4().hex},
                                         {'Idempotency-Key': str(uuid.uuid4())})
        self.assertEqual(status, 201, raw)
        return json.loads(raw)

    @staticmethod
    def link(resource, rel, method=None):
        for link in resource['links']:
            if link['rel'] == rel and (method is None or link['method'] == method):
                return link['href']
        raise AssertionError(f'no {rel} link in {resource["id"]}')

    def assert_matches(self, op_id, status, headers, raw):
        """Check one real response against the documented operation. Returns the documented response."""
        require_tools(self)
        method, path, op = OPERATIONS[op_id]
        key = str(status)
        self.assertIn(key, op['responses'], f'{op_id} answered {status}, which the document does not list')
        response = resolve(op['responses'][key])
        for name, header in response.get('headers', {}).items():
            if resolve(header).get('required'):
                self.assertIn(name.lower(), headers, f'{op_id} {status} lacks required header {name}')
        content = response.get('content', {})
        if not content:
            self.assertEqual(raw, b'', f'{op_id} {status} must have no body')
            return response
        ctype = headers.get('content-type', '').split(';')[0].strip()
        self.assertIn(ctype, content, f'{op_id} {status} Content-Type {ctype!r} is not documented')
        schema = content[ctype].get('schema')
        if ctype in ('application/json', 'application/problem+json') and schema is not None:
            instance = json.loads(raw)
            root = {**schema, 'components': DOC['components']}
            errors = list(jsonschema.Draft202012Validator(root).iter_errors(instance))
            self.assertEqual(errors, [], f'{op_id} {status} body does not match the document: {errors[:1]}')
            if ctype == 'application/problem+json':
                self.assertEqual(instance['status'], status)
                self.assertEqual(instance['requestId'], headers['x-request-id'])
        return response


def require_tools(test):
    if TOOLS_MISSING is None:
        return
    message = f'openapi-spec-validator and jsonschema are not installed ({TOOLS_MISSING}); pip install -r requirements-test.txt'
    if REQUIRE_TOOLS:
        test.fail(message)
    test.skipTest(message)


class DocumentTests(ApiCase):
    def test_document_is_valid_openapi_3_1(self):
        require_tools(self)
        try:
            validate_document(DOC)
        except Exception as error:  # the validator raises on the first problem it finds
            self.fail(f'OpenAPI 3.1 validation failed: {error}')
        self.assertEqual(DOC['openapi'], '3.1.0')

    def test_document_is_served_unchanged(self):
        status, headers, raw = self.call('GET', DOCUMENT_PATH)
        self.assertEqual(status, 200)
        self.assertEqual(headers['content-type'], 'application/json')
        self.assertEqual(raw, DOCUMENT_BYTES)

    def test_description_tells_clients_to_start_at_api_and_follow_links(self):
        description = DOC['info']['description']
        self.assertIn('`GET /api/`', description)
        self.assertIn('`links`', description)
        self.assertIn('not a promise', description)

    def test_entry_document_links_to_description_and_docs_page(self):
        status, _, raw = self.call('GET', '/api/')
        self.assertEqual(status, 200)
        links = {link['rel']: link for link in json.loads(raw)['links']}
        self.assertEqual(links['service-desc'], {'rel': 'service-desc', 'href': DOCUMENT_PATH, 'method': 'GET'})
        self.assertEqual(links['service-doc'], {'rel': 'service-doc', 'href': DOCS_PATH, 'method': 'GET'})

    def test_every_entry_link_is_a_documented_operation_and_answers(self):
        status, _, raw = self.call('GET', '/api/')
        for link in json.loads(raw)['links']:
            with self.subTest(rel=link['rel']):
                self.assertTrue(matches_documented(link['method'], link['href']), link)
                answer, _, _ = self.call(link['method'], link['href'])
                self.assertNotIn(answer, (404, 405))


class RouteTableTests(ApiCase):
    def test_document_lists_exactly_the_served_routes(self):
        served = {(route.template, method) for route in ROUTES for method in route.methods}
        served |= {(path, method.upper()) for path, methods in OFF_TABLE_ROUTES for method in methods}
        documented = {(path, method) for _, method, path, _ in documented_operations()}
        self.assertEqual(documented - served, set(), 'documented but not served')
        self.assertEqual(served - documented, set(), 'served but not documented')

    def test_path_items_hold_only_known_keys(self):
        for path, item in DOC['paths'].items():
            with self.subTest(path=path):
                self.assertEqual(set(item) - {'parameters', *HTTP_METHODS}, set())

    def test_every_documented_route_answers_with_its_declared_method(self):
        for _, method, path, _ in documented_operations():
            with self.subTest(method=method, path=path):
                ids = self.seed()  # earlier methods may delete the rows later ones need
                concrete = path.replace('{id}', ids['folder'] if path.startswith('/api/v1/folders') else ids['note'])
                status, _, _ = self.call(method, concrete)
                self.assertNotIn(status, (404, 405))

    def seed(self):
        # The subtests together run longer than the 10 s readiness window (api/app.py ready()),
        # and no probe loop runs in tests, so refresh the probe before each one (LOC-90).
        self.app.probe_once()
        folder = self.create_folder()
        note = self.create_note()
        return {'folder': folder['id'], 'note': note['id']}


class ContractTests(ApiCase):
    """Valid requests to every operation, then the error cases the task names."""

    def test_valid_requests_match_the_document(self):
        cases = {
            'getEntry': lambda: self.call('GET', '/api/'),
            'searchNotes': lambda: self.call('GET', '/api/v1/search?q=Contract&limit=5'),
            'listNotes': lambda: self.call('GET', '/api/v1/notes?limit=5'),
            'listFolders': lambda: self.call('GET', '/api/v1/folders?limit=5'),
            'createNote': lambda: self.call('POST', '/api/v1/notes', {'title': 'N', 'content': 'C', 'folderId': None},
                                            {'Idempotency-Key': str(uuid.uuid4())}),
            'createFolder': lambda: self.call('POST', '/api/v1/folders', {'name': 'F ' + uuid.uuid4().hex},
                                              {'Idempotency-Key': str(uuid.uuid4())}),
            'getOpenApiDocument': lambda: self.call('GET', DOCUMENT_PATH),
            'getApiDocs': lambda: self.call('GET', DOCS_PATH, headers={'Accept': 'text/html'}),
            'getHealthLive': lambda: self.call('GET', '/health/live'),
            'getHealthReady': lambda: self.call('GET', '/health/ready'),
        }
        for op_id, run in cases.items():
            with self.subTest(operation=op_id):
                status, headers, raw = run()
                self.assert_matches(op_id, status, headers, raw)

    def test_operations_on_existing_resources_match_the_document(self):
        note = self.create_note(content='Saved body')
        folder = self.create_folder()

        status, headers, raw = self.call('GET', self.link(note, 'self'))
        self.assert_matches('getNote', status, headers, raw)

        status, headers, raw = self.call('PUT', self.link(note, 'edit', 'PUT'),
                                         {'title': 'Edited', 'content': 'New body'},
                                         {'If-Match': headers['etag']})
        self.assertEqual(status, 200, raw)
        self.assert_matches('updateNote', status, headers, raw)
        note_tag = headers['etag']

        status, headers, raw = self.call('GET', self.link(folder, 'self'))
        self.assert_matches('getFolder', status, headers, raw)

        status, headers, raw = self.call('PUT', self.link(folder, 'edit', 'PUT'),
                                         {'name': 'Renamed ' + uuid.uuid4().hex},
                                         {'If-Match': headers['etag']})
        self.assertEqual(status, 200, raw)
        self.assert_matches('renameFolder', status, headers, raw)

        status, headers, raw = self.call('PUT', self.link(note, 'move', 'PUT'),
                                         {'folderId': folder['id']}, {'If-Match': note_tag})
        self.assertEqual(status, 200, raw)
        self.assert_matches('moveNote', status, headers, raw)

        status, headers, raw = self.call('GET', self.link(folder, 'notes'))
        self.assert_matches('listFolderNotes', status, headers, raw)

        doomed = self.create_note()
        status, headers, raw = self.call('GET', self.link(doomed, 'self'))
        status, headers, raw = self.call('DELETE', self.link(doomed, 'delete', 'DELETE'),
                                         headers={'If-Match': headers['etag']})
        self.assertEqual(status, 204, raw)
        self.assert_matches('deleteNote', status, headers, raw)

        empty = self.create_folder()
        status, headers, raw = self.call('GET', self.link(empty, 'self'))
        status, headers, raw = self.call('DELETE', self.link(empty, 'delete', 'DELETE'),
                                         headers={'If-Match': headers['etag']})
        self.assertEqual(status, 204, raw)
        self.assert_matches('deleteFolder', status, headers, raw)

    def test_created_note_and_folder_headers_match_the_document(self):
        status, headers, raw = self.call('POST', '/api/v1/notes', {'title': 'H', 'content': 'x', 'folderId': None},
                                         {'Idempotency-Key': str(uuid.uuid4())})
        self.assert_matches('createNote', status, headers, raw)
        self.assertTrue(headers['location'].startswith('/api/v1/notes/'))
        self.assertTrue(headers['etag'].startswith('"n_'))

    def test_views_match_the_document(self):
        note = self.create_note(content='Plain *body*')
        status, headers, raw = self.call('GET', self.link(note, 'view'), headers={'Accept': 'text/html'})
        self.assertEqual(status, 200)
        self.assert_matches('viewNote', status, headers, raw)
        status, headers, raw = self.call('GET', self.link(note, 'view-plain'), headers={'Accept': 'text/plain'})
        self.assertEqual(status, 200)
        self.assert_matches('viewNotePlain', status, headers, raw)
        self.assertEqual(raw.decode('utf-8'), 'Plain *body*')

    def test_400_invalid_limit(self):
        status, headers, raw = self.call('GET', '/api/v1/notes?limit=0')
        self.assertEqual(status, 400)
        self.assertEqual(json.loads(raw)['code'], 'invalid_request')
        self.assert_matches('listNotes', status, headers, raw)

    def test_403_origin_not_allowed(self):
        status, headers, raw = self.call('GET', '/api/', headers={'Origin': 'http://evil.example'})
        self.assertEqual(status, 403)
        self.assertEqual(json.loads(raw)['code'], 'origin_not_allowed')
        self.assert_matches('getEntry', status, headers, raw)

    def test_404_missing_note(self):
        status, headers, raw = self.call('GET', '/api/v1/notes/n_' + uuid.uuid4().hex)
        self.assertEqual(status, 404)
        self.assertEqual(json.loads(raw)['code'], 'not_found')
        self.assert_matches('getNote', status, headers, raw)

    def test_405_lists_allowed_methods(self):
        status, headers, raw = self.call('DELETE', '/api/v1/notes')
        self.assertEqual(status, 405)
        self.assertIn('allow', headers)
        self.assert_matches('listNotes', status, headers, raw)

    def test_406_requires_json_accept(self):
        status, headers, raw = self.call('GET', '/api/', headers={'Accept': 'text/html'})
        self.assertEqual(status, 406)
        self.assert_matches('getEntry', status, headers, raw)

    def test_412_stale_if_match(self):
        note = self.create_note()
        status, headers, raw = self.call('PUT', self.link(note, 'edit', 'PUT'), {'title': 'T', 'content': 'C'},
                                         {'If-Match': '"n_' + 'a' * 32 + '-r0"'})
        self.assertEqual(status, 412)
        self.assertEqual(json.loads(raw)['code'], 'revision_conflict')
        self.assert_matches('updateNote', status, headers, raw)

    def test_422_field_rules(self):
        status, headers, raw = self.call('POST', '/api/v1/notes', {'title': 5, 'content': 'C', 'folderId': None},
                                         {'Idempotency-Key': str(uuid.uuid4())})
        self.assertEqual(status, 422)
        body = json.loads(raw)
        self.assertEqual(body['code'], 'validation_failed')
        self.assertEqual(body['errors'][0]['pointer'], '/title')
        self.assert_matches('createNote', status, headers, raw)

    def test_428_missing_if_match(self):
        note = self.create_note()
        status, headers, raw = self.call('PUT', self.link(note, 'edit', 'PUT'), {'title': 'T', 'content': 'C'})
        self.assertEqual(status, 428)
        self.assertEqual(json.loads(raw)['code'], 'precondition_required')
        self.assert_matches('updateNote', status, headers, raw)


class ExampleTests(unittest.TestCase):
    """Every operation has an example request, matched by operation id."""

    BLOCK = re.compile(r'^###', re.MULTILINE)

    @classmethod
    def example_blocks(cls):
        for path in sorted((ROOT / 'examples' / 'http').glob('*.http')):
            for block in cls.BLOCK.split(path.read_text(encoding='utf-8'))[1:]:
                lines = block.splitlines()
                operation = next((re.match(r'^# Operation: (\S+)$', l).group(1)
                                  for l in lines if re.match(r'^# Operation: (\S+)$', l)), None)
                request = next((l.split(' ', 1)[0] for l in lines
                                if re.match(r'^(GET|POST|PUT|DELETE|PATCH|HEAD) ', l)), None)
                expect = next((int(re.match(r'^# Expect: (\d{3})', l).group(1))
                               for l in lines if re.match(r'^# Expect: (\d{3})', l)), None)
                yield path.name, operation, request, expect

    def test_every_request_block_names_an_operation(self):
        missing = [name for name, op, _, _ in self.example_blocks() if op is None]
        self.assertEqual(missing, [], 'request blocks without a `# Operation:` line')

    def test_every_operation_has_a_matching_example(self):
        annotated = {op for _, op, _, _ in self.example_blocks() if op}
        self.assertEqual(set(OPERATIONS) - annotated, set(), 'documented operations with no example')

    def test_examples_name_documented_operations_with_the_right_method(self):
        for name, operation, request, expect in self.example_blocks():
            with self.subTest(file=name, operation=operation):
                if operation == 'none':
                    # Requests outside the document: only probes that must fail with 404 or 405.
                    self.assertIn(expect, (404, 405))
                    continue
                self.assertIn(operation, OPERATIONS)
                self.assertEqual(request, OPERATIONS[operation][0])


if __name__ == '__main__':
    unittest.main()
