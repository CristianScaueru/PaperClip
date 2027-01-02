#!/usr/bin/env python3
"""Concurrent-write checks against a running PaperClip container (T18, T19, T20; LOC-105).

Two phases, run by tests/container/image_checks.sh around a container restart:

  write   fire concurrent writes at the running image and record every response:
          - 24 concurrent creates with distinct keys, plus two pairs that reuse one key;
          - 8 concurrent edits of one note that all carry the same, now stale, ETag;
          - 5 rounds of a note move into a folder racing a delete of that folder.
  verify  after the container has been restarted, read the store back and check:
          - no acknowledged (201) create is lost, and a reused key returns the same note;
          - exactly one stale-ETag edit wins (200), the others are 412 revision_conflict,
            and the stored note is the winner's content with the winner's ETag;
          - each folder race ends in one of the consistent outcomes, and the acknowledged
            move or delete is visible afterwards.

Writes that the server answers with 503 (retryable, not committed) are allowed; any 500,
non-JSON error, or unexpected status fails. `--self-test` runs the same invariant code on
built-in good and deliberately violating transcripts; it must accept the good one and
report every violation, so the checker cannot pass silently. It is the negative control
for this file and runs in CI (job "repository-checks", step "Concurrency invariant checker self-test").

Usage:
  python3 tests/container/concurrency_checks.py write  --base http://127.0.0.1:18280 --state FILE
  python3 tests/container/concurrency_checks.py verify --base http://127.0.0.1:18280 --state FILE
  python3 tests/container/concurrency_checks.py --self-test
"""
import copy
import json
import secrets
import sys
import threading
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

CREATES = 24
EDITS = 8
RACE_ROUNDS = 5
ALLOWED_WRITE_STATUS = {201, 503}
ALLOWED_EDIT_STATUS = {200, 412, 503}
ALLOWED_MOVE_STATUS = {200, 404, 503}
ALLOWED_DELETE_STATUS = {204, 409, 503}


def request(base, method, path, headers=None, body=None):
    data = None if body is None else json.dumps(body).encode('utf-8')
    req = urllib.request.Request(base + path, data=data, method=method)
    req.add_header('Accept', 'application/json')
    if data is not None:
        req.add_header('Content-Type', 'application/json')
    for name, value in (headers or {}).items():
        req.add_header(name, value)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, {k.lower(): v for k, v in resp.headers.items()}, resp.read()
    except urllib.error.HTTPError as exc:
        return exc.code, {k.lower(): v for k, v in exc.headers.items()}, exc.read()


def problem_code(raw):
    try:
        return json.loads(raw.decode('utf-8')).get('code')
    except (ValueError, AttributeError):
        return None


def key():
    return secrets.token_hex(16)


