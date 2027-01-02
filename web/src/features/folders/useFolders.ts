import {useRef, useState} from 'react';
import {allPages, follow, type Folder, type Resource} from '../../api';

export function useFolders(root: Resource | undefined) {
  const [folders, setFolders] = useState<Folder[]>([]);
  const foldersRef = useRef<Folder[]>([]); foldersRef.current = folders;
  const [folderError, setFolderError] = useState('');
  async function loadFolders(r = root): Promise<Folder[] | undefined> {
    if (!r) return undefined;
    try {const list = await allPages<Folder>(follow(r, 'folders')); setFolders(list); setFolderError(''); return list;}
    catch (e) {setFolderError((e as Error).message); return undefined;}
  }
  return {folders, foldersRef, folderError, loadFolders};
}
