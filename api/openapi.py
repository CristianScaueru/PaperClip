"""Generates the OpenAPI 3.1 description of the API from the code (LOC-144).

The app serves `document_bytes()` at /api/openapi.json. There is no hand-written copy. The generator reads:

- the route table `api.app.ROUTES`: paths, methods, path parameters, the query parameters each route
  accepts (`query_names`) and the request body each write validates (`body_kind`);
- the limits in `api/contract.py`: title and folder-name length, Markdown size, request size, id, ETag
  and Idempotency-Key patterns, page size and cursor length;
- `OPERATIONS` below: the operation id, tag and the words people read. This is the only hand-kept part.

Every served (path, method) needs exactly one `OPERATIONS` entry, and every entry needs a served route.
Otherwise `build_document` raises `UndocumentedRoute`, so a route cannot ship without documentation.
CI runs `python -m api.openapi --check` (see .github/workflows/ci.yml), and tests/test_openapi.py checks
real responses against the generated document. `python -m api.openapi` prints the document.

OPTIONS (CORS preflight) and HEAD on the web pages are served but not listed, as before.
"""
import json
import sys

# api/telemetry.py imports the two paths below, and api/storage.py imports telemetry, so this module
# imports api.contract and api.app only inside the functions that need them (no import cycle).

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


class UndocumentedRoute(Exception):
    """A served route has no OPERATIONS entry, or an OPERATIONS entry names no served route."""


def op(operation_id, tag, summary, description=None, responses=None):
    entry = {'operationId': operation_id, 'tags': [tag], 'summary': summary}
    if description:
        entry['description'] = description
    return {'entry': entry, 'responses': responses}


