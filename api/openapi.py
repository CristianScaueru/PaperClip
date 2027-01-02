"""Paths of the served API description, and the routes that sit outside the API route table.

The document itself is `api/openapi.json`, hand-written and checked by `tests/test_openapi.py`.
"""

DOCUMENT_PATH = '/api/openapi.json'
DOCS_PATH = '/api/docs'  # Swagger UI page, served from api/swagger.py.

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
