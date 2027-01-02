"""Canonical validation and representation helpers shared by every API route."""
from datetime import datetime, timezone
import json
import re
from .storage import Problem

BODY_LIMIT = 2_097_152


def now():
    return datetime.now(timezone.utc).isoformat(timespec='microseconds').replace('+00:00', 'Z')


def link(rel, href, method='GET'):
    return {'rel': rel, 'href': href, 'method': method}


def fail_field(field, message):
    raise Problem(422, 'validation_failed', 'Correct the listed fields.',
                  [{'pointer': '/' + field, 'code': 'invalid', 'message': message}])


def string(value, field):
    if not isinstance(value, str):
        fail_field(field, 'A string is required.')
    try:
        value.encode('utf-8')
    except UnicodeEncodeError:
        fail_field(field, 'Use valid Unicode characters.')
    return value


def label(value, field, blank=False):
    value = string(value, field)
    if any(c in value for c in '\r\n\v\f\x85\u2028\u2029'):
        fail_field(field, 'Use a single line.')
    value = value.strip()
    if blank and not value:
        value = 'Untitled note'
    if not value or len(value) > 200:
        fail_field(field, 'Use 1–200 Unicode code points.')
    return value


def validate(data, kind, create=False):
    required = {'title', 'content'} if kind == 'notes' else {'name'} if kind == 'folders' else {'folderId'}
    allowed = required | ({'folderId'} if kind == 'notes' and create else set())
    if not isinstance(data, dict) or not required <= data.keys() or data.keys() - allowed:
        fail_field('', 'Missing, read-only or unknown fields.')
    result = dict(data)
    if kind == 'notes':
        result['title'] = label(data['title'], 'title', blank=True)
        result['content'] = string(data['content'], 'content')
        if len(result['content'].encode('utf-8')) > 1_048_576:
            fail_field('content', 'Use at most 1,048,576 UTF-8 bytes.')
        if create:
            result.setdefault('folderId', None)
    if kind == 'folders':
        result['name'] = label(data['name'], 'name')
        if result['name'].casefold() in ('all notes', 'unfiled'):
            fail_field('name', 'This name is reserved.')
    if 'folderId' in result and result['folderId'] is not None:
        if not isinstance(result['folderId'], str) or not re.fullmatch(r'[a-zA-Z0-9_-]{1,128}', result['folderId']):
            fail_field('folderId', 'Use a folder ID or null.')
    return result


def parse_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError('Duplicate key')
            result[key] = value
        return result
    try:
        return json.loads(raw.decode('utf-8'), object_pairs_hook=pairs,
                          parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
    except (UnicodeError, ValueError, RecursionError):
        raise Problem(400, 'invalid_request', 'Malformed JSON or duplicate object keys.') from None


def tag(row):
    return '"' + row['id'] + '-r' + str(row['revision']) + '"'


def precondition(header, row):
    if not header:
        raise Problem(428, 'precondition_required', 'Supply the last individual resource ETag in If-Match.')
    if not re.fullmatch(r'"[^"\s,]+"', header):
        raise Problem(400, 'invalid_request', 'Supply exactly one strong ETag.')
    if header != tag(row):
        raise Problem(412, 'revision_conflict', 'Changed elsewhere. Read and review the saved version.')


def representation(row, kind, summary=False):
    fields = ['id', 'createdAt', 'updatedAt'] + (['title', 'folderId'] if kind == 'notes' else ['name'])
    if kind == 'notes' and not summary:
        fields.append('content')
    doc = {key: row[key] for key in fields}
    path = '/api/v1/' + kind + '/' + row['id']
    doc['links'] = [link('self', path), link('collection', '/api/v1/' + kind),
                    link('edit', path, 'PUT'), link('delete', path, 'DELETE')]
    doc['links'].append(link('move', path + '/folder', 'PUT') if kind == 'notes'
                        else link('notes', path + '/notes'))
    if kind == 'notes':
        # For people opening the note in a browser; not a sharing or integration feature (docs/integrations.md).
        doc['links'] += [link('view', '/notes/' + row['id'] + '/view'),
                         link('view-plain', '/notes/' + row['id'] + '/view/plain')]
    return doc