# The words for each operation, keyed by (path template, method). Structure (parameters, bodies,
# responses, limits) is derived from the code; off-table operations also name their responses here.
OPERATIONS = {
    ('/api/', 'GET'): op(
        'getEntry', 'Discovery', 'Entry document',
        'Returns the links to every other operation. It contains no data and is safe to poll.'),
    ('/api/v1/search', 'GET'): op(
        'searchNotes', 'Search', 'Search notes',
        'Literal, case-folded substring match on title and content. Use the `search` link from the entry '
        'document. Results are ordered by `updatedAt` descending. Search items carry an `excerpt` when the '
        "content matched, and an `open` link to the note's view page."),
    ('/api/v1/notes', 'GET'): op(
        'listNotes', 'Notes', 'List notes',
        'Notes, oldest first by `createdAt`. Items are summaries without `content`. Follow the `next` link for more.'),
    ('/api/v1/notes', 'POST'): op(
        'createNote', 'Notes', 'Create a note',
        'Use the `create-note` link from the entry document. A blank title is stored as `{blank}`. Send the '
        'same `Idempotency-Key` and payload to retry safely: a replay returns the original note and creates '
        'nothing new.'),
    ('/api/v1/folders', 'GET'): op(
        'listFolders', 'Folders', 'List folders',
        'Folders, ordered by folded name. Follow the `next` link for more.'),
    ('/api/v1/folders', 'POST'): op(
        'createFolder', 'Folders', 'Create a folder',
        'Use the `create-folder` link from the entry document. Folder names are unique case-insensitively. '
        '{reserved} are reserved.'),
    ('/api/v1/notes/{id}', 'GET'): op(
        'getNote', 'Notes', 'Read a note',
        'Returns the note with `content`. Its `ETag` is the `If-Match` value for the next write.'),
    ('/api/v1/notes/{id}', 'PUT'): op(
        'updateNote', 'Notes', 'Edit a note',
        'Replaces the title and content. Requires `If-Match` with the ETag from the last read or write. A '
        'stale ETag returns `412`: read the saved note and review it before writing again.'),
    ('/api/v1/notes/{id}', 'DELETE'): op(
        'deleteNote', 'Notes', 'Delete a note', 'Permanent. There is no undo. Requires `If-Match`.'),
    ('/api/v1/folders/{id}', 'GET'): op('getFolder', 'Folders', 'Read a folder'),
    ('/api/v1/folders/{id}', 'PUT'): op(
        'renameFolder', 'Folders', 'Rename a folder', 'Requires `If-Match`. Uses the same name rules as create.'),
    ('/api/v1/folders/{id}', 'DELETE'): op(
        'deleteFolder', 'Folders', 'Delete an empty folder',
        'Returns `409 folder_not_empty` while the folder still contains notes. Move those notes first. '
        'Requires `If-Match`.'),
    ('/api/v1/notes/{id}/folder', 'PUT'): op(
        'moveNote', 'Notes', 'Move a note to a folder',
        'Use the `move` link from the note. `folderId` may be `null` to unfile the note. Requires `If-Match`.'),
    ('/api/v1/folders/{id}/notes', 'GET'): op(
        'listFolderNotes', 'Folders', "List a folder's notes",
        'Notes in this folder, ordered by `updatedAt` descending. Items are summaries.'),
    ('/api/openapi.json', 'GET'): op(
        'getOpenApiDocument', 'Documentation', 'This document',
        'The `service-desc` link from the entry document. Returns this OpenAPI 3.1 document as JSON. It is '
        'generated from the API code when the service starts.',
        {'200': 'OpenApiDocumentOk', '403': 'Forbidden', '405': 'MethodNotAllowed', '406': 'NotAcceptable'}),
    ('/api/docs', 'GET'): op(
        'getApiDocs', 'Documentation', 'Documentation page',
        'The `service-doc` link from the entry document. A Swagger UI page that renders `/api/openapi.json`. '
        '"Try it out" sends real requests to this instance and changes real notes. It is the only response '
        'with a relaxed Content-Security-Policy; see docs/api/README.md.',
        {'200': 'DocsPageOk', '403': 'Forbidden', '405': 'MethodNotAllowed'}),
    ('/health/live', 'GET'): op(
        'getHealthLive', 'Health', 'Liveness',
        'Returns `200` while the process is running. It does not check storage.',
        {'200': 'HealthOk', '405': 'MethodNotAllowed'}),
    ('/health/ready', 'GET'): op(
        'getHealthReady', 'Health', 'Readiness',
        'Returns `200` when the service accepts writes. Returns `503` with the reason in `status` otherwise.',
        {'200': 'HealthOk', '405': 'MethodNotAllowed', '503': 'HealthUnavailable'}),
    ('/notes/{id}/view', 'GET'): op(
        'viewNote', 'Note views', 'Open a note in the browser',
        'The `view` link from a note. Serves the web app, which shows only the rendered note and uses its '
        'title as the tab title. An unknown or deleted note shows the app\'s own "Note not found" message '
        'with status 404.',
        {'200': 'ViewHtmlOk', '404': 'ViewHtmlNotFound', '405': 'MethodNotAllowed'}),
    ('/notes/{id}/view/plain', 'GET'): op(
        'viewNotePlain', 'Note views', 'Saved Markdown as plain text',
        "The `view-plain` link from a note. The body is the saved Markdown exactly as stored: byte for byte "
        "equal to the note's `content`. It is not rendered.",
        {'200': 'ViewPlainOk', '404': 'NotFound', '405': 'MethodNotAllowed'}),
}

TAGS = (
    ('Discovery', 'The entry document and this description.'),
    ('Notes', 'Notes: list, create, read, edit, move and delete.'),
    ('Folders', 'Folders: list, create, read, rename and delete, and the notes in a folder.'),
    ('Search', 'Literal, case-folded search across notes.'),
    ('Documentation', 'This document and its human-facing page.'),
    ('Health', 'Liveness and readiness probes. Outside /api; not JSON:API resources.'),
    ('Note views', 'Pages for people opening a note in a browser. Not integration contracts.'),
)

# 409 codes and what each means. Which ones an operation can return is derived from the route below.
CONFLICTS = {
    'idempotency_conflict': 'the key was used for different values',
    'folder_name_conflict': 'a folder with this name already exists (case-insensitive)',
    'folder_not_empty': 'move the notes out first',
}


def ref(kind, name):
    return {'$ref': f'#/components/{kind}/{name}'}


def regex(pattern):
    return '^' + pattern + '$'


def reserved_names():
    from . import contract
    return ' and '.join('`' + name[:1].upper() + name[1:] + '`' for name in contract.RESERVED_FOLDER_NAMES)


def body_schema(kind, method):
    """The components schema a POST or PUT body is validated against (api/contract.py validate)."""
    if kind == 'move':
        return 'NoteMove'
    if kind == 'notes':
        return 'NoteCreate' if method == 'POST' else 'NoteUpdate'
    return 'FolderInput'


