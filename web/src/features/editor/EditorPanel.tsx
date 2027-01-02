import {useRef, type RefObject} from 'react';
import {entry, type Folder, type Resource} from '../../api';
import {Button} from '../../components/atoms/Button';
import {SelectField} from '../../components/atoms/SelectField';
import {StatusText} from '../../components/atoms/StatusText';
import {TextArea, TextField} from '../../components/atoms/TextField';
import type {Editor} from '../../editor';
import {Preview} from '../../Preview';
import {ConflictPanel} from './ConflictPanel';
import {MarkdownToolbar} from './MarkdownToolbar';
import {runMarkdownAction} from './applyToTextarea';
import {isMacPlatform, shortcutAction} from '../../markdownShortcuts';

export function EditorPanel({status, backLabel, onBack, loadingNote, loadError, errorRef, onRetryLoad, editor, folders, tab, onTab, titleRef,
  onTitle, onContent, onMove, onSave, onDelete, onCreateMissing, onKeepEditing, onUseSaved, onReviewSave}: {
  status: string; backLabel: string; onBack: () => void; loadingNote: boolean; loadError: string; errorRef: RefObject<HTMLDivElement | null>;
  onRetryLoad: () => void; editor?: Editor; folders: Folder[]; tab: string; onTab: (tab: string) => void;
  titleRef: RefObject<HTMLInputElement | null>; onTitle: (value: string) => void; onContent: (value: string) => void;
  onMove: (target: string | null) => void; onSave: () => void; onDelete: () => void; onCreateMissing: () => void;
  onKeepEditing: () => void; onUseSaved: () => void; onReviewSave: () => void;
}) {
  const sourceRef = useRef<HTMLTextAreaElement>(null);
  const bytes = editor ? new TextEncoder().encode(editor.draft.content).length.toLocaleString() : '';
  // Read-only links to the saved version, from the note's own relations. Plain anchors open in a new tab, so they never pass the unsaved-changes guard.
  const saved = editor?.baseline && !editor.missing ? editor.baseline.body : undefined;
  const savedLinks = [{rel: 'view', label: 'View'}, {rel: 'view-plain', label: 'Plain text'}].flatMap(({rel, label}) => {
    const href = saved && savedHref(saved, rel);
    return href ? [{rel, label, href}] : [];
  });
  return <section className="editor" aria-label="Editor">
    <Button className="back" onClick={onBack}>← Back to {backLabel}</Button>
    {loadingNote && <StatusText as="p">Loading note…</StatusText>}{loadError && <div role="alert" tabIndex={-1} ref={errorRef}><h2>{loadError}</h2><Button onClick={onRetryLoad}>Retry opening note</Button></div>}
    {editor && <>
      <div className="editor-actions"><StatusText polite>{status}</StatusText><Button className="primary" disabled={editor.busy || !!editor.conflict || editor.missing} onClick={onSave}>{editor.pending ? 'Retry / reconcile' : editor.error && !editor.conflict && !editor.missing ? 'Retry save' : 'Save'}</Button></div>
      {editor.error && <p role="alert" className="error">{editor.error}</p>}
      {editor.conflict && <ConflictPanel conflict={editor.conflict} onKeepEditing={onKeepEditing} onUseSaved={onUseSaved} onReviewSave={onReviewSave}/>}
      {editor.missing && <Button onClick={onCreateMissing}>Create explicitly as a new note</Button>}
      <TextField ref={titleRef} id="title" label="Title" labelClassName="title-label" className="note-title" value={editor.draft.title} placeholder="Untitled note" onChange={e => onTitle(e.target.value)}/>
      <div className="location"><SelectField id="folder" label="Location" value={editor.folderId || ''} disabled={!editor.baseline || editor.busy || !!editor.pending || !!editor.conflict} onChange={e => onMove(e.target.value || null)}><option value="">Unfiled</option>{folders.map(f => <option key={f.id} value={f.id}>{f.name}</option>)}</SelectField><span>Ctrl / ⌘ S to save</span></div>
      {savedLinks.length > 0 && <nav className="saved-links" aria-label="Saved version">{savedLinks.map(link => <a key={link.rel} href={link.href} target="_blank" rel="noopener noreferrer">{link.label}</a>)}</nav>}
      <div className="tabs"><Button aria-pressed={tab === 'edit'} onClick={() => onTab('edit')}>Edit</Button><Button aria-pressed={tab === 'preview'} onClick={() => onTab('preview')}>Preview</Button></div>
      <div className={`writing tab-${tab}`}><div className="source"><MarkdownToolbar onAction={action => sourceRef.current && runMarkdownAction(sourceRef.current, action)}/><TextArea ref={sourceRef} id="content" label="Markdown" spellCheck value={editor.draft.content} onChange={e => onContent(e.target.value)} placeholder="Start writing here…" onKeyDown={e => {const action = shortcutAction(e, isMacPlatform()); if (action) {e.preventDefault(); runMarkdownAction(e.currentTarget, action);}}}/></div><div className="preview"><h2>Preview</h2><Preview content={editor.draft.content}/></div></div>
      <footer><span>{bytes} bytes · Markdown</span>{editor.baseline && <Button className="danger" disabled={editor.busy || !!editor.pending || !!editor.conflict} onClick={onDelete}>Delete note</Button>}</footer>
    </>}
  </section>;
}

// The href of a saved note's relation, resolved against the API and limited to its origin. Absent or foreign relations give no link.
function savedHref(resource: Resource, rel: string) {
  const link = resource.links.find(l => l.rel === rel);
  if (!link) return undefined;
  const url = new URL(link.href, entry);
  return url.origin === new URL(entry).origin ? url.href : undefined;
}