def write_phase(base, run):
    state = {'run': run, 'creates': [], 'replays': [], 'edit': {}, 'races': []}

    def create(i):
        title = f'Race {run}-{i}'
        content = f'content {run}-{i}'
        status, headers, raw = request(base, 'POST', '/api/v1/notes',
                                       {'Idempotency-Key': key()}, {'title': title, 'content': content, 'folderId': None})
        note_id = json.loads(raw)['id'] if status == 201 else None
        return {'title': title, 'content': content, 'status': status, 'id': note_id,
                'etag': headers.get('etag'), 'code': None if status == 201 else problem_code(raw)}

    with ThreadPoolExecutor(max_workers=16) as pool:
        state['creates'] = list(pool.map(create, range(CREATES)))

    # Two keys, each used by two concurrent requests with the same body: both must agree.
    for n in range(2):
        shared = key()
        body = {'title': f'Replay {run}-{n}', 'content': 'same key', 'folderId': None}
        barrier = threading.Barrier(2)

        def replay(_):
            barrier.wait()
            status, _h, raw = request(base, 'POST', '/api/v1/notes', {'Idempotency-Key': shared}, body)
            return {'status': status, 'id': json.loads(raw).get('id') if status == 201 else None,
                    'code': None if status == 201 else problem_code(raw)}

        with ThreadPoolExecutor(max_workers=2) as pool:
            state['replays'].append({'title': body['title'], 'results': list(pool.map(replay, range(2)))})

    # Stale-ETag edits: one note, eight writers that all read the same ETag before any edit.
    status, _h, raw = request(base, 'POST', '/api/v1/notes', {'Idempotency-Key': key()},
                              {'title': f'Edit {run}', 'content': 'base', 'folderId': None})
    if status != 201:
        raise SystemExit(f'setup for stale edits failed with HTTP {status}')
    edit_id = json.loads(raw)['id']
    status, headers, _raw = request(base, 'GET', f'/api/v1/notes/{edit_id}')
    stale_etag = headers.get('etag')
    barrier = threading.Barrier(EDITS)

    def edit(i):
        barrier.wait()
        content = f'edit {run}-{i}'
        status, headers, raw = request(base, 'PUT', f'/api/v1/notes/{edit_id}',
                                       {'If-Match': stale_etag}, {'title': f'Edit {run}', 'content': content})
        return {'content': content, 'status': status, 'etag': headers.get('etag'),
                'code': None if status == 200 else problem_code(raw)}

    with ThreadPoolExecutor(max_workers=EDITS) as pool:
        results = list(pool.map(edit, range(EDITS)))
    state['edit'] = {'id': edit_id, 'staleEtag': stale_etag, 'results': results}

    # Folder move racing a folder delete, several rounds. The folder is empty until the move lands.
    for n in range(RACE_ROUNDS):
        status, _h, raw = request(base, 'POST', '/api/v1/folders', {'Idempotency-Key': key()}, {'name': f'Race folder {run}-{n}'})
        if status != 201:
            raise SystemExit(f'setup for folder race failed with HTTP {status}')
        folder_id = json.loads(raw)['id']
        status, _h, raw = request(base, 'POST', '/api/v1/notes', {'Idempotency-Key': key()},
                                  {'title': f'Moving {run}-{n}', 'content': 'move me', 'folderId': None})
        if status != 201:
            raise SystemExit(f'setup for folder race failed with HTTP {status}')
        note_id = json.loads(raw)['id']
        _s, nh, _r = request(base, 'GET', f'/api/v1/notes/{note_id}')
        _s, fh, _r = request(base, 'GET', f'/api/v1/folders/{folder_id}')
        note_etag, folder_etag = nh.get('etag'), fh.get('etag')
        barrier = threading.Barrier(2)

        def move():
            barrier.wait()
            s, _h, r = request(base, 'PUT', f'/api/v1/notes/{note_id}/folder',
                               {'If-Match': note_etag}, {'folderId': folder_id})
            return s, problem_code(r) if s != 200 else None

        def delete():
            barrier.wait()
            s, _h, r = request(base, 'DELETE', f'/api/v1/folders/{folder_id}', {'If-Match': folder_etag})
            return s, problem_code(r) if s not in (204,) else None

        with ThreadPoolExecutor(max_workers=2) as pool:
            move_future, delete_future = pool.submit(move), pool.submit(delete)
            move_status, move_code = move_future.result()
            delete_status, delete_code = delete_future.result()
        state['races'].append({'folderId': folder_id, 'noteId': note_id,
                               'move': {'status': move_status, 'code': move_code},
                               'delete': {'status': delete_status, 'code': delete_code}})
    return state


def evaluate_write(state):
    """Invariants that must hold on the recorded responses, before any restart."""
    failures = []
    for c in state['creates']:
        if c['status'] not in ALLOWED_WRITE_STATUS:
            failures.append(f"create {c['title']!r}: unexpected HTTP {c['status']}")
        if c['status'] == 201 and not c['id']:
            failures.append(f"create {c['title']!r}: 201 without an id")
    if not any(c['status'] == 201 for c in state['creates']):
        failures.append('no concurrent create was acknowledged')
    for r in state['replays']:
        statuses = [x['status'] for x in r['results']]
        if any(s not in ALLOWED_WRITE_STATUS for s in statuses):
            failures.append(f"replay {r['title']!r}: unexpected statuses {statuses}")
        ids = {x['id'] for x in r['results'] if x['status'] == 201}
        if len(ids) > 1:
            failures.append(f"replay {r['title']!r}: one key produced different notes {sorted(ids)}")
    results = state['edit'].get('results', [])
    statuses = [x['status'] for x in results]
    if any(s not in ALLOWED_EDIT_STATUS for s in statuses):
        failures.append(f'stale edits: unexpected statuses {statuses}')
    if statuses.count(200) != 1:
        failures.append(f'stale edits: expected exactly one 200, got {statuses.count(200)}')
    for x in results:
        if x['status'] == 412 and x['code'] != 'revision_conflict':
            failures.append(f"stale edit 412 not reported as revision_conflict (code {x['code']!r})")
    for n, race in enumerate(state['races']):
        pair = (race['move']['status'], race['delete']['status'])
        if race['move']['status'] not in ALLOWED_MOVE_STATUS or race['delete']['status'] not in ALLOWED_DELETE_STATUS:
            failures.append(f'folder race {n}: unexpected statuses move={pair[0]} delete={pair[1]}')
        if pair == (200, 204):
            failures.append(f'folder race {n}: move and folder delete were both acknowledged')
        if race['delete']['status'] == 409 and race['delete']['code'] != 'folder_not_empty':
            failures.append(f"folder race {n}: delete 409 is not folder_not_empty ({race['delete']['code']!r})")
        if race['move']['status'] == 404 and race['move']['code'] != 'not_found':
            failures.append(f"folder race {n}: move 404 is not not_found ({race['move']['code']!r})")
    return failures


