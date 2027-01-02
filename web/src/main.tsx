import React, {useEffect, useRef, useState} from 'react';
import {createRoot} from 'react-dom/client';
import {ApiError, allPages, entry, follow, note, request, type Folder, type Link, type Note, type Page, type Resource, type Result, type Summary} from './api';
import {dirty, emptyEditor, loaded, saveEditor, type Editor} from './editor';
import {Preview} from './Preview';
import './style.css';

type View = {kind: 'all' | 'unfiled' | 'folder' | 'search'; folder?: Folder; query?: string};
type Dialog = {title: string; message: string; action: () => Promise<void>; label: string; input?: string};
function App() {
  const [root, setRoot] = useState<Resource>();
  const [folders, setFolders] = useState<Folder[]>([]);
  const foldersRef = useRef<Folder[]>([]); foldersRef.current = folders;
  const [folderError, setFolderError] = useState('');
  const [view, setView] = useState<View>({kind: 'all'});
  const viewRef = useRef(view); viewRef.current = view;
  const [page, setPage] = useState<Page<Summary>>();
  const [listError, setListError] = useState('');
  const [listBusy, setListBusy] = useState(false);
  const listEpoch = useRef(0);
  // The rendered list, so reloads can keep the position the user had reached through Load more.
  const pageRef = useRef<Page<Summary>>(undefined); pageRef.current = page;
  const [editor, reactSetEditor] = useState<Editor>();
  const editorRef = useRef<Editor | undefined>(undefined);
  const setEditor = (value: Editor | undefined) => {editorRef.current = value; reactSetEditor(value);};
  const [loadingNote, setLoadingNote] = useState(false);
  const [loadError, setLoadError] = useState('');
  const [retryLoad, setRetryLoad] = useState<(() => void)>();
  const [query, setQuery] = useState('');
  const [message, setMessage] = useState('');
  const [dialog, setDialog] = useState<Dialog>();
  const [dialogBusy, setDialogBusy] = useState(false);
  const [dialogError, setDialogError] = useState('');
  const [input, setInput] = useState('');
  const dialogRef = useRef<HTMLDialogElement>(null);
  const cancelRef = useRef<HTMLButtonElement>(null);
  const [leave, setLeave] = useState<(() => void)>();
  const leaveRef = useRef<HTMLDialogElement>(null);
  const [tab, setTab] = useState('edit');
  // True when the last list failure came from the entry/folder check, so Retry must re-run boot rather than reload a list.
  const retryBoot = useRef(false);
  const titleRef = useRef<HTMLInputElement>(null);
  const loadingEpoch = useRef(0);
  const routeRef = useRef(location.pathname + location.search);
  // History position of the current entry; popstate events caused by our own restore/leave moves are skipped.
  const index = useRef<number>(typeof history.state?.i === 'number' ? history.state.i : 0);
  const skipPop = useRef(0);
  const focusTitle = useRef(false);
  const errorRef = useRef<HTMLDivElement>(null);

  async function loadFolders(r = root): Promise<Folder[] | undefined> {
    if (!r) return undefined;
    try {const list = await allPages<Folder>(follow(r, 'folders')); setFolders(list); setFolderError(''); return list;}
    catch (e) {setFolderError((e as Error).message); return undefined;}
  }
  function viewLink(v: View, r: Resource): Link {
    if (v.kind === 'folder') return follow(v.folder!, 'notes');
    if (v.kind === 'unfiled') return follow(r, 'unfiled');
    const l = follow(r, 'search');
    const u = new URL(l.href); if (v.query) u.searchParams.set('q', v.query);
    return {...l, href: u.href};
  }
  // Stable list URLs use query parameters on the root document, which the API server already serves.
  function viewPath(v: View) {
    if (v.kind === 'folder') return '/?folder=' + encodeURIComponent(v.folder!.id);
    if (v.kind === 'unfiled') return '/?list=unfiled';
    if (v.kind === 'search' && v.query) return '/?q=' + encodeURIComponent(v.query);
    return '/';
  }
  async function loadList(v = viewRef.current, r = root, next?: Link, keep = 0) {
    if (!r) return;
    const epoch = ++listEpoch.current;
    setListBusy(true); setListError('');
    // A position-keeping reload leaves the rendered list in place, so a later return to the list still knows the count.
    if (!next && !keep) setPage(undefined);
    try {
      const collection = (body: Page<Summary>) => {
        if (!Array.isArray(body.items) || body.items.some(n => typeof n.title !== 'string' || typeof n.id !== 'string')) throw new Error('Invalid note collection.');
        return body.items;
      };
      let result = await request<Page<Summary>>(next || viewLink(v, r));
      let items = collection(result.body);
      // Restore a position reached through Load more: follow further pages until the earlier count is loaded again.
      while (epoch === listEpoch.current && items.length < keep && result.body.links.some(l => l.rel === 'next')) {
        result = await request<Page<Summary>>(follow(result.body, 'next', result.url));
        items = [...items, ...collection(result.body)];
      }
      if (epoch !== listEpoch.current) return;
      const body = result.body;
      setPage(previous => {
        const merged = next && previous ? [...previous.items, ...items] : items;
        return {...body, items: [...new Map(merged.map(n => [n.id, n])).values()]};
      });
    } catch (e) {if (epoch === listEpoch.current) setListError((e as Error).message);}
    finally {if (epoch === listEpoch.current) setListBusy(false);}
  }
  // Reloads that return to the same list (after a note, save, move or delete) keep the loaded position.
  // A note deleted in this tab leaves the rendered rows at once, so a failed reload can never show it as if it still exists.
  function loadedCount() {return pageRef.current?.items.length ?? 0;}
  function reloadList(removedId?: string) {
    const remaining = (pageRef.current?.items ?? []).filter(n => n.id !== removedId).length;
    if (removedId) setPage(previous => previous && {...previous, items: previous.items.filter(n => n.id !== removedId)});
    void loadList(viewRef.current, root, undefined, remaining);
  }
  function sameView(a: View, b: View) {return a.kind === b.kind && a.folder?.id === b.folder?.id && (a.query ?? '') === (b.query ?? '');}
  function route(path: string, replace = false) {
    if (replace) history.replaceState({view: viewRef.current, i: index.current}, '', path);
    else {index.current += 1; history.pushState({view: viewRef.current, i: index.current}, '', path);}
    routeRef.current = path;
  }
  // Move through browser history without treating the resulting popstate as a user navigation.
  function travel(delta: number) {skipPop.current += 1; history.go(delta);}
  async function openNote(link: Link, changeRoute = true) {
    const epoch = ++loadingEpoch.current;
    setLoadingNote(true); setLoadError(''); setEditor(undefined);
    setRetryLoad(() => () => void openNote(link, changeRoute));
    try {
      const result = note(await request<Note>(link));
      if (epoch !== loadingEpoch.current) return;
      setEditor(loaded(result));
      focusTitle.current = true;
      if (changeRoute) route('/notes/' + result.body.id);
    } catch (e) {if (epoch === loadingEpoch.current) setLoadError((e as ApiError).status === 404 ? 'Note not found. It may have been deleted.' : (e as Error).message);}
    finally {if (epoch === loadingEpoch.current) setLoadingNote(false);}
  }
  async function openDirect(r: Resource, id: string) {
    setLoadingNote(true);
    setRetryLoad(() => () => void openDirect(r, id));
    try {
      // A bookmark starts with the documented entry, then follows collection/self links.
      const notes = await allPages<Summary>(follow(r, 'notes'));
      const found = notes.find(n => n.id === id);
      if (!found) throw new Error('Note not found. It may have been deleted.');
      await openNote(follow(found, 'self'), false);
    } catch (e) {setLoadError((e as Error).message); setLoadingNote(false);}
  }
  // Resolves the list named by the URL. Folder URLs are checked against the loaded folder list.
  function viewFromUrl(folders?: Folder[]): {view: View} | {error: string} {
    const params = new URLSearchParams(location.search);
    const folderId = params.get('folder');
    if (folderId) {
      if (!folders) return {error: 'Folders could not be loaded, so this folder cannot be opened. Retry.'};
      const folder = folders.find(f => f.id === folderId);
      return folder ? {view: {kind: 'folder', folder}} : {error: 'Folder not found. It may have been deleted.'};
    }
    if (params.get('list') === 'unfiled') return {view: {kind: 'unfiled'}};
    const q = (params.get('q') || '').trim();
    return {view: q ? {kind: 'search', query: q} : {kind: 'all'}};
  }
  async function boot() {
    try {
      const result = await request<Resource>({rel: 'entry', href: entry, method: 'GET'});
      // Publish the root only after the initial view is chosen, so Search and New note cannot race with boot.
      const list = await loadFolders(result.body);
      const resolved = viewFromUrl(list);
      const view = 'view' in resolved ? resolved.view : {kind: 'all'} as View;
      if (!history.state || typeof history.state.i !== 'number') history.replaceState({view, i: 0}, '', location.href);
      index.current = typeof history.state?.i === 'number' ? history.state.i : 0;
      setView(view); viewRef.current = view;
      // Only a URL-provided query may set the box: text the user typed while booting must survive.
      if (view.kind === 'search') setQuery(view.query!);
      retryBoot.current = 'error' in resolved;
      if ('error' in resolved) {setListError(resolved.error); setPage(undefined);}
      else await loadList(view, result.body);
      setRoot(result.body);
      const id = /^\/notes\/([a-zA-Z0-9_-]+)$/.exec(location.pathname)?.[1];
      if (id) await openDirect(result.body, id);
    } catch (e) {retryBoot.current = true; setListError((e as Error).message);}
  }
  useEffect(() => {void boot();}, []);
  useEffect(() => {
    const beforeUnload = (e: BeforeUnloadEvent) => {if (editorRef.current && dirty(editorRef.current)) {e.preventDefault(); e.returnValue = '';}};
    const shortcut = (e: KeyboardEvent) => {if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's' && editorRef.current) {e.preventDefault(); void save();}};
    const back = (event: PopStateEvent) => {
      if (skipPop.current > 0) {skipPop.current -= 1; return;}
      const to = typeof event.state?.i === 'number' ? event.state.i : index.current;
      const from = index.current;
      const target = location.pathname + location.search;
      const stored: View = event.state?.view || {kind: 'all'};
      // A history entry keeps the folder name it had when the entry was made; the current name comes from the folder list.
      const targetView: View = stored.kind === 'folder' ? {...stored, folder: foldersRef.current.find(f => f.id === stored.folder!.id) ?? stored.folder} : stored;
      const apply = () => {
        const keep = sameView(viewRef.current, targetView) ? loadedCount() : 0;
        index.current = to;
        routeRef.current = target;
        setView(targetView); viewRef.current = targetView; setQuery(targetView.kind === 'search' ? targetView.query! : '');
        setLoadError(''); ++loadingEpoch.current; setEditor(undefined);
        void loadList(targetView, undefined, undefined, keep);
        const id = /^\/notes\/([a-zA-Z0-9_-]+)$/.exec(target)?.[1];
        if (id && root) void openDirect(root, id);
      };
      const current = editorRef.current;
      if (to === from || !current || (!dirty(current) && !current.busy)) {apply(); return;}
      // Return to the entry the user left until they choose; the same history move then leaves if confirmed.
      travel(from - to); index.current = from;
      if (current.busy) {setMessage('Wait for the current operation before navigating.'); return;}
      setLeave(() => () => {travel(to - from); index.current = to; apply();});
    };
    window.addEventListener('beforeunload', beforeUnload); window.addEventListener('keydown', shortcut); window.addEventListener('popstate', back);
    return () => {window.removeEventListener('beforeunload', beforeUnload); window.removeEventListener('keydown', shortcut); window.removeEventListener('popstate', back);};
  }, [root]);
  useEffect(() => {if (dialog) {setDialogError(''); setInput(dialog.input || ''); dialogRef.current?.showModal(); cancelRef.current?.focus();} else dialogRef.current?.close();}, [dialog]);
  useEffect(() => {if (leave) leaveRef.current?.showModal(); else leaveRef.current?.close();}, [leave]);
  useEffect(() => {
    if (editor && focusTitle.current) {focusTitle.current = false; titleRef.current?.focus();}
  }, [editor]);
  useEffect(() => {if (loadError) errorRef.current?.focus();}, [loadError]);

  function guard(action: () => void) {
    if (editorRef.current?.busy) {setMessage('Wait for the current operation before navigating.'); return;}
    if (editorRef.current && dirty(editorRef.current)) setLeave(() => action); else action();
  }
  function changeView(v: View) {guard(() => {setView(v); viewRef.current = v; setEditor(undefined); setLoadError(''); ++loadingEpoch.current; route(viewPath(v)); void loadList(v);});}
  function newNote() {guard(() => {++loadingEpoch.current; setLoadError(''); setEditor(emptyEditor(viewRef.current.kind === 'folder' ? viewRef.current.folder!.id : null)); route(viewPath(viewRef.current)); setTimeout(() => titleRef.current?.focus(), 0);});}
  async function save() {
    if (!root || !editorRef.current) return false;
    const wasNew = !editorRef.current.baseline;
    const result = await saveEditor(() => editorRef.current!, setEditor, follow(root, 'create-note'));
    const current = editorRef.current;
    if (current?.baseline) {if (wasNew) route('/notes/' + current.baseline.body.id, true); reloadList();}
    return result;
  }
  function edit(field: 'title' | 'content', value: string) {
    const e = editorRef.current!;
    setEditor({...e, draft: {...e.draft, [field]: value}, generation: e.generation + 1,
      error: e.pending || e.conflict || e.missing ? e.error : ''});
  }
  function ask(d: Dialog) {setDialog(d);}
  function createFolder() {
    const key = crypto.randomUUID(); let snapshot: string | undefined; const started = Date.now();
    ask({title: 'New folder', message: 'Choose a unique name for a flat folder.', input: '', label: 'Create folder', action: async () => {
      if (Date.now() - started >= 86400000) throw new Error('Retry window expired. Inspect the folders before starting again.');
      const typed = (document.getElementById('dialog-input') as HTMLInputElement).value;
      if (!snapshot && !typed.trim()) throw new Error('Enter a folder name.');
      snapshot ??= typed;
      try {
        const result = await request<Folder>(follow(root!, 'create-folder'), {name: snapshot}, {'Idempotency-Key': key});
        const current = await request<Folder>(follow(result.body, 'self', result.url));
        await loadFolders(); setDialog(undefined); changeView({kind: 'folder', folder: current.body});
      } catch (e) {if (!(e as ApiError).uncertain) snapshot = undefined; throw e;}
    }});
  }
  async function manageFolder(folder: Folder, remove = false) {
    try {
      const current = await request<Folder>(follow(folder, 'self'));
      let uncertain = false;
      ask({title: remove ? 'Delete empty folder' : 'Rename folder', message: remove ? `Remove “${folder.name}”? Notes must be moved out first.` : 'Folder names are unique, ignoring case.',
        input: remove ? undefined : folder.name, label: remove ? 'Delete folder' : 'Rename folder', action: async () => {
          if (uncertain) {await loadFolders(); setDialog(undefined); setMessage('Folder list refreshed. Review it before another change.'); return;}
          if (!remove && !(document.getElementById('dialog-input') as HTMLInputElement).value.trim()) throw new Error('Enter a folder name.');
          try {
            await request(follow(current.body, remove ? 'delete' : 'edit'), remove ? undefined : {name: (document.getElementById('dialog-input') as HTMLInputElement).value}, {'If-Match': current.etag});
            const list = await loadFolders();
            setDialog(undefined);
            // Only removal leaves the folder being viewed; a rename stays on it under its new name.
            if (viewRef.current.folder?.id === folder.id) {
              if (remove) changeView({kind: 'all'});
              else {
                const renamed = list?.find(f => f.id === folder.id) ?? {...folder, name: (document.getElementById('dialog-input') as HTMLInputElement).value.trim()};
                setView({kind: 'folder', folder: renamed}); viewRef.current = {kind: 'folder', folder: renamed};
              }
            }
          } catch (e) {uncertain = (e as ApiError).uncertain || (e as ApiError).status === 412; if (uncertain) throw new Error('Outcome requires review. Activate again to refresh folders without repeating the write.'); throw e;}
        }});
    } catch (e) {setMessage((e as Error).message);}
  }
  function moveNote(target: string | null) {
    const e = editorRef.current!;
    if (!e.baseline || e.busy || e.pending || e.conflict) return;
    ask({title: 'Move note', message: `Move “${e.baseline.body.title}” to ${folders.find(f => f.id === target)?.name || 'Unfiled'}? Unsaved text stays in this editor.`, label: 'Move note', action: async () => {
      setEditor({...editorRef.current!, busy: true});
      try {
        const result = note(await request<Note>(follow(e.baseline!.body, 'move'), {folderId: target}, {'If-Match': e.baseline!.etag}));
        setEditor({...editorRef.current!, baseline: result, folderId: result.body.folderId, busy: false});
        setDialog(undefined); reloadList();
      } catch (error) {
        setDialog(undefined);
        try {
          const remote = note(await request<Note>(follow(e.baseline!.body, 'self')));
          const stale = (error as ApiError).status === 412;
          setEditor({...editorRef.current!, busy: false, conflict: remote, error: stale ? 'Move rejected: the note changed elsewhere. Review the saved version before moving again.' : 'Move was not confirmed. Review current saved state before another write.'});
        } catch (readError) {setEditor({...editorRef.current!, busy: false, missing: (readError as ApiError).status === 404, error: (error as Error).message});}
      }
    }});
  }
  function deleteNote() {
    const e = editorRef.current!;
    if (!e.baseline || e.busy || e.pending || e.conflict) return;
    ask({title: `Delete “${e.baseline.body.title}”?`, message: `This permanently deletes ${e.baseline.body.id} in ${folders.find(f => f.id === e.folderId)?.name || 'Unfiled'}. There is no trash, undo, or restore. Links to this note in other notes will break; they are not repaired automatically. ${dirty(e) ? 'Unsaved edits will be discarded.' : ''}`, label: 'Delete permanently', action: async () => {
      setEditor({...editorRef.current!, busy: true});
      let notice = 'Note deleted';
      try {
        await request(follow(e.baseline!.body, 'delete'), undefined, {'If-Match': e.baseline!.etag});
      } catch (error) {
        // The note was already gone: the stale request is harmless and is reported as such, never as a fresh deletion.
        if ((error as ApiError).status === 404) notice = 'Note no longer available.';
        else {
          try {
            const remote = note(await request<Note>(follow(e.baseline!.body, 'self')));
            if ((error as ApiError).status === 412) {
              // A stale delete never removes newer content: show the saved version for review.
              setEditor({...editorRef.current!, busy: false, conflict: remote, error: 'Delete rejected: the note changed elsewhere. Review the saved version before deleting again.'});
            } else {
              // Not confirmed and still present: adopt the current revision so a renewed, explicit confirmation targets it.
              setEditor({...editorRef.current!, busy: false, baseline: remote, error: 'Deletion was not confirmed. The note is still present; confirm deletion again to delete it.'});
            }
            setDialog(undefined); return;
          } catch (readError) {
            if ((readError as ApiError).status !== 404) {setEditor({...editorRef.current!, busy: false, error: 'Delete outcome unknown. Read the current note before another operation.'}); setDialog(undefined); return;}
          }
        }
      }
      // Return to the list the note was opened from; replace the deleted note's entry so Back cannot reopen it.
      setDialog(undefined); setEditor(undefined); setMessage(notice); route(viewPath(viewRef.current), true); reloadList(e.baseline!.body.id);
    }});
  }
  const label = view.kind === 'folder' ? view.folder!.name : view.kind === 'unfiled' ? 'Unfiled' : view.kind === 'search' ? `Search: ${view.query}` : 'All notes';
  const state = editor ? editor.busy ? 'Saving…' : editor.pending ? 'Save outcome unknown' : editor.conflict ? 'Conflict — note changed elsewhere' : editor.missing ? 'Note unavailable — edits remain in this tab' : editor.error ? 'Save failed — edits remain in this tab' : !editor.baseline ? 'New draft — not saved' : dirty(editor) ? editor.changedAfterSave ? 'Changes not saved' : 'Unsaved changes' : `Saved at ${new Date(editor.baseline.body.updatedAt).toLocaleTimeString()}` : '';
  return <div className="app">
    <aside className="sidebar"><a className="brand" href="/" onClick={e => {e.preventDefault(); changeView({kind: 'all'});}}>⌁ <span>PaperClip</span></a><p className="eyebrow">A little space for your thoughts</p>
      <button className="primary new" onClick={newNote} disabled={!root}>＋ New note</button>
      <nav aria-label="Collections"><button aria-current={view.kind === 'all' ? 'page' : undefined} disabled={!root} onClick={() => changeView({kind: 'all'})}>All notes</button><button aria-current={view.kind === 'unfiled' ? 'page' : undefined} disabled={!root} onClick={() => changeView({kind: 'unfiled'})}>Unfiled</button>
      <div className="section-label"><span>Folders</span><button aria-label="New folder" disabled={!root} onClick={createFolder}>＋</button></div>
      {folderError && <p role="alert">Could not load folders. <button onClick={() => void loadFolders()}>Retry folders</button></p>}
      {folders.map(f => <div className="folder-row" key={f.id}><button aria-current={view.folder?.id === f.id ? 'page' : undefined} disabled={!root} onClick={() => changeView({kind: 'folder', folder: f})}>{f.name}</button><button aria-label={`Rename ${f.name}`} disabled={!root} onClick={() => void manageFolder(f)}>✎</button><button aria-label={`Delete ${f.name}`} disabled={!root} onClick={() => void manageFolder(f, true)}>×</button></div>)}</nav>
      <p className="sidebar-foot">Your notes, on your server.<br/>Save explicitly. Make room to think.</p>
    </aside>
    <main><header><div><p className="eyebrow">YOUR NOTEBOOK</p><h1>{label}</h1></div><form className="search" onSubmit={e => {e.preventDefault(); changeView({kind: query.trim() ? 'search' : 'all', query: query.trim()});}}><label htmlFor="search">Search all notes</label><div><input id="search" value={query} onChange={e => setQuery(e.target.value)} placeholder="Find a thought…" disabled={!root}/><button type="submit" disabled={!root}>Search</button>{view.kind === 'search' && <><button type="button" onClick={() => {const box = document.getElementById('search') as HTMLInputElement; box.focus(); box.select();}}>Edit search</button><button type="button" onClick={() => {setQuery(''); changeView({kind: 'all'});}}>Clear search</button></>}</div></form></header>
      {message && <p role="status" className="notice">{message} <button onClick={() => setMessage('')} aria-label="Dismiss message">×</button></p>}
      <div className={`workspace ${editor || loadingNote || loadError ? 'with-editor' : ''}`}><section className="collection" aria-label="Note list">
        <div className="list-heading"><span role="status">{listBusy ? 'Loading…' : `${page?.items.length ?? '—'} notes`}</span><button onClick={() => root ? void loadList() : void boot()} disabled={listBusy}>Refresh</button></div>
        {listError ? <div role="alert"><h2>Could not load notes</h2><p>{listError}</p><button onClick={() => root && !retryBoot.current ? void loadList() : void boot()}>Retry</button><button onClick={() => changeView({kind: 'all'})}>All notes</button></div> : !listBusy && page?.items.length === 0 ? <div className="empty"><div className="paper-icon">≡</div><h2>{view.kind === 'search' ? `No notes match “${view.query}”` : view.kind === 'folder' ? 'No notes in this folder' : 'No notes yet'}</h2><p>A blank page is a good place to begin.</p><button onClick={newNote}>Create note</button></div> : null}
        {page?.items.map(n => <button className={`note-card ${editor?.baseline?.body.id === n.id ? 'selected' : ''}`} data-id={n.id} aria-current={editor?.baseline?.body.id === n.id ? 'true' : undefined} key={n.id} onClick={() => guard(() => void openNote(follow(n, 'self')))}><strong>{n.title}</strong>{n.excerpt && <p>{n.excerpt}</p>}<small>{folders.find(f => f.id === n.folderId)?.name || 'Unfiled'} · {new Date(n.updatedAt).toLocaleString(undefined, {dateStyle: 'medium', timeStyle: 'short'})}</small></button>)}
        {page?.links.some(l => l.rel === 'next') && <button disabled={listBusy} onClick={() => void loadList(view, root, follow(page, 'next'))}>Load more</button>}
      </section>
      {(editor || loadingNote || loadError) && <section className="editor" aria-label="Editor">
        <button className="back" onClick={() => guard(() => {setEditor(undefined); setLoadError(''); route(viewPath(viewRef.current)); reloadList();})}>← Back to {view.kind === 'search' ? 'results' : 'list'}</button>
        {loadingNote && <p role="status">Loading note…</p>}{loadError && <div role="alert" tabIndex={-1} ref={errorRef}><h2>{loadError}</h2><button onClick={() => retryLoad?.()}>Retry opening note</button></div>}
        {editor && <><div className="editor-actions"><span role="status" aria-live="polite">{state}</span><button className="primary" disabled={editor.busy || !!editor.conflict || editor.missing} onClick={() => void save()}>{editor.pending ? 'Retry / reconcile' : editor.error && !editor.conflict && !editor.missing ? 'Retry save' : 'Save'}</button></div>
          {editor.error && <p role="alert" className="error">{editor.error}</p>}
          {editor.conflict && <div className="conflict"><h2>Saved version — review before writing</h2><strong>{editor.conflict.body.title}</strong><pre>{editor.conflict.body.content}</pre><button onClick={() => setMessage('Your local version is still editable below. Review the saved version before saving.')}>Keep editing</button><button onClick={() => ask({title: 'Use saved version?', message: 'This discards the local edits shown below.', label: 'Use saved version', action: async () => {setEditor(loaded(editor.conflict!)); setDialog(undefined);}})}>Use saved version</button><button onClick={() => {const current = editorRef.current!; setEditor({...current, baseline: current.conflict, folderId: current.conflict!.body.folderId, conflict: undefined, pending: undefined, error: ''}); setMessage('Reviewed revision selected. Edit your version below, then explicitly Save.');}}>Review and save my version</button></div>}
          {editor.missing && <button onClick={() => {const current = editorRef.current!; setEditor({...emptyEditor(), draft: current.draft, generation: current.generation + 1}); route(viewPath(viewRef.current));}}>Create explicitly as a new note</button>}
          <label className="title-label" htmlFor="title">Title</label><input ref={titleRef} id="title" className="note-title" value={editor.draft.title} placeholder="Untitled note" onChange={e => edit('title', e.target.value)}/>
          <div className="location"><label htmlFor="folder">Location</label><select id="folder" value={editor.folderId || ''} disabled={!editor.baseline || editor.busy || !!editor.pending || !!editor.conflict} onChange={e => moveNote(e.target.value || null)}><option value="">Unfiled</option>{folders.map(f => <option key={f.id} value={f.id}>{f.name}</option>)}</select><span>Ctrl / ⌘ S to save</span></div>
          <div className="tabs"><button aria-pressed={tab === 'edit'} onClick={() => setTab('edit')}>Edit</button><button aria-pressed={tab === 'preview'} onClick={() => setTab('preview')}>Preview</button></div>
          <div className={`writing tab-${tab}`}><div className="source"><label htmlFor="content">Markdown</label><textarea id="content" spellCheck value={editor.draft.content} onChange={e => edit('content', e.target.value)} placeholder="Start writing here…"/></div><div className="preview"><h2>Preview</h2><Preview content={editor.draft.content}/></div></div>
          <footer><span>{new TextEncoder().encode(editor.draft.content).length.toLocaleString()} bytes · Markdown</span>{editor.baseline && <button className="danger" disabled={editor.busy || !!editor.pending || !!editor.conflict} onClick={deleteNote}>Delete note</button>}</footer>
        </>}
      </section>}
      </div>
    </main>
    <dialog ref={dialogRef} onCancel={e => {if (dialogBusy) e.preventDefault(); else setDialog(undefined);}} aria-labelledby="dialog-title">
      <h2 id="dialog-title">{dialog?.title}</h2><p>{dialog?.message}</p>{dialog?.input !== undefined && <><label htmlFor="dialog-input">Folder name</label><input id="dialog-input" value={input} onChange={e => setInput(e.target.value)} disabled={dialogBusy}/></>}
      {dialogError && <p role="alert">{dialogError}</p>}<div className="dialog-actions"><button ref={cancelRef} disabled={dialogBusy} onClick={() => setDialog(undefined)}>Cancel</button><button className="primary" disabled={dialogBusy} onClick={async () => {setDialogBusy(true); setDialogError(''); try {await dialog?.action();} catch (e) {setDialogError((e as Error).message);} finally {setDialogBusy(false);}}}>{dialogBusy ? 'Working…' : dialog?.label}</button></div>
    </dialog>
    <dialog ref={leaveRef} onCancel={() => setLeave(undefined)} aria-labelledby="leave-title"><h2 id="leave-title">Leave this note?</h2><p>Your edits are only in this tab. An unresolved save may already have reached the server; discarding cannot undo it.</p><div className="dialog-actions"><button autoFocus onClick={() => setLeave(undefined)}>Stay</button><button onClick={() => {const action = leave; setLeave(undefined); action?.();}}>Discard and leave</button><button className="primary" disabled={editor?.busy} onClick={async () => {if (await save()) {const action = leave; setLeave(undefined); action?.();}}}>Save and leave</button></div></dialog>
  </div>;
}
createRoot(document.getElementById('root')!).render(<App/>);
