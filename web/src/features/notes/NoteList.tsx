import type {Folder, Page, Summary} from '../../api';
import {Button} from '../../components/atoms/Button';
import {StatusText} from '../../components/atoms/StatusText';
import type {View} from './view';

function NoteCard({note, folders, selected, onOpen}: {note: Summary; folders: Folder[]; selected: boolean; onOpen: (note: Summary) => void}) {
  return <Button className={`note-card ${selected ? 'selected' : ''}`} data-id={note.id} aria-current={selected ? 'true' : undefined} onClick={() => onOpen(note)}><strong>{note.title}</strong>{note.excerpt && <p>{note.excerpt}</p>}<small>{folders.find(f => f.id === note.folderId)?.name || 'Unfiled'} · {new Date(note.updatedAt).toLocaleString(undefined, {dateStyle: 'medium', timeStyle: 'short'})}</small></Button>;
}

export function NoteList({view, page, folders, listBusy, listError, selectedId, onRefresh, onRetry, onAll, onNewNote, onOpen, onLoadMore}: {
  view: View; page?: Page<Summary>; folders: Folder[]; listBusy: boolean; listError: string; selectedId?: string;
  onRefresh: () => void; onRetry: () => void; onAll: () => void; onNewNote: () => void;
  onOpen: (note: Summary) => void; onLoadMore: () => void;
}) {
  return <section className="collection" aria-label="Note list">
    <div className="list-heading"><StatusText>{listBusy ? 'Loading…' : `${page?.items.length ?? '—'} notes`}</StatusText><Button onClick={onRefresh} disabled={listBusy}>Refresh</Button></div>
    {listError ? <div role="alert"><h2>Could not load notes</h2><p>{listError}</p><Button onClick={onRetry}>Retry</Button><Button onClick={onAll}>All notes</Button></div> : !listBusy && page?.items.length === 0 ? <div className="empty"><div className="paper-icon">≡</div><h2>{view.kind === 'search' ? `No notes match “${view.query}”` : view.kind === 'folder' ? 'No notes in this folder' : 'No notes yet'}</h2><p>A blank page is a good place to begin.</p><Button onClick={onNewNote}>Create note</Button></div> : null}
    {page?.items.map(n => <NoteCard key={n.id} note={n} folders={folders} selected={selectedId === n.id} onOpen={onOpen}/>)}
    {page?.links.some(l => l.rel === 'next') && <Button disabled={listBusy} onClick={onLoadMore}>Load more</Button>}
  </section>;
}
