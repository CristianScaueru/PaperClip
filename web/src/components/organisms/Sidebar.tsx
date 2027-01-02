import type {ReactNode} from 'react';
import {Button} from '../atoms/Button';

export function Sidebar({ready, allCurrent, unfiledCurrent, onHome, onNewNote, onAll, onUnfiled, children}: {
  ready: boolean; allCurrent: boolean; unfiledCurrent: boolean; onHome: () => void; onNewNote: () => void;
  onAll: () => void; onUnfiled: () => void; children: ReactNode;
}) {
  return <aside className="sidebar"><a className="brand" href="/" onClick={e => {e.preventDefault(); onHome();}}>⌁ <span>PaperClip</span></a><p className="eyebrow">A little space for your thoughts</p>
    <Button className="primary new" onClick={onNewNote} disabled={!ready}>＋ New note</Button>
    <nav aria-label="Collections"><Button aria-current={allCurrent ? 'page' : undefined} disabled={!ready} onClick={onAll}>All notes</Button><Button aria-current={unfiledCurrent ? 'page' : undefined} disabled={!ready} onClick={onUnfiled}>Unfiled</Button>
      {children}</nav>
    <p className="sidebar-foot">Your notes, on your server.<br/>Save explicitly. Make room to think.</p>
  </aside>;
}
