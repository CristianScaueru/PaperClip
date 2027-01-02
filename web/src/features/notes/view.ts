import {follow, type Folder, type Link, type Resource} from '../../api';

export type View = {kind: 'all' | 'unfiled' | 'folder' | 'search'; folder?: Folder; query?: string};

export function viewLink(v: View, r: Resource): Link {
  if (v.kind === 'folder') return follow(v.folder!, 'notes');
  if (v.kind === 'unfiled') return follow(r, 'unfiled');
  const l = follow(r, 'search');
  const u = new URL(l.href); if (v.query) u.searchParams.set('q', v.query);
  return {...l, href: u.href};
}
// Stable list URLs use query parameters on the root document, which the API server already serves.
export function viewPath(v: View) {
  if (v.kind === 'folder') return '/?folder=' + encodeURIComponent(v.folder!.id);
  if (v.kind === 'unfiled') return '/?list=unfiled';
  if (v.kind === 'search' && v.query) return '/?q=' + encodeURIComponent(v.query);
  return '/';
}
export function sameView(a: View, b: View) {return a.kind === b.kind && a.folder?.id === b.folder?.id && (a.query ?? '') === (b.query ?? '');}
// Resolves the list named by the URL. Folder URLs are checked against the loaded folder list.
export function viewFromUrl(folders?: Folder[]): {view: View} | {error: string} {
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
