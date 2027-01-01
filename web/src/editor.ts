import {ApiError, follow, note, request, type Link, type Note, type Result} from './api';
export type Draft = {title: string; content: string};
type Pending = {link: Link; snapshot: Draft & {folderId?: string | null}; etag: string; key?: string; started: number; generation: number};
export type Editor = {draft: Draft; baseline?: Result<Note>; folderId: string | null; generation: number;
  busy: boolean; pending?: Pending; conflict?: Result<Note>; missing: boolean; error: string; changedAfterSave: boolean};
export const emptyEditor = (folderId: string | null = null): Editor => ({draft: {title: '', content: ''}, folderId, generation: 0, busy: false, missing: false, error: '', changedAfterSave: false});
export function loaded(result: Result<Note>): Editor {
  return {...emptyEditor(result.body.folderId), baseline: result, draft: {title: result.body.title, content: result.body.content}};
}
export function dirty(e: Editor) {
  return !!(e.pending || e.conflict || e.error || e.missing || (e.baseline ? e.draft.title !== e.baseline.body.title || e.draft.content !== e.baseline.body.content : e.draft.title || e.draft.content));
}
function canonical(draft: Draft) { return {title: draft.title.trim() || 'Untitled note', content: draft.content}; }
function equal(a: Draft, b: Draft) { return a.title === b.title && a.content === b.content; }
export function validateDraft(d: Draft) {
  if (/[\r\n\v\f\u0085\u2028\u2029]/u.test(d.title) || [...canonical(d).title].length > 200) throw new Error('Title: use one line and at most 200 Unicode characters.');
  if (new TextEncoder().encode(d.content).length > 1048576) throw new Error('Content: use at most 1 MiB of UTF-8 text.');
  if (new TextEncoder().encode(JSON.stringify(d)).length > 2097152) throw new Error('Encoded request exceeds 2 MiB.');
}
export async function saveEditor(get: () => Editor, set: (e: Editor) => void, create: Link): Promise<boolean> {
  let e = get();
  if (e.busy || e.conflict || e.missing) return false;
  if (e.baseline && !dirty(e)) return true;
  try { validateDraft(e.draft); } catch (err) { set({...e, error: (err as Error).message}); return false; }
  const operation: Pending = e.pending || {link: e.baseline ? follow(e.baseline.body, 'edit', e.baseline.url) : create,
    snapshot: {...e.draft, ...(e.baseline ? {} : {folderId: e.folderId})}, etag: e.baseline?.etag || '',
    key: e.baseline ? undefined : crypto.randomUUID(), started: Date.now(), generation: e.generation};
  set({...e, busy: true, error: ''});
  const acknowledge = (result: Result<Note>) => {
    const current = get();
    const unchanged = current.generation === operation.generation;
    set({...current, busy: false, pending: undefined, conflict: undefined, error: '', baseline: result,
      folderId: result.body.folderId, draft: unchanged ? {title: result.body.title, content: result.body.content} : current.draft,
      changedAfterSave: !unchanged});
  };
  try {
    let result: Result<Note>;
    if (e.pending && !operation.key) {
      result = note(await request<Note>(follow(e.baseline!.body, 'self', e.baseline!.url)));
      if (equal(result.body, canonical(operation.snapshot))) { acknowledge(result); return !dirty(get()); }
      set({...get(), busy: false, pending: undefined, conflict: result, error: 'Save outcome differs from the submitted snapshot. Review both versions.'});
      return false;
    }
    if (operation.key && Date.now() - operation.started >= 86400000) {
      set({...get(), busy: false, error: 'Create retry window expired. Copy your text, inspect All notes, then explicitly start a new draft. The original may already exist.'});
      return false;
    }
    result = note(await request<Note>(operation.link, operation.snapshot, operation.key ? {'Idempotency-Key': operation.key} : {'If-Match': operation.etag}));
    if (e.pending && operation.key) {
      // Replay can be old or describe a deleted resource. Read the Location the server returned, then compare.
      const location = result.location ? follow({links: [{rel: 'self', href: result.location, method: 'GET'}]}, 'self', result.url) : follow(result.body, 'self', result.url);
      result = note(await request<Note>(location));
      if (!equal(result.body, canonical(operation.snapshot))) {
        set({...get(), baseline: result, busy: false, pending: undefined, conflict: result, error: 'The created note changed since submission. Review the saved version.'});
        return false;
      }
    }
    acknowledge(result);
    return !dirty(get());
  } catch (error) {
    const err = error as ApiError;
    e = get();
    if (err.status === 412 && e.baseline) {
      try {
        const remote = note(await request<Note>(follow(e.baseline.body, 'self', e.baseline.url)));
        set({...get(), busy: false, pending: undefined, conflict: remote, error: 'Conflict — note changed elsewhere.'});
      } catch (readError) {
        set({...get(), busy: false, pending: operation, missing: (readError as ApiError).status === 404, error: 'Could not retrieve the saved version. Your edits remain here.'});
      }
    } else {
      set({...e, busy: false, missing: err.status === 404, pending: err.uncertain || e.pending ? operation : undefined,
        error: err.uncertain ? 'Save outcome unknown. Your edits remain in this tab. Retry reconciles the original operation.' : err.message});
    }
    return false;
  }
}