def evaluate_verify(state, observed):
    """Invariants on what the store returns after a restart. observed holds the read-backs."""
    failures = []
    for c in state['creates']:
        if c['status'] != 201:
            continue
        got = observed['notes'].get(c['id'])
        if got is None:
            failures.append(f"acknowledged create {c['title']!r} ({c['id']}) is lost after restart")
        elif got.get('title') != c['title'] or got.get('content') != c['content']:
            failures.append(f"acknowledged create {c['title']!r} changed after restart")
    for r in state['replays']:
        ids = {x['id'] for x in r['results'] if x['status'] == 201}
        if not ids:
            failures.append(f"replay {r['title']!r}: no acknowledged note to verify")
        for note_id in ids:
            if note_id not in observed['notes']:
                failures.append(f"replayed key's note {note_id} is lost after restart")
    edit = state['edit']
    winners = [x for x in edit.get('results', []) if x['status'] == 200]
    if len(winners) == 1:
        winner = winners[0]
        got = observed['notes'].get(edit['id'])
        if got is None:
            failures.append('stale-edit note is missing after restart')
        else:
            if got.get('content') != winner['content']:
                failures.append('stale-edit note does not hold the winning content after restart')
            if observed['etags'].get(edit['id']) != winner['etag']:
                failures.append('stale-edit note ETag after restart differs from the winning response')
    for n, race in enumerate(state['races']):
        folder_present = observed['folders'].get(race['folderId']) is not None
        note = observed['notes'].get(race['noteId'])
        if note is None:
            failures.append(f'folder race {n}: the moved note is missing after restart')
            continue
        folder_of_note = note.get('folderId')
        if folder_of_note not in (None, race['folderId']):
            failures.append(f'folder race {n}: note points at an unknown folder')
        if folder_of_note == race['folderId'] and not folder_present:
            failures.append(f'folder race {n}: note is filed in a folder that no longer exists')
        if race['move']['status'] == 200 and folder_of_note != race['folderId']:
            failures.append(f'folder race {n}: acknowledged move is not visible after restart')
        if race['delete']['status'] == 204 and folder_present:
            failures.append(f'folder race {n}: acknowledged folder delete is not visible after restart')
    return failures


def read_back(base, state):
    observed = {'notes': {}, 'etags': {}, 'folders': {}}
    ids = [c['id'] for c in state['creates'] if c['status'] == 201]
    ids += [x['id'] for r in state['replays'] for x in r['results'] if x['status'] == 201]
    ids += [state['edit']['id']] + [race['noteId'] for race in state['races']]
    for note_id in set(ids):
        status, headers, raw = request(base, 'GET', f'/api/v1/notes/{note_id}')
        if status == 200:
            observed['notes'][note_id] = json.loads(raw)
            observed['etags'][note_id] = headers.get('etag')
    for race in state['races']:
        status, _h, raw = request(base, 'GET', f"/api/v1/folders/{race['folderId']}")
        if status == 200:
            observed['folders'][race['folderId']] = json.loads(raw)
    return observed


