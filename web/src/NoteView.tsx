import {useEffect, useState} from 'react';
import {allPages, entry, follow, note, request, type Note, type Resource, type Summary} from './api';
import {Preview} from './Preview';

type ViewState = {status: 'loading'} | {status: 'ready'; note: Note} | {status: 'missing'} | {status: 'error'; message: string};

// Read-only page at /notes/{id}/view: the saved Markdown only, with no navigation, list, fields, buttons or status.
// It renders through the same Preview as the editor, so the safety rules are identical. It finds the note by
// following the documented links (entry, notes, self), the same way the editor opens a note from a bookmark.
export function NoteView({id}: {id: string}) {
  const [state, setState] = useState<ViewState>({status: 'loading'});

  useEffect(() => {
    let current = true;
    setState({status: 'loading'});
    (async () => {
      try {
        const root = (await request<Resource>({rel: 'entry', href: entry, method: 'GET'})).body;
        const found = (await allPages<Summary>(follow(root, 'notes'))).find(n => n.id === id);
        if (!found) {if (current) setState({status: 'missing'}); return;}
        const saved = note(await request<Note>(follow(found, 'self')));
        if (current) setState({status: 'ready', note: saved.body});
      } catch (e) {
        if (!current) return;
        const status = (e as {status?: number}).status;
        setState(status === 404 ? {status: 'missing'} : {status: 'error', message: (e as Error).message});
      }
    })();
    return () => {current = false;};
  }, [id]);

  useEffect(() => {
    document.title = state.status === 'ready' ? state.note.title
      : state.status === 'missing' ? 'Note not found' : state.status === 'error' ? 'Could not open note' : 'Loading note';
  }, [state]);

  if (state.status === 'missing') return <main className="note-view"><p role="alert">Note not found. It may have been deleted.</p></main>;
  if (state.status === 'error') return <main className="note-view"><p role="alert">{state.message}</p></main>;
  if (state.status === 'loading') return <main className="note-view" aria-busy="true"/>;
  return <main className="note-view"><div className="preview"><Preview content={state.note.content}/></div></main>;
}
