import {useEffect, useState} from 'react';
import {ApiError, allPages, entry, follow, note, request, type Folder, type Link, type Note, type Resource, type Summary} from './api';
import {dirty, emptyEditor, loaded, saveEditor} from './editor';
import {useView} from './features/notes/useView';
import {useNoteList} from './features/notes/useNoteList';
import {NoteList} from './features/notes/NoteList';
import {viewFromUrl, viewPath, type View} from './features/notes/view';
import {useFolders} from './features/folders/useFolders';
import {FolderSection} from './features/folders/FolderSection';
import {useEditorState} from './features/editor/useEditorState';
import {EditorPanel} from './features/editor/EditorPanel';
import {editorStatus} from './features/editor/editorStatus';
import {useDialogs} from './features/dialogs/useDialogs';
import {ConfirmDialog} from './features/dialogs/ConfirmDialog';
import {LeaveDialog} from './features/dialogs/LeaveDialog';
import {useHistoryNavigation} from './features/navigation/useHistoryNavigation';
import {Sidebar} from './components/organisms/Sidebar';
import {SearchForm} from './components/molecules/SearchForm';
import {Notice} from './components/atoms/Notice';

// Thin composition: hooks own state and refs, components render props, and this file holds the handlers that cross them.
export function App() {
  const [root, setRoot] = useState<Resource>();
  const [query, setQuery] = useState('');
  const [message, setMessage] = useState('');
  const {view, setView, viewRef} = useView();
  const {folders, foldersRef, folderError, loadFolders} = useFolders(root);
  const {page, setPage, listError, setListError, listBusy, retryBoot, loadList, reloadList, loadedCount} = useNoteList(root, viewRef);
  const {editor, editorRef, setEditor, loadingNote, setLoadingNote, loadError, setLoadError, retryLoad, setRetryLoad,
    tab, setTab, loadingEpoch, titleRef, focusTitle, errorRef} = useEditorState();
  const {dialog, setDialog, dialogBusy, dialogError, input, setInput, dialogRef, cancelRef, leave, setLeave, leaveRef, ask, run} = useDialogs();
  const {index, route} = useHistoryNavigation({root, viewRef, setView, setQuery, editorRef, setEditor, foldersRef, loadingEpoch,
    setLoadError, loadedCount, loadList, openDirect, save, setMessage, setLeave});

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
  function askUseSaved() {
    ask({title: 'Use saved version?', message: 'This discards the local edits shown below.', label: 'Use saved version', action: async () => {setEditor(loaded(editor!.conflict!)); setDialog(undefined);}});
  }
  function reviewSaved() {
    const current = editorRef.current!;
    setEditor({...current, baseline: current.conflict, folderId: current.conflict!.body.folderId, conflict: undefined, pending: undefined, error: ''});
    setMessage('Reviewed revision selected. Edit your version below, then explicitly Save.');
  }
  function createMissing() {
    const current = editorRef.current!;
    setEditor({...emptyEditor(), draft: current.draft, generation: current.generation + 1}); route(viewPath(viewRef.current));
  }
  function discardAndLeave() {const action = leave; setLeave(undefined); action?.();}
  async function saveAndLeave() {if (await save()) {const action = leave; setLeave(undefined); action?.();}}

  const label = view.kind === 'folder' ? view.folder!.name : view.kind === 'unfiled' ? 'Unfiled' : view.kind === 'search' ? `Search: ${view.query}` : 'All notes';
  const status = editorStatus(editor);
  return <div className="app">
    <Sidebar ready={!!root} allCurrent={view.kind === 'all'} unfiledCurrent={view.kind === 'unfiled'} onHome={() => changeView({kind: 'all'})}
      onNewNote={newNote} onAll={() => changeView({kind: 'all'})} onUnfiled={() => changeView({kind: 'unfiled'})}>
      <FolderSection ready={!!root} folders={folders} folderError={folderError} currentId={view.folder?.id}
        onCreate={createFolder} onRetry={() => void loadFolders()} onOpen={f => changeView({kind: 'folder', folder: f})}
        onRename={f => void manageFolder(f)} onDelete={f => void manageFolder(f, true)}/>
    </Sidebar>
    <main><header><div><p className="eyebrow">YOUR NOTEBOOK</p><h1>{label}</h1></div>
      <SearchForm query={query} ready={!!root} showTools={view.kind === 'search'} onQueryChange={setQuery}
        onSubmit={e => {e.preventDefault(); changeView({kind: query.trim() ? 'search' : 'all', query: query.trim()});}}
        onClear={() => {setQuery(''); changeView({kind: 'all'});}}/></header>
      {message && <Notice message={message} onDismiss={() => setMessage('')}/>}
      <div className={`workspace ${editor || loadingNote || loadError ? 'with-editor' : ''}`}>
        <NoteList view={view} page={page} folders={folders} listBusy={listBusy} listError={listError} selectedId={editor?.baseline?.body.id}
          onRefresh={() => root ? void loadList() : void boot()} onRetry={() => root && !retryBoot.current ? void loadList() : void boot()}
          onAll={() => changeView({kind: 'all'})} onNewNote={newNote} onOpen={n => guard(() => void openNote(follow(n, 'self')))}
          onLoadMore={() => void loadList(view, root, follow(page!, 'next'))}/>
        {(editor || loadingNote || loadError) && <EditorPanel status={status} backLabel={view.kind === 'search' ? 'results' : 'list'}
          onBack={() => guard(() => {setEditor(undefined); setLoadError(''); route(viewPath(viewRef.current)); reloadList();})}
          loadingNote={loadingNote} loadError={loadError} errorRef={errorRef} onRetryLoad={() => retryLoad?.()}
          editor={editor} folders={folders} tab={tab} onTab={setTab} titleRef={titleRef}
          onTitle={value => edit('title', value)} onContent={value => edit('content', value)} onMove={moveNote}
          onSave={() => void save()} onDelete={deleteNote} onCreateMissing={createMissing}
          onKeepEditing={() => setMessage('Your local version is still editable below. Review the saved version before saving.')}
          onUseSaved={askUseSaved} onReviewSave={reviewSaved}/>}
      </div>
    </main>
    <ConfirmDialog dialog={dialog} dialogRef={dialogRef} cancelRef={cancelRef} busy={dialogBusy} error={dialogError} input={input}
      onInput={setInput} onCancelRequest={e => {if (dialogBusy) e.preventDefault(); else setDialog(undefined);}}
      onCancel={() => setDialog(undefined)} onRun={() => void run()}/>
    <LeaveDialog dialogRef={leaveRef} saveDisabled={!!editor?.busy} onStay={() => setLeave(undefined)} onDiscard={discardAndLeave}
      onSaveAndLeave={() => void saveAndLeave()}/>
  </div>;
}
