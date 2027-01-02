"""Stdlib-only PaperClip API client (no web code, no SQLite access).

Discovery starts at the entry document (GET /api/). Every later URL comes from a
returned link with a matching `rel` and method, so the client never builds note or
folder paths by hand.

Retry policy (documented in docs/api/README.md):
- GET: up to MAX_RETRIES automatic retries on 502, 503, 504 or a dropped connection.
- POST with Idempotency-Key: the same key and payload are resent on the same
  retryable outcomes. The server replays the original response, so one resource is
  created even if the first response was lost.
- PUT and DELETE are never resent automatically. A retryable or dropped outcome
  raises UncertainOutcome; call reconcile_update() or deleted() first.
- Any 4xx response (including 412 revision_conflict) is raised at once and never retried.
"""
from dataclasses import dataclass
import http.client
import json
import random
import time
import urllib.error
import urllib.request
import uuid
from urllib.parse import urlencode, urljoin

RETRY_STATUSES = frozenset({502, 503, 504})
MAX_RETRIES = 3
BACKOFF_SECONDS = (1.0, 2.0, 4.0)  # doubling; jitter adds up to 0.25 s
MAX_RETRY_AFTER = 10.0
DEFAULT_TITLE = 'Untitled note'


class ApiError(Exception):
    """The server returned a 4xx/5xx response. `problem` is the parsed problem document."""

    def __init__(self, status, problem):
        self.status = status
        self.problem = problem
        self.code = problem.get('code', 'unknown')
        super().__init__(f'HTTP {status} {self.code}')


class UncertainOutcome(Exception):
    """No usable response arrived. For writes, the change may or may not be saved."""


class TransportError(Exception):
    """No complete HTTP response was received (connection refused, reset, timeout)."""


class MissingLink(KeyError):
    """A required relation is absent from a returned document."""


@dataclass(frozen=True)
class Response:
    status: int
    headers: dict
    body: object


@dataclass(frozen=True)
class Resource:
    """A note or folder representation plus the strong ETag needed for If-Match."""
    doc: dict
    etag: str

    @property
    def id(self):
        return self.doc['id']


def new_idempotency_key():
    """32 hex characters: satisfies the server's 16–128 character [A-Za-z0-9_-] rule."""
    return uuid.uuid4().hex