def route_operation(route, method, body_kind, query_names):
    """Parameters, body and responses of one route-table operation, derived from how app.py dispatches it."""
    kind, handler = route.kind, route.handler
    if handler not in KNOWN_HANDLERS or kind not in (None, 'notes', 'folders'):
        raise UndocumentedRoute(f'api/openapi.py cannot describe route {route.template} (handler {handler!r}, '
                                f'kind {kind!r}). Teach route_operation about it.')
    parameters = [ref('parameters', {'limit': 'Limit', 'cursor': 'Cursor', 'q': 'SearchQuery', 'scope': 'Scope'}[n])
                  for n in ('q', 'scope', 'limit', 'cursor') if n in query_names(route, method)]
    if method == 'POST':
        parameters.append(ref('parameters', 'IdempotencyKey'))
    elif method in ('PUT', 'DELETE'):
        parameters.append(ref('parameters', 'IfMatch'))
    result = {}
    if parameters:
        result['parameters'] = parameters
    schema = None
    if method in ('POST', 'PUT'):
        schema = body_schema(body_kind(route), method)
        result['requestBody'] = {'required': True,
                                 'content': {'application/json': {'schema': ref('schemas', schema)}}}

    if handler == 'entry':
        success = ('200', 'EntryOk')
    elif handler in ('search', 'folder_notes') or (handler == 'collection' and method == 'GET'):
        success = ('200', 'NoteCollectionOk' if kind != 'folders' or handler == 'folder_notes' else 'FolderCollectionOk')
    elif method == 'POST':
        success = ('201', 'NoteCreated' if kind == 'notes' else 'FolderCreated')
    elif method == 'DELETE':
        success = ('204', 'NoContent')
    else:
        success = ('200', 'FolderOk' if kind == 'folders' and route.sub is None else 'NoteOk')

    # Any /api route answers 400 for an unsupported query parameter, 403 for a foreign Origin, 405 for
    # another method and 406 without a JSON Accept (api/app.py _handle and dispatch).
    responses = {success[0]: success[1], '400': 'BadRequest', '403': 'Forbidden',
                 '405': 'MethodNotAllowed', '406': 'NotAcceptable', '500': 'InternalError'}
    if '{id}' in route.template or schema in SCHEMAS_WITH_FOLDER_ID:
        responses['404'] = 'NotFound'
    if handler != 'entry':
        responses['503'] = 'ServiceUnavailable'  # storage reads and writes can be busy or unavailable
    if method != 'GET':
        responses['507'] = 'InsufficientStorage'
    if method in ('POST', 'PUT'):
        responses.update({'413': 'PayloadTooLarge', '415': 'UnsupportedMediaType', '422': 'ValidationFailed'})
    if method in ('PUT', 'DELETE'):
        responses.update({'412': 'RevisionConflict', '428': 'PreconditionRequired'})
    conflicts = []
    if method == 'POST':
        conflicts.append('idempotency_conflict')
    if kind == 'folders' and route.sub is None and method in ('POST', 'PUT'):
        conflicts.append('folder_name_conflict')
    if kind == 'folders' and route.sub is None and method == 'DELETE':
        conflicts.append('folder_not_empty')
    return result, responses, conflicts


SCHEMAS_WITH_FOLDER_ID = ('NoteCreate', 'NoteMove')  # a folderId that names no folder returns 404
KNOWN_HANDLERS = ('entry', 'search', 'collection', 'item', 'move', 'folder_notes')  # api/app.py Route.handler


def problem_response(description, extra_headers=None):
    headers = dict(extra_headers or {})
    headers['X-Request-Id'] = ref('headers', 'RequestId')
    return {'description': description, 'headers': headers,
            'content': {'application/problem+json': {'schema': ref('schemas', 'Problem')}}}


def ok_response(description, schema=None, headers=(), media='application/json'):
    result = {'description': description,
              'headers': {**{name: ref('headers', component) for name, component in headers},
                          'X-Request-Id': ref('headers', 'RequestId')}}
    if schema is not None:
        result['content'] = {media: {'schema': schema}}
    return result


def timestamps():
    return {'createdAt': {'type': 'string', 'format': 'date-time'},
            'updatedAt': {'type': 'string', 'format': 'date-time'}}


