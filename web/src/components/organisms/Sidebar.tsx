import type {ReactNode} from 'react';

export function Sidebar({ready, allCurrent, unfiledCurrent, onHome, onNewNote, onAll, onUnfiled, children}: {
  ready: boolean; allCurrent: boolean; unfiledCurrent: boolean; onHome: () => void; onNewNote: () => void;
  onAll: () => void; onUnfiled: () => void; children: ReactNode;
}) {
  return <aside className="sidebar"><a className="brand" href="/" onClick={e => {e.preventDefault(); onHome();}}>⌁ <span>PaperClip</span></a><p className="eyebrow">A little space for your thoughts</p>
    <button className="primary new" onClick={onNewNote} disabled={!ready}>＋ New note</button>
    <nav aria-label="Collections"><button aria-current={allCurrent ? 'page' : undefined} disabled={!ready} onClick={onAll}>All notes</button><button aria-current={unfiledCurrent ? 'page' : undefined} disabled={!ready} onClick={onUnfiled}>Unfiled</button>
      {children}</nav>
    <p className="sidebar-foot">Your notes, on your server.<br/>Save explicitly. Make room to think.</p>
  </aside>;
}
