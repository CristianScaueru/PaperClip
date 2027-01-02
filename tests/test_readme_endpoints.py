"""README "Addresses" section matches the code (LOC-146).

- The method/path rows between the readme-endpoints markers in README.md must equal the routes the app
  serves: every api/app.py ROUTES row, every api/openapi.py OFF_TABLE_ROUTES entry, and the two web app
  pages the server answers with index.html. A route added without a README row fails, and so does a row
  whose route was removed.
- Every listed row is sent to a real App on a fresh store: GET rows must answer 200, write rows must not
  answer 404 or 405 (the route exists and accepts that method).
- The other addresses match their sources: the Grafana dashboard uids match the dashboard files, the
  published ports match compose.yaml, and the catalogue port matches web/package.json.
"""
import io
import json
import re
import tempfile
import unittest
from pathlib import Path

from api.app import App
from api.openapi import served_routes
from api.storage import Store

ROOT = Path(__file__).resolve().parent.parent
README = (ROOT / 'README.md').read_text(encoding='utf-8')
START, END = '<!-- readme-endpoints:start -->', '<!-- readme-endpoints:end -->'
ROW = re.compile(r'^\|\s*(GET|POST|PUT|PATCH|DELETE|HEAD)\s*\|\s*`([^`]+)`\s*\|', re.MULTILINE)

# Pages the server answers with the web app's index.html (api/app.py dispatch). They are not in the
# OpenAPI document because they are browser pages, not API operations.
WEB_APP_PAGES = {('/', 'GET'), ('/notes/{id}', 'GET')}


def listed_rows(text):
    """The (path, method) rows between the markers, or an AssertionError when the markers are missing."""
    if text.count(START) != 1 or text.count(END) != 1 or text.index(START) > text.index(END):
        raise AssertionError(f'README.md needs exactly one {START} ... {END} block')
    block = text[text.index(START):text.index(END)]
    return [(path, method) for method, path in ROW.findall(block)]


def served():
    _, table = served_routes()
    return {(path, method) for path, method, _ in table} | WEB_APP_PAGES


def differences(rows, expected):
    """Readable problems: duplicate rows, routes with no row, rows with no route."""
    problems = [f'listed twice: {m} {p}' for p, m in sorted(set(rows)) if rows.count((p, m)) > 1]
    problems += [f'served but not in README.md: {m} {p}' for p, m in sorted(expected - set(rows))]
    problems += [f'in README.md but not served: {m} {p}' for p, m in sorted(set(rows) - expected)]
    return problems


class ReadmeRouteListTests(unittest.TestCase):
    def test_readme_lists_exactly_the_served_routes(self):
        problems = differences(listed_rows(README), served())
        self.assertEqual(problems, [], 'Update the Addresses section of README.md:\n' + '\n'.join(problems))

    def test_check_detects_a_route_without_a_readme_row(self):
        # Negative control: a new route with no row, and a row for a removed route, are both reported.
        rows = listed_rows(README)
        self.assertIn('served but not in README.md: GET /api/v1/tags',
                      differences(rows, served() | {('/api/v1/tags', 'GET')}))
        self.assertIn('in README.md but not served: GET /api/',
                      differences(rows, served() - {('/api/', 'GET')}))
        self.assertIn('listed twice: GET /api/', differences(rows + [('/api/', 'GET')], served()))

    def test_missing_markers_fail(self):
        with self.assertRaises(AssertionError):
            listed_rows(README.replace(START, ''))


class ReadmeRoutesAnswerTests(unittest.TestCase):
    """Each listed row reaches a real route on an App with one note and one folder."""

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
        self.app.probe_once()

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def call(self, method, path, body=None, headers=()):
        data = json.dumps(body).encode() if body is not None else b''
        env = {'PATH_INFO': path, 'QUERY_STRING': '', 'REQUEST_METHOD': method, 'wsgi.input': io.BytesIO(data),
               'CONTENT_LENGTH': str(len(data)), 'CONTENT_TYPE': 'application/json', 'HTTP_ACCEPT': '*/*'}
        env.update(headers)
        captured = []
        out = b''.join(self.app(env, lambda status, h: captured.append(status)))
        return int(captured[0].split()[0]), out

    def create(self, path, body, key):
        status, out = self.call('POST', path, body, {'HTTP_IDEMPOTENCY_KEY': key})
        self.assertEqual(status, 201, out)
        return json.loads(out)['id']

    def test_every_listed_row_answers(self):
        folder = self.create('/api/v1/folders', {'name': 'Readme check'}, 'readme-folder-0001')
        note = self.create('/api/v1/notes', {'title': 'Readme check', 'content': 'x'}, 'readme-note-00001')
        rows = listed_rows(README)
        self.assertTrue(rows)
        for path, method in rows:
            concrete = path.replace('{id}', folder if path.startswith('/api/v1/folders/') else note)
            with self.subTest(method=method, path=path):
                status, out = self.call(method, concrete)
                if method == 'GET':
                    self.assertEqual(status, 200, out[:300])
                else:  # no body or preconditions sent: refused, but by the route, not as unknown
                    self.assertNotIn(status, (404, 405), out[:300])


class ReadmeOtherAddressesTests(unittest.TestCase):
    def test_dashboard_links_match_the_dashboard_files(self):
        files = ROOT / 'observability/grafana/dashboards'
        uids = {json.loads(p.read_text())['uid'] for p in files.glob('*.json')}
        listed = set(re.findall(r'http://127\.0\.0\.1:3000/d/([a-z0-9-]+)', README))
        self.assertEqual(listed, uids)

    def test_published_ports_match_compose(self):
        compose = (ROOT / 'compose.yaml').read_text()
        for published in ('127.0.0.1:8080:8080', '127.0.0.1:3000:3000', '127.0.0.1:4318:4318'):
            self.assertIn(f'"{published}"', compose)
        self.assertIn('http://otel-lgtm:4318', (ROOT / 'compose.observability.yaml').read_text())
        for address in ('http://localhost:8080', 'http://127.0.0.1:3000', 'http://127.0.0.1:4318'):
            self.assertIn(address, README)

    def test_catalogue_port_matches_the_catalogue_script(self):
        scripts = json.loads((ROOT / 'web/package.json').read_text())['scripts']
        self.assertRegex(scripts['catalogue'], r'-p 6006\b')
        self.assertIn('http://localhost:6006', README)

    def test_mcp_command_matches_the_setup_guide(self):
        guide = (ROOT / 'docs/mcp.md').read_text()
        command = 'PYTHONPATH="$PWD/mcp_server" python3 -m paperclip_mcp --api-url http://127.0.0.1:8080/api/ --read-only'
        self.assertIn(command, guide)
        self.assertIn(command, README)


if __name__ == '__main__':
    unittest.main()