def links():
    return {'type': 'array', 'items': ref('schemas', 'Link')}


def obj(required, properties, description=None, additional=False):
    schema = {'type': 'object'}
    if description:
        schema['description'] = description
    schema.update({'required': list(required), 'properties': properties, 'additionalProperties': additional})
    return schema


def components(id_pattern):
    from . import contract as c
    label = {'type': 'string', 'maxLength': c.LABEL_MAX}
    folder_ref = {'type': ['string', 'null'], 'pattern': regex(c.FOLDER_ID_PATTERN)}
    title_rule = (f'Title: one line, 1 to {c.LABEL_MAX} code points after trimming; a blank title is stored as '
                  f'`{c.BLANK_TITLE}`. Content: at most {c.CONTENT_MAX_BYTES:,} UTF-8 bytes.')
    note_props = {'id': {'type': 'string', 'pattern': '^n_[0-9a-f]{32}$'}, **timestamps(),
                  'title': {'type': 'string'}, 'folderId': {'type': ['string', 'null']}}
    parameters = {
        'NoteId': {'name': 'id', 'in': 'path', 'required': True,
                   'description': "Note id, taken from a `links` entry or a note's `id` field.",
                   'schema': {'type': 'string', 'pattern': regex(id_pattern)}},
        'FolderId': {'name': 'id', 'in': 'path', 'required': True,
                     'description': "Folder id, taken from a `links` entry or a folder's `id` field.",
                     'schema': {'type': 'string', 'pattern': regex(id_pattern)}},
        'Limit': {'name': 'limit', 'in': 'query', 'required': False,
                  'description': f'Page size, {c.PAGE_MIN} to {c.PAGE_MAX}. Anything else returns 400.',
                  'schema': {'type': 'integer', 'minimum': c.PAGE_MIN, 'maximum': c.PAGE_MAX,
                             'default': c.PAGE_DEFAULT}},
        'Cursor': {'name': 'cursor', 'in': 'query', 'required': False,
                   'description': 'Opaque cursor bound to the exact path and query it came from. Follow the '
                                  '`next` link rather than building one.',
                   'schema': {'type': 'string', 'maxLength': c.CURSOR_MAX}},
        'SearchQuery': {'name': 'q', 'in': 'query', 'required': False,
                        'description': 'Literal, case-folded substring. Regular expressions and wildcards are '
                                       'not supported. An empty value lists everything.',
                        'schema': {'type': 'string'}},
        'Scope': {'name': 'scope', 'in': 'query', 'required': False,
                  'description': '`unfiled` limits results to notes without a folder.',
                  'schema': {'type': 'string', 'enum': list(c.SEARCH_SCOPES), 'default': c.SEARCH_SCOPES[0]}},
        'IfMatch': {'name': 'If-Match', 'in': 'header', 'required': True,
                    'description': 'Exactly one strong ETag, copied from the `ETag` response header of the last '
                                   'read or write of this resource, quotes included. Missing returns 428; a '
                                   'stale value returns 412.',
                    'schema': {'type': 'string', 'pattern': regex(c.ETAG_PATTERN)}},
        'IdempotencyKey': {'name': 'Idempotency-Key', 'in': 'header', 'required': True,
                           'description': '16 to 128 characters from A-Z, a-z, 0-9, _ and -. Use a new key for '
                                          'each new resource. Reusing a key with the same payload returns the '
                                          'original result; with a different payload it returns 409 '
                                          'idempotency_conflict.',
                           'schema': {'type': 'string', 'pattern': regex(c.IDEMPOTENCY_KEY_PATTERN)}},
    }
    headers = {
        'ETag': {'description': 'Revision tag for this resource. Send it back in If-Match.', 'required': True,
                 'schema': {'type': 'string', 'pattern': regex(c.ETAG_PATTERN)}},
        'Location': {'description': 'Path of the created resource.', 'required': True, 'schema': {'type': 'string'}},
        'RetryAfter': {'description': 'Seconds to wait before retrying. Present on busy-storage responses.',
                       'required': False, 'schema': {'type': 'integer', 'minimum': 0}},
        'RequestId': {'description': 'Quote this value to an operator when reporting a problem. The same value '
                                     "is in the problem document's requestId.",
                      'required': True, 'schema': {'type': 'string'}},
        'ContentSecurityPolicy': {'description': 'Strict policy for web pages, unchanged for note views.',
                                  'required': True, 'schema': {'type': 'string'}},
        'Allow': {'description': 'Methods this path accepts.', 'required': True, 'schema': {'type': 'string'}},
    }
    schemas = {
        'Problem': obj(('type', 'title', 'status', 'code', 'detail', 'requestId', 'retryable'), {
            'type': {'type': 'string', 'const': 'about:blank'}, 'title': {'type': 'string'},
            'status': {'type': 'integer'}, 'code': {'type': 'string'}, 'detail': {'type': 'string'},
            'requestId': {'type': 'string'}, 'retryable': {'type': 'boolean'},
            'errors': {'type': 'array', 'items': ref('schemas', 'ProblemError')}, 'links': links()},
            'RFC 9457 problem document. `code` is stable and machine-readable; `detail` is for people.',
            additional=True),
        'ProblemError': obj(('pointer', 'code', 'message'), {
            'pointer': {'type': 'string', 'description': 'JSON Pointer to the field, for example /title.'},
            'code': {'type': 'string'}, 'message': {'type': 'string'}}),
        'Link': obj(('rel', 'href', 'method'), {
            'rel': {'type': 'string'}, 'href': {'type': 'string'},
            'method': {'type': 'string', 'enum': ['GET', 'POST', 'PUT', 'DELETE']}},
            'A link to follow. Clients select by rel and method.'),
        'Entry': obj(('apiVersion', 'links'), {'apiVersion': {'type': 'string', 'const': '1'}, 'links': links()}),
        'Health': obj(('status',), {'status': {
            'type': 'string', 'description': '`ok` when ready. Otherwise the reason, for example storage_unavailable.'}}),
        'Note': obj(('id', 'createdAt', 'updatedAt', 'title', 'folderId', 'content', 'links'), {
            **note_props, 'content': {'type': 'string', 'description': 'The saved Markdown, exactly as stored.'},
            'links': links()}),
        'NoteSummary': obj(('id', 'createdAt', 'updatedAt', 'title', 'folderId', 'links'), {
            **note_props, 'excerpt': {'type': 'string', 'description': 'Up to about 200 characters around the '
                                      'first content match. Present only for content matches.'},
            'links': links()}, 'A note without `content`. Search items also carry `excerpt`.'),
        'Folder': obj(('id', 'createdAt', 'updatedAt', 'name', 'links'), {
            'id': {'type': 'string', 'pattern': '^f_[0-9a-f]{32}$'}, **timestamps(), 'name': {'type': 'string'},
            'links': links()}),
        'NoteCollection': obj(('items', 'links'), {
            'items': {'type': 'array', 'items': ref('schemas', 'NoteSummary')}, 'links': links()}),
        'FolderCollection': obj(('items', 'links'), {
            'items': {'type': 'array', 'items': ref('schemas', 'Folder')}, 'links': links()}),
        'NoteCreate': obj(('title', 'content'), {
            'title': label, 'content': {'type': 'string'}, 'folderId': folder_ref},
            'Title and content are required. folderId defaults to null. ' + title_rule),
        'NoteUpdate': obj(('title', 'content'), {'title': label, 'content': {'type': 'string'}},
                          'Replaces title and content. The same rules as NoteCreate apply. Folder is changed '
                          'with the move operation.'),
        'NoteMove': obj(('folderId',), {'folderId': folder_ref}),
        'FolderInput': obj(('name',), {'name': label},
                           f'Folder name: one line, 1 to {c.LABEL_MAX} code points after trimming. '
                           f'{reserved_names()} are reserved.'),
    }
    text = {'type': 'string'}
    csp = (('Content-Security-Policy', 'ContentSecurityPolicy'),)
    responses = {
        'EntryOk': ok_response('The entry document.', ref('schemas', 'Entry')),
        'NoteOk': ok_response('The note. Its ETag is the If-Match value for the next write.', ref('schemas', 'Note'),
                              (('ETag', 'ETag'),)),
        'NoteCreated': ok_response('The note was created. Location is its path.', ref('schemas', 'Note'),
                                   (('ETag', 'ETag'), ('Location', 'Location'))),
        'NoteCollectionOk': ok_response('A page of notes. Follow `next` for the following page.',
                                        ref('schemas', 'NoteCollection')),
        'FolderOk': ok_response('The folder. Its ETag is the If-Match value for the next write.',
                                ref('schemas', 'Folder'), (('ETag', 'ETag'),)),
        'FolderCreated': ok_response('The folder was created. Location is its path.', ref('schemas', 'Folder'),
                                     (('ETag', 'ETag'), ('Location', 'Location'))),
        'FolderCollectionOk': ok_response('A page of folders.', ref('schemas', 'FolderCollection')),
        'NoContent': ok_response('Deleted. No body.'),
        'OpenApiDocumentOk': ok_response('This OpenAPI document.', {'type': 'object'}),
        'HealthOk': ok_response('Ready or alive.', ref('schemas', 'Health')),
        'HealthUnavailable': ok_response('Not ready. The reason is in `status`.', ref('schemas', 'Health')),
        'DocsPageOk': ok_response('The Swagger UI page for this document.', text, csp, 'text/html'),
        'ViewHtmlOk': ok_response('The web app page for the note.', text, csp, 'text/html'),
        'ViewHtmlNotFound': ok_response('The web app page, which shows its own "Note not found" message.',
                                        text, csp, 'text/html'),
        'ViewPlainOk': ok_response('The saved Markdown, exactly as stored. Not rendered.', text, csp, 'text/plain'),
        'BadRequest': problem_response('`invalid_request`: malformed JSON, duplicate keys, bad query, header or '
                                       'Idempotency-Key.'),
        'Forbidden': problem_response('`origin_not_allowed`: a browser Origin that is not on the configured list.'),
        'NotFound': problem_response('`not_found`: no such note or folder, or it was deleted. Folder-scoped errors '
                                     'include a `collection` link.'),
        'MethodNotAllowed': problem_response('`method_not_allowed`: see the Allow header.',
                                             {'Allow': ref('headers', 'Allow')}),
        'NotAcceptable': problem_response('`not_acceptable`: the request does not accept application/json. Not '
                                          'applied to the note views or the documentation page.'),
        'RevisionConflict': problem_response('`revision_conflict`: If-Match is stale. Someone else changed the '
                                             'resource. Read and review the saved version before writing again.'),
        'PreconditionRequired': problem_response('`precondition_required`: the If-Match header is missing.'),
        'PayloadTooLarge': problem_response(f'`body_too_large`: the request body is over {c.BODY_LIMIT:,} bytes '
                                            f'({c.BODY_LIMIT // 1_048_576} MiB).'),
        'UnsupportedMediaType': problem_response('`unsupported_media_type`: Content-Type is not application/json.'),
        'ValidationFailed': problem_response('`validation_failed`: field rules failed. See errors[] for each pointer.'),
        'InternalError': problem_response('`internal_error`: unexpected failure. Reconcile any uncertain write '
                                          'before sending it again.'),
        'ServiceUnavailable': problem_response('`database_busy` (Retry-After is set) or `storage_unavailable` or '
                                               '`temporarily_unavailable`. Retryable.',
                                               {'Retry-After': ref('headers', 'RetryAfter')}),
        'InsufficientStorage': problem_response('`storage_full`: the write was not acknowledged. Retry after space '
                                                'is freed.'),
    }
    return {'parameters': parameters, 'headers': headers, 'schemas': schemas, 'responses': responses}


