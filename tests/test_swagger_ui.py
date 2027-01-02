"""Swagger UI at /api/docs (LOC-76, slice 6B).

Checks what can be checked without a browser:
- the page is served at /api/docs with the relaxed header from api/swagger.py, and that header is the
  one recorded in docs/api/README.md;
- the header differs from the strict one only in img-src, and every other page keeps the
  strict header;
- the page and its configuration name no other origin, and Try it out is on for the four API methods
  (LOC-144), with Accept forced to application/json for /api requests;
- the files the page loads are served from /swagger-ui/, and the Dockerfile and swagger/build.sh bundle them.

A browser check (no request to another origin, every operation listed, no CSP violation) is the
Playwright test web/tests/api-docs.spec.ts, which runs in CI job web-and-browser.
"""
import io
import re
import tempfile
import unittest
from pathlib import Path

from api.app import CSP, App
from api.openapi import DOCS_PATH
from api.storage import Store
from api.swagger import DOCS_CSP, DOCS_PAGE

ROOT = Path(__file__).resolve().parent.parent
SWAGGER_DIR = ROOT / 'swagger'
INIT_JS = (SWAGGER_DIR / 'swagger-init.js').read_text()


def parse_csp(value):
    return {d.split()[0]: d.split()[1:] for d in value.split(';') if d.strip()}


class SwaggerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / 'data').mkdir()
        (self.root / 'web' / 'swagger-ui').mkdir(parents=True)
        (self.root / 'web/index.html').write_text('<main>PaperClip</main>')
        # Stand-ins for the files build.sh copies; the real files are checked by the image checks.
        (self.root / 'web/swagger-ui/swagger-init.js').write_text(INIT_JS)
        (self.root / 'web/swagger-ui/swagger-ui-bundle.js').write_text('/* stand-in */')
        (self.root / 'web/swagger-ui/swagger-ui.css').write_text('/* stand-in */')
        self.store = Store(self.root / 'data')
        self.store.initialize()
        self.store.start()
        self.app = App(self.store, self.root / 'web')
        self.app.probe_once()

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def get(self, path, accept='text/html'):
        env = {'PATH_INFO': path, 'QUERY_STRING': '', 'REQUEST_METHOD': 'GET', 'wsgi.input': io.BytesIO(b''),
               'CONTENT_LENGTH': '0', 'HTTP_ACCEPT': accept}
        captured = []
        body = b''.join(self.app(env, lambda status, h: captured.append(
            (int(status.split()[0]), {k.lower(): v for k, v in h}))))
        status, headers = captured[0]
        return status, headers, body

    def test_docs_page_is_served_with_the_relaxed_header_only(self):
        status, headers, body = self.get(DOCS_PATH)
        self.assertEqual(status, 200)
        self.assertEqual(headers['content-type'], 'text/html; charset=utf-8')
        self.assertEqual(headers['content-security-policy'], DOCS_CSP)
        self.assertEqual(body, DOCS_PAGE)

    def test_relaxed_header_differs_from_strict_header_only_in_style_and_image_sources(self):
        relaxed, strict = parse_csp(DOCS_CSP), parse_csp(CSP)
        self.assertEqual(set(relaxed), set(strict))
        changed = {d for d in strict if relaxed[d] != strict[d]}
        self.assertEqual(changed, {'img-src'})
        self.assertEqual(relaxed['style-src'], ["'self'"])
        self.assertEqual(relaxed['img-src'], ["'self'", 'data:'])
        self.assertNotIn("'unsafe-inline'", DOCS_CSP)
        self.assertNotIn("'unsafe-eval'", DOCS_CSP)
        self.assertEqual(relaxed['script-src'], ["'self'"])

    def test_header_is_recorded_verbatim_in_the_api_docs(self):
        readme = (ROOT / 'docs' / 'api' / 'README.md').read_text()
        self.assertIn(DOCS_CSP, readme, 'docs/api/README.md must record the exact header for /api/docs')

    def test_other_pages_keep_the_strict_header(self):
        for path in ('/', '/notes/n_abc', '/swagger-ui/swagger-init.js'):
            status, headers, _ = self.get(path, accept='*/*')
            self.assertEqual(status, 200, path)
            self.assertEqual(headers['content-security-policy'], CSP, path)

    def test_page_loads_only_same_origin_files_and_has_no_inline_script(self):
        page = DOCS_PAGE.decode()
        references = re.findall(r'\b(?:src|href)="([^"]*)"', page)
        self.assertTrue(references)
        for value in references:
            self.assertTrue(value.startswith('/') or value.startswith('data:'), value)
            self.assertFalse(value.startswith('//'), value)
        self.assertEqual(re.findall(r'<script(?![^>]*\ssrc=)[^>]*>', page), [], 'inline scripts are blocked by CSP')
        self.assertEqual(re.findall(r'\son[a-z]+=', page), [], 'inline event handlers are blocked by CSP')
        self.assertNotRegex(page, r'https?://|//[a-z]')
        self.assertIn('href="/api/openapi.json"', page)

    def test_configuration_reads_the_document_with_try_it_out_on_and_no_validator(self):
        self.assertIn("url: '/api/openapi.json'", INIT_JS)
        self.assertIn("supportedSubmitMethods: ['get', 'put', 'post', 'delete']", INIT_JS)
        self.assertIn("request.headers.Accept = 'application/json'", INIT_JS)
        self.assertIn('validatorUrl: null', INIT_JS)
        self.assertNotRegex(INIT_JS, r'https?://|//[a-z]', 'the configuration must not name another origin')

    def test_swagger_files_are_served_from_the_swagger_ui_path(self):
        status, headers, _ = self.get('/swagger-ui/swagger-init.js', accept='*/*')
        self.assertEqual(status, 200)
        # The MIME type for .js comes from the platform's mime table (text/javascript on some systems,
        # application/javascript on others, for example the python:3.11-slim image used in CI).
        self.assertIn(headers['content-type'].split(';')[0], ('text/javascript', 'application/javascript'))
        self.assertEqual(self.get('/swagger-ui/missing.js', accept='*/*')[0], 404)

    def test_image_bundles_the_files_the_page_loads(self):
        dockerfile = (ROOT / 'Dockerfile').read_text()
        self.assertIn('FROM ${NODE_IMAGE} AS swagger-build', dockerfile)
        self.assertIn('RUN bash /src/swagger/build.sh /out', dockerfile)
        self.assertIn('COPY --from=swagger-build /out ./web/dist/swagger-ui/', dockerfile)
        build = (SWAGGER_DIR / 'build.sh').read_text()
        self.assertIn('npm ci --ignore-scripts', build)
        for name in ('swagger-ui.css', 'swagger-ui-bundle.js', 'LICENSE'):
            self.assertIn(name, build)
        for name in ('swagger-ui-bundle.js', 'swagger-ui.css', 'swagger-init.js'):
            self.assertIn(f'/swagger-ui/{name}', DOCS_PAGE.decode())

    def test_swagger_dependency_is_pinned_to_the_locked_version(self):
        manifest = (SWAGGER_DIR / 'package.json').read_text()
        lock = (SWAGGER_DIR / 'package-lock.json').read_text()
        self.assertIn('"swagger-ui-dist": "5.36.0"', manifest)
        self.assertIn('"node_modules/swagger-ui-dist": {', lock)
        self.assertRegex(lock, r'"node_modules/swagger-ui-dist": \{\s+"version": "5\.36\.0"')


if __name__ == '__main__':
    unittest.main()