def default_transport(method, url, headers, body, timeout=10):
    request = urllib.request.Request(url, data=body, method=method, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, dict(response.headers), response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, dict(exc.headers), exc.read()
    except (urllib.error.URLError, http.client.HTTPException, OSError) as exc:
        raise TransportError(str(exc)) from exc


def _lower(headers):
    return {name.lower(): value for name, value in headers.items()}


class PaperClip:
    def __init__(self, entry_url, transport=default_transport, sleep=time.sleep, jitter=random.random):
        self.entry_url = entry_url
        self._transport, self._sleep, self._jitter = transport, sleep, jitter
        self.entry = self._call('GET', entry_url, retry_safe=True).body

    # --- link handling -------------------------------------------------------

    def _href(self, doc, rel, method='GET'):
        for link in doc.get('links', []):
            if link.get('rel') == rel and link.get('method', 'GET') == method:
                return urljoin(self.entry_url, link['href'])
        return None

    def _rel(self, doc, rel, method='GET'):
        href = self._href(doc, rel, method)
        if href is None:
            raise MissingLink(f'No {method} link with rel {rel!r} in the returned document.')
        return href

    # --- transport with bounded retries -------------------------------------

    def _call(self, method, url, *, body=None, headers=None, retry_safe=False):
        data, request_headers = None, {'Accept': 'application/json', **(headers or {})}
        if body is not None:
            data = json.dumps(body, ensure_ascii=False).encode('utf-8')
            request_headers['Content-Type'] = 'application/json'
        retries = MAX_RETRIES if retry_safe else 0
        status, response_headers = None, {}
        for attempt in range(retries + 1):
            if attempt:
                self._sleep(self._delay(attempt - 1, response_headers))
            try:
                status, raw_headers, raw = self._transport(method, url, request_headers, data)
                response_headers = _lower(raw_headers)
            except TransportError:
                status, response_headers, raw = None, {}, b''
            if status is not None and status not in RETRY_STATUSES:
                return self._finish(status, response_headers, raw)
        raise UncertainOutcome(
            f'{method} {url}: no usable response after {retries + 1} attempt(s); last status {status}. '
            'For writes, reconcile with GET before resending.')

    def _delay(self, retry_index, headers):
        advised = headers.get('retry-after', '')
        if advised.isdigit():
            return min(float(advised), MAX_RETRY_AFTER)
        return BACKOFF_SECONDS[retry_index] + 0.25 * self._jitter()

    @staticmethod
    def _finish(status, headers, raw):
        doc = None
        if raw:
            try:
                doc = json.loads(raw.decode('utf-8'))
            except (UnicodeDecodeError, ValueError):
                doc = None
        if status >= 400:
            if isinstance(doc, dict) and 'code' in doc:
                raise ApiError(status, doc)
            # Proxies and load balancers return HTML; report it without echoing the body.
            raise ApiError(status, {'code': 'non_json_error', 'status': status})
        return Response(status, headers, doc)

    def _resource(self, response):
        return Resource(response.body, response.headers.get('etag', ''))

    # --- discovery and reads -------------------------------------------------

    def get(self, resource_or_url):
        url = resource_or_url if isinstance(resource_or_url, str) else self._rel(resource_or_url.doc, 'self')
        return self._resource(self._call('GET', url, retry_safe=True))

    def list_notes(self, limit=50):
        return self._call('GET', self._rel(self.entry, 'notes') + '?' + urlencode({'limit': limit}),
                          retry_safe=True).body

    def list_folders(self, limit=50):
        return self._call('GET', self._rel(self.entry, 'folders') + '?' + urlencode({'limit': limit}),
                          retry_safe=True).body

    def notes_in_folder(self, folder, limit=50):
        return self._call('GET', self._rel(folder.doc, 'notes') + '?' + urlencode({'limit': limit}),
                          retry_safe=True).body

    def search(self, q, scope='all', limit=50):
        url = self._rel(self.entry, 'search') + '?' + urlencode({'q': q, 'scope': scope, 'limit': limit})
        return self._call('GET', url, retry_safe=True).body

    def iter_items(self, collection):
        """Yield items from a collection body, following `next` links until exhausted."""
        while True:
            yield from collection.get('items', [])
            next_url = self._href(collection, 'next')
            if next_url is None:
                return
            collection = self._call('GET', next_url, retry_safe=True).body

    # --- writes --------------------------------------------------------------

    def create_note(self, title, content, folder_id=None, idempotency_key=None):
        """Create a note. Pass the same idempotency_key to retry after an uncertain outcome."""
        key = idempotency_key or new_idempotency_key()
        body = {'title': title, 'content': content, 'folderId': folder_id}
        url = self._rel(self.entry, 'create-note', 'POST')
        return self._resource(self._call('POST', url, body=body,
                                         headers={'Idempotency-Key': key}, retry_safe=True))

    def create_folder(self, name, idempotency_key=None):
        key = idempotency_key or new_idempotency_key()
        url = self._rel(self.entry, 'create-folder', 'POST')
        return self._resource(self._call('POST', url, body={'name': name},
                                         headers={'Idempotency-Key': key}, retry_safe=True))

    def update_note(self, note, title, content):
        """Replace title and content. Raises ApiError(412) if the note changed since `note`."""
        url = self._rel(note.doc, 'edit', 'PUT')
        return self._resource(self._call('PUT', url, body={'title': title, 'content': content},
                                         headers={'If-Match': note.etag}))

    def move_note(self, note, folder_id):
        url = self._rel(note.doc, 'move', 'PUT')
        return self._resource(self._call('PUT', url, body={'folderId': folder_id},
                                         headers={'If-Match': note.etag}))

    def rename_folder(self, folder, name):
        """Rename a folder. Raises ApiError(412) if the folder changed since `folder`."""
        url = self._rel(folder.doc, 'edit', 'PUT')
        return self._resource(self._call('PUT', url, body={'name': name},
                                         headers={'If-Match': folder.etag}))

    def delete(self, resource):
        """Permanently delete a note or folder. Raises ApiError(412) on a stale ETag."""
        url = self._rel(resource.doc, 'delete', 'DELETE')
        self._call('DELETE', url, headers={'If-Match': resource.etag})
        return True

    # --- reconciliation after an UncertainOutcome ----------------------------

    def reconcile_update(self, note, title, content):
        """Return (saved, current). `saved` is True when the server already holds these values."""
        current = self.get(note)
        expected_title = title.strip() or DEFAULT_TITLE
        saved = current.doc.get('title') == expected_title and current.doc.get('content') == content
        return saved, current

    def deleted(self, resource):
        """Return True if the resource is gone. Any other outcome returns False or raises."""
        try:
            self.get(resource)
        except ApiError as exc:
            if exc.status == 404:
                return True
            raise
        return False