def info():
    from . import contract as c
    return {
        'title': 'PaperClip API', 'version': '1',
        'summary': 'Personal notes and folders over HTTP, version 1.',
        'description': (
            "Start at `GET /api/` and follow the `links` in each response. Choose the next request by the link's "
            '`rel` and `method`. Do not build note or folder paths by hand.\n\n'
            'The paths in this document describe version 1 of the API. They are listed so that people and tools '
            'can see what exists. They are not a promise that a client may construct URLs from them. The only '
            'exception is the two note view pages, `/notes/{id}/view` and `/notes/{id}/view/plain`: these are '
            'pages for people opening a note in a browser, and the `view` and `view-plain` links in each note '
            'point to them.\n\n'
            'All API responses are JSON, except the health and view operations. Errors use '
            '`application/problem+json`. The API has no authentication: restrict network access at the network '
            'or reverse-proxy layer. Writes need `If-Match` (PUT and DELETE) or `Idempotency-Key` (POST), as '
            'described on each operation.\n\n'
            f'Limits: a note title or folder name is 1 to {c.LABEL_MAX} Unicode code points on one line; note '
            f'Markdown is at most {c.CONTENT_MAX_BYTES:,} UTF-8 bytes; a request body is at most '
            f'{c.BODY_LIMIT:,} bytes; a page holds {c.PAGE_MIN} to {c.PAGE_MAX} items (default {c.PAGE_DEFAULT}).'
            '\n\nThis document is generated from the API code (`api/openapi.py`). The `/api/docs` page is a '
            'human-facing entry to it, where "Try it out" sends real requests to this instance. Clients should '
            'read `/api/openapi.json`, which is the `service-desc` link from the entry document.'),
    }


