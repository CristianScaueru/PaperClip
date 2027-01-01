"""Disposable-data smoke test for a running PaperClip instance.

Usage:  python smoke.py http://localhost:8080/api/

It creates one folder and two notes whose names carry a random run tag, follows only
returned links, and deletes exactly what it created. It never lists and deletes
existing data. Output contains IDs and outcomes only, never note content.
"""
import os
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from paperclip_client import ApiError, PaperClip  # noqa: E402


def run(entry_url, log=print):
    client = PaperClip(entry_url)
    tag = uuid.uuid4().hex[:8]
    created = []  # every resource this run made, deleted in reverse order at the end
    try:
        folder = client.create_folder(f'Smoke {tag}')
        created.append(folder)
        log(f'folder created {folder.id}')

        note = client.create_note(f'Smoke {tag} alpha', 'Straße first draft')
        created.append(note)
        log(f'note created {note.id}')

        loose = client.create_note(f'Smoke {tag} beta', 'Unfiled body')
        created.append(loose)
        log(f'unfiled note created {loose.id}')

        before_edit = note
        note = client.update_note(note, f'Smoke {tag} alpha edited', 'Straße second draft')
        created[1] = note
        log('note updated with a new ETag')

        try:
            client.update_note(before_edit, 'stale write', 'must not land')
            raise SystemExit('stale write was accepted')
        except ApiError as exc:
            if exc.status != 412:
                raise
            log(f'stale write rejected with {exc.code}')

        hits = client.search('STRASSE')
        found = any(item['id'] == note.id for item in client.iter_items(hits))
        log(f'search for STRASSE finds the note: {found}')
        if not found:
            raise SystemExit('search did not find the disposable note')

        note = client.move_note(note, folder.id)
        created[1] = note
        inside = [item['id'] for item in client.iter_items(client.notes_in_folder(folder))]
        log(f'note moved into folder: {note.id in inside}')
        if note.id not in inside:
            raise SystemExit('moved note missing from folder listing')
        log('smoke test passed')
    finally:
        for resource in reversed(created):
            try:
                # Re-read first so a stale local ETag cannot block cleanup.
                client.delete(client.get(resource))
                log(f'cleaned up {resource.id}')
            except ApiError as exc:
                log(f'cleanup of {resource.id} failed: {exc.code}; remove it manually')


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    run(sys.argv[1])
