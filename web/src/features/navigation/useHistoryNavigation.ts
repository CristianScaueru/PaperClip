import {useEffect, useRef, type Dispatch, type SetStateAction} from 'react';
import type {Folder, Link, Resource} from '../../api';
import {dirty, type Editor} from '../../editor';
import {sameView, type View} from '../notes/view';

type Ctx = {
  root: Resource | undefined;
  viewRef: {current: View};
  setView: Dispatch<SetStateAction<View>>;
  setQuery: Dispatch<SetStateAction<string>>;
  editorRef: {current: Editor | undefined};
  setEditor: (value: Editor | undefined) => void;
  foldersRef: {current: Folder[]};
  loadingEpoch: {current: number};
  setLoadError: Dispatch<SetStateAction<string>>;
  loadedCount: () => number;
  loadList: (v?: View, r?: Resource, next?: Link, keep?: number) => Promise<void>;
  openDirect: (r: Resource, id: string) => Promise<void>;
  save: () => Promise<boolean>;
  setMessage: Dispatch<SetStateAction<string>>;
  setLeave: Dispatch<SetStateAction<(() => void) | undefined>>;
};

// Route and history handling: pushState/replaceState, Back/Forward, unsaved-change guard and the save shortcut.
export function useHistoryNavigation(ctx: Ctx) {
  const {root, viewRef, setView, setQuery, editorRef, setEditor, foldersRef, loadingEpoch, setLoadError, loadedCount,
    loadList, openDirect, save, setMessage, setLeave} = ctx;
  const routeRef = useRef(location.pathname + location.search);
  // History position of the current entry; popstate events caused by our own restore/leave moves are skipped.
  const index = useRef<number>(typeof history.state?.i === 'number' ? history.state.i : 0);
  const skipPop = useRef(0);
  function route(path: string, replace = false) {
    if (replace) history.replaceState({view: viewRef.current, i: index.current}, '', path);
    else {index.current += 1; history.pushState({view: viewRef.current, i: index.current}, '', path);}
    routeRef.current = path;
  }
  // Move through browser history without treating the resulting popstate as a user navigation.
  function travel(delta: number) {skipPop.current += 1; history.go(delta);}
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
  return {index, route};
}