def self_test():
    """Good transcript must pass; every injected violation must be reported."""
    good_state = {
        'run': 'selftest',
        'creates': [{'title': f'c{i}', 'content': f'x{i}', 'status': 201, 'id': f'n_{i}', 'etag': None, 'code': None}
                    for i in range(3)] + [{'title': 'c-busy', 'content': 'y', 'status': 503, 'id': None, 'etag': None, 'code': 'temporarily_unavailable'}],
        'replays': [{'title': 'r', 'results': [{'status': 201, 'id': 'n_r', 'code': None}, {'status': 201, 'id': 'n_r', 'code': None}]}],
        'edit': {'id': 'n_e', 'staleEtag': '"n_e-r1"', 'results': [
            {'content': 'e0', 'status': 200, 'etag': '"n_e-r2"', 'code': None},
            {'content': 'e1', 'status': 412, 'etag': None, 'code': 'revision_conflict'},
            {'content': 'e2', 'status': 412, 'etag': None, 'code': 'revision_conflict'}]},
        'races': [{'folderId': 'f_1', 'noteId': 'n_m', 'move': {'status': 200, 'code': None},
                   'delete': {'status': 409, 'code': 'folder_not_empty'}},
                  {'folderId': 'f_2', 'noteId': 'n_k', 'move': {'status': 404, 'code': 'not_found'},
                   'delete': {'status': 204, 'code': None}}],
    }
    good_observed = {
        'notes': {'n_0': {'title': 'c0', 'content': 'x0'}, 'n_1': {'title': 'c1', 'content': 'x1'},
                  'n_2': {'title': 'c2', 'content': 'x2'}, 'n_r': {'title': 'r', 'content': 'same key'},
                  'n_e': {'title': 'e', 'content': 'e0', 'folderId': None},
                  'n_m': {'title': 'm', 'content': 'm', 'folderId': 'f_1'},
                  'n_k': {'title': 'k', 'content': 'k', 'folderId': None}},
        'etags': {'n_e': '"n_e-r2"'},
        'folders': {'f_1': {'name': 'one'}},
    }
    violations = {
        'lost acknowledged create': lambda s, o: o['notes'].pop('n_1'),
        'replay key yields a note that is gone': lambda s, o: o['notes'].pop('n_r'),
        'two stale edits both acknowledged': lambda s, o: s['edit']['results'][1].update(status=200, code=None),
        'stale edit rejected without revision_conflict': lambda s, o: s['edit']['results'][1].update(code='internal_error'),
        'stale edit 500': lambda s, o: s['edit']['results'][1].update(status=500),
        'winning content lost after restart': lambda s, o: o['notes']['n_e'].update(content='e1'),
        'winning ETag changed after restart': lambda s, o: o['etags'].update(n_e='"n_e-r1"'),
        'move and folder delete both acknowledged': lambda s, o: s['races'][0]['delete'].update(status=204, code=None),
        'acknowledged move not visible': lambda s, o: o['notes']['n_m'].update(folderId=None),
        'note filed in a deleted folder': lambda s, o: o['folders'].pop('f_1'),
        'folder race 500': lambda s, o: s['races'][1]['move'].update(status=500, code='internal_error'),
        'acknowledged folder delete reappears': lambda s, o: o['folders'].update(f_2={'name': 'back'}),
    }
    good_failures = evaluate_write(good_state) + evaluate_verify(good_state, copy.deepcopy(good_observed))
    if good_failures:
        print('self-test: good transcript was rejected:', good_failures, file=sys.stderr)
        return 1
    missed = []
    for label, mutate in violations.items():
        state, observed = copy.deepcopy(good_state), copy.deepcopy(good_observed)
        mutate(state, observed)
        if not (evaluate_write(state) + evaluate_verify(state, observed)):
            missed.append(label)
    if missed:
        print('self-test: violations not detected:', missed, file=sys.stderr)
        return 1
    print(f'concurrency invariant self-test ok: good transcript accepted, {len(violations)} injected violations detected')
    return 0


def main(argv):
    if argv == ['--self-test']:
        return self_test()
    if len(argv) != 5 or argv[0] not in ('write', 'verify') or argv[1] != '--base' or argv[3] != '--state':
        print(__doc__, file=sys.stderr)
        return 2
    phase, base, path = argv[0], argv[2].rstrip('/'), argv[4]
    if phase == 'write':
        state = write_phase(base, secrets.token_hex(4))
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(state, f, indent=2)
        failures = evaluate_write(state)
        for race in state['races']:
            print(f"folder race: move HTTP {race['move']['status']}, folder delete HTTP {race['delete']['status']}")
        statuses = sorted({c['status'] for c in state['creates']})
        print(f"concurrent creates: {len(state['creates'])} sent, statuses {statuses}, "
              f"{sum(c['status'] == 201 for c in state['creates'])} acknowledged")
        print(f"stale edits: statuses {sorted(x['status'] for x in state['edit']['results'])}")
    else:
        with open(path, encoding='utf-8') as f:
            state = json.load(f)
        observed = read_back(base, state)
        failures = evaluate_verify(state, observed) + evaluate_write(state)
        print(f"verified {sum(c['status'] == 201 for c in state['creates'])} acknowledged creates, "
              f"{len(state['races'])} folder races and the stale-edit winner after restart")
    if failures:
        for item in failures:
            print('FAIL', item, file=sys.stderr)
        return 1
    print(f'concurrency {phase} checks passed')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
