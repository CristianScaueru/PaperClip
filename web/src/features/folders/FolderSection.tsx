import type {Folder} from '../../api';

// Folder part of the sidebar: create, retry after a failed folder load, and one row per folder with rename and delete.
export function FolderSection({ready, folders, folderError, currentId, onCreate, onRetry, onOpen, onRename, onDelete}: {
  ready: boolean; folders: Folder[]; folderError: string; currentId?: string;
  onCreate: () => void; onRetry: () => void; onOpen: (folder: Folder) => void;
  onRename: (folder: Folder) => void; onDelete: (folder: Folder) => void;
}) {
  return <>
    <div className="section-label"><span>Folders</span><button aria-label="New folder" disabled={!ready} onClick={onCreate}>＋</button></div>
    {folderError && <p role="alert">Could not load folders. <button onClick={onRetry}>Retry folders</button></p>}
    {folders.map(f => <div className="folder-row" key={f.id}><button aria-current={currentId === f.id ? 'page' : undefined} disabled={!ready} onClick={() => onOpen(f)}>{f.name}</button><button aria-label={`Rename ${f.name}`} disabled={!ready} onClick={() => onRename(f)}>✎</button><button aria-label={`Delete ${f.name}`} disabled={!ready} onClick={() => onDelete(f)}>×</button></div>)}
  </>;
}
