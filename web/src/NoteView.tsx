import {useEffect, useState} from 'react';
import {entry, note, request, type Link, type Note} from './api';
import {Preview} from './Preview';

type ViewState = {status: 'loading'} | {status: 'ready'; note: Note} | {status: 'missing'} | {status: 'error'; message: string};

// Read-only page at /notes/{id}/view: the saved Markdown only, with no navigation, list, fields, buttons or status.
// It renders through the same Preview as the editor, so the safety rules are identical. It reads the single note
// at its self path, GET /api/v1/notes/{id}, built from the id in its own address (docs/api/README.md, Note views).
// This is the one place a client builds a note path: paging the whole collection to find one note would slow the
// view down as notes grow (LOC-91, criterion 11).
function selfLink(id: string): Link {
  return {rel: 'self', href: new URL(`v1/notes/${encodeURIComponent(id)}`, entry).href, method: 'GET'};
}

export function NoteView({id}: {id: string}) {
  const [state, setState] = useState<ViewState>({status: 'loading'});

  useEffect(() => {
    let current = true;
    setState({status: 'loading'});
    (async () => {
      try {
        const saved = note(await request<Note>(selfLink(id)));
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
  // An empty note renders as an empty page. "Nothing to preview yet" belongs to the editor preview only (LOC-91, criterion 1).
  return <main className="note-view"><div className="preview">{state.note.content ? <Preview content={state.note.content}/> : null}</div></main>;
}