def served_routes():
    from . import app  # imported here: api.app imports this module
    table = [(route.template, method, route) for route in app.ROUTES for method in route.methods]
    table += [(path, method, None) for path, methods in OFF_TABLE_ROUTES for method in methods]
    return app, table


def build_document():
    """The OpenAPI document as a dict. Raises UndocumentedRoute when code and OPERATIONS disagree."""
    from . import contract
    app, table = served_routes()
    served = {(path, method) for path, method, _ in table}
    missing = sorted(served - OPERATIONS.keys())
    stale = sorted(OPERATIONS.keys() - served)
    if missing or stale:
        raise UndocumentedRoute(
            'api/openapi.py OPERATIONS and the served routes disagree. '
            + (f'Served but not documented: {missing}. ' if missing else '')
            + (f'Documented but not served: {stale}. ' if stale else '')
            + 'Add or remove the OPERATIONS entry.')
    paths = {}
    for path, method, route in table:
        spec = OPERATIONS[(path, method)]
        entry = dict(spec['entry'])
        if 'description' in entry:
            entry['description'] = entry['description'].format(blank=contract.BLANK_TITLE, reserved=reserved_names())
        item = paths.setdefault(path, {})
        if '{id}' in path and 'parameters' not in item:
            item['parameters'] = [ref('parameters', 'FolderId' if path.startswith('/api/v1/folders') else 'NoteId')]
        if route is None:
            responses, conflicts = spec['responses'], []
        else:
            extra, responses, conflicts = route_operation(route, method, app.body_kind, app.query_names)
            entry.update(extra)
        entry['responses'] = {code: ref('responses', name) for code, name in sorted(responses.items())}
        if conflicts:
            entry['responses']['409'] = problem_response(
                ' '.join(f'`{code}`: {CONFLICTS[code]}.' for code in conflicts))
            entry['responses'] = dict(sorted(entry['responses'].items()))
        item[method.lower()] = entry
    return {
        'openapi': '3.1.0',
        'jsonSchemaDialect': 'https://json-schema.org/draft/2020-12/schema',
        'info': info(),
        'servers': [{'url': '/', 'description': 'The PaperClip instance that serves this document.'}],
        'tags': [{'name': name, 'description': description} for name, description in TAGS],
        'paths': paths,
        'components': components(app.ID_PATTERN),
    }


def document_bytes():
    """The bytes served at /api/openapi.json."""
    return (json.dumps(build_document(), indent=2, ensure_ascii=False) + '\n').encode('utf-8')


def check():
    """CI drift check: generation succeeds (every route documented, no stale entry) and the result is valid
    OpenAPI 3.1. Returns a process exit code."""
    try:
        document = json.loads(document_bytes())
    except UndocumentedRoute as error:
        print(f'OpenAPI drift: {error}', file=sys.stderr)
        return 1
    try:
        from openapi_spec_validator import validate
    except ImportError:
        print('openapi-spec-validator is not installed: pip install -r requirements-test.txt', file=sys.stderr)
        return 2
    validate(document)
    operations = sum(1 for item in document['paths'].values() for key in item if key != 'parameters')
    print(f'OpenAPI document generated from code: {len(document["paths"])} paths, {operations} operations, '
          'every served route documented, valid OpenAPI 3.1.')
    return 0


def main(argv):
    if argv == ['--check']:
        return check()
    if argv:
        print('usage: python -m api.openapi [--check]', file=sys.stderr)
        return 2
    sys.stdout.buffer.write(document_bytes())
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
