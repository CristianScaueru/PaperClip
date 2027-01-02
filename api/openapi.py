"""Paths of the served API description, and the routes that sit outside the API route table.

The document itself is `api/openapi.json`, hand-written and checked by `tests/test_openapi.py`.
"""

DOCUMENT_PATH = '/api/openapi.json'
# A static page that links to DOCUMENT_PATH. Slice 6B replaces it with the Swagger UI page.
DOCS_PATH = '/api/docs'
DOCS_PAGE = (b'<!doctype html>\n<html lang="en">\n<meta charset="utf-8">\n'
             b'<title>PaperClip API documentation</title>\n'
             b'<h1>PaperClip API documentation</h1>\n'
             b'<p>The OpenAPI 3.1 description of version 1 of the API: '
             b'<a href="/api/openapi.json">/api/openapi.json</a>.</p>\n'
             b'<p>Clients start at <a href="/api/">/api/</a> and follow the links in each response.</p>\n')

# Every served operation that is not a row of api/app.py ROUTES. The document must describe each one,
# and tests/test_openapi.py checks that each one is actually served.
OFF_TABLE_ROUTES = (
    ('/api/openapi.json', ('GET',)),
    ('/api/docs', ('GET',)),
    ('/health/live', ('GET',)),
    ('/health/ready', ('GET',)),
    ('/notes/{id}/view', ('GET',)),
    ('/notes/{id}/view/plain', ('GET',)),
)
