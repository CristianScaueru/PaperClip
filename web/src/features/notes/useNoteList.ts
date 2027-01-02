import {useRef, useState} from 'react';
import {follow, request, type Link, type Page, type Resource, type Summary} from '../../api';
import {viewLink, type View} from './view';

// List loading. The epoch counter drops responses from superseded loads, so a slow older reply never overwrites a newer list.
export function useNoteList(root: Resource | undefined, viewRef: {current: View}) {
  const [page, setPage] = useState<Page<Summary>>();
  const [listError, setListError] = useState('');
  const [listBusy, setListBusy] = useState(false);
  const listEpoch = useRef(0);
  // The rendered list, so reloads can keep the position the user had reached through Load more.
  const pageRef = useRef<Page<Summary>>(undefined); pageRef.current = page;
  // True when the last list failure came from the entry/folder check, so Retry must re-run boot rather than reload a list.
  const retryBoot = useRef(false);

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
  return {page, setPage, listError, setListError, listBusy, retryBoot, loadList, reloadList, loadedCount};
}
