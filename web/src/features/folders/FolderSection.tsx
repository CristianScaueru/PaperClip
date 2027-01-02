import type {Folder} from '../../api';
import {Button, IconButton} from '../../components/atoms/Button';

// Folder part of the sidebar: create, retry after a failed folder load, and one row per folder with rename and delete.
export function FolderSection({ready, folders, folderError, currentId, onCreate, onRetry, onOpen, onRename, onDelete}: {
  ready: boolean; folders: Folder[]; folderError: string; currentId?: string;
  onCreate: () => void; onRetry: () => void; onOpen: (folder: Folder) => void;
  onRename: (folder: Folder) => void; onDelete: (folder: Folder) => void;
}) {
  return <>
    <div className="section-label"><span>Folders</span><IconButton label="New folder" disabled={!ready} onClick={onCreate}>＋</IconButton></div>
    {folderError && <p role="alert">Could not load folders. <Button onClick={onRetry}>Retry folders</Button></p>}
    {folders.map(f => <div className="folder-row" key={f.id}><Button aria-current={currentId === f.id ? 'page' : undefined} disabled={!ready} onClick={() => onOpen(f)}>{f.name}</Button><IconButton label={`Rename ${f.name}`} disabled={!ready} onClick={() => onRename(f)}>✎</IconButton><IconButton label={`Delete ${f.name}`} disabled={!ready} onClick={() => onDelete(f)}>×</IconButton></div>)}
  </>;
}
