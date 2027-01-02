import type {RefObject} from 'react';
import type {Folder} from '../../api';
import type {Editor} from '../../editor';
import {Preview} from '../../Preview';
import {ConflictPanel} from './ConflictPanel';

export function EditorPanel({status, backLabel, onBack, loadingNote, loadError, errorRef, onRetryLoad, editor, folders, tab, onTab, titleRef,
  onTitle, onContent, onMove, onSave, onDelete, onCreateMissing, onKeepEditing, onUseSaved, onReviewSave}: {
  status: string; backLabel: string; onBack: () => void; loadingNote: boolean; loadError: string; errorRef: RefObject<HTMLDivElement | null>;
  onRetryLoad: () => void; editor?: Editor; folders: Folder[]; tab: string; onTab: (tab: string) => void;
  titleRef: RefObject<HTMLInputElement | null>; onTitle: (value: string) => void; onContent: (value: string) => void;
  onMove: (target: string | null) => void; onSave: () => void; onDelete: () => void; onCreateMissing: () => void;
  onKeepEditing: () => void; onUseSaved: () => void; onReviewSave: () => void;
}) {
  const bytes = editor ? new TextEncoder().encode(editor.draft.content).length.toLocaleString() : '';
  return <section className="editor" aria-label="Editor">
    <button className="back" onClick={onBack}>← Back to {backLabel}</button>
    {loadingNote && <p role="status">Loading note…</p>}{loadError && <div role="alert" tabIndex={-1} ref={errorRef}><h2>{loadError}</h2><button onClick={onRetryLoad}>Retry opening note</button></div>}
    {editor && <>
      <div className="editor-actions"><span role="status" aria-live="polite">{status}</span><button className="primary" disabled={editor.busy || !!editor.conflict || editor.missing} onClick={onSave}>{editor.pending ? 'Retry / reconcile' : editor.error && !editor.conflict && !editor.missing ? 'Retry save' : 'Save'}</button></div>
      {editor.error && <p role="alert" className="error">{editor.error}</p>}
      {editor.conflict && <ConflictPanel conflict={editor.conflict} onKeepEditing={onKeepEditing} onUseSaved={onUseSaved} onReviewSave={onReviewSave}/>}
      {editor.missing && <button onClick={onCreateMissing}>Create explicitly as a new note</button>}
      <label className="title-label" htmlFor="title">Title</label><input ref={titleRef} id="title" className="note-title" value={editor.draft.title} placeholder="Untitled note" onChange={e => onTitle(e.target.value)}/>
      <div className="location"><label htmlFor="folder">Location</label><select id="folder" value={editor.folderId || ''} disabled={!editor.baseline || editor.busy || !!editor.pending || !!editor.conflict} onChange={e => onMove(e.target.value || null)}><option value="">Unfiled</option>{folders.map(f => <option key={f.id} value={f.id}>{f.name}</option>)}</select><span>Ctrl / ⌘ S to save</span></div>
      <div className="tabs"><button aria-pressed={tab === 'edit'} onClick={() => onTab('edit')}>Edit</button><button aria-pressed={tab === 'preview'} onClick={() => onTab('preview')}>Preview</button></div>
      <div className={`writing tab-${tab}`}><div className="source"><label htmlFor="content">Markdown</label><textarea id="content" spellCheck value={editor.draft.content} onChange={e => onContent(e.target.value)} placeholder="Start writing here…"/></div><div className="preview"><h2>Preview</h2><Preview content={editor.draft.content}/></div></div>
      <footer><span>{bytes} bytes · Markdown</span>{editor.baseline && <button className="danger" disabled={editor.busy || !!editor.pending || !!editor.conflict} onClick={onDelete}>Delete note</button>}</footer>
    </>}
  </section>;
}
