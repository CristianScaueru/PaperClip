import {useRef, useState, type KeyboardEvent} from 'react';
import type {MarkdownAction} from '../../markdownActions';
import {Button} from '../../components/atoms/Button';
import {Dialog} from '../../components/atoms/Dialog';
import {ariaKeyShortcut, isMacPlatform, markdownToolbar, shortcutLabel} from '../../markdownShortcuts';

// Formatting toolbar above the Markdown source (feature 7B). One tab stop: Left/Right, Home and End
// move between the buttons (WAI-ARIA toolbar pattern). Every button has a name, a tooltip and,
// where a keyboard shortcut exists, an aria-keyshortcuts value.
// WCAG 2.5.3 (label in name): the visible glyph must be part of the accessible name. These four buttons show
// "1. List", "H1", "H2" and "H3" but were named by the label alone. The glyph now leads the name, comma-separated.
// Parenthetical text does not count toward the match, so the glyph cannot go inside brackets.
const spokenName: Partial<Record<MarkdownAction, string>> = {
  numberedList: '1. List, numbered list',
  heading1: 'H1, Heading 1',
  heading2: 'H2, Heading 2',
  heading3: 'H3, Heading 3',
};

export function MarkdownToolbar({onAction}: {onAction: (action: MarkdownAction) => void}) {
  const mac = isMacPlatform();
  const [active, setActive] = useState(0);
  const buttons = useRef<(HTMLButtonElement | null)[]>([]);
  const helpButton = useRef<HTMLButtonElement>(null);
  const helpDialog = useRef<HTMLDialogElement>(null);
  const count = markdownToolbar.length + 1; // the shortcut help button is the last item

  function focusItem(index: number) {
    const next = (index + count) % count;
    setActive(next);
    (next === count - 1 ? helpButton.current : buttons.current[next])?.focus();
  }

  function onKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    const index = [...buttons.current, helpButton.current].indexOf(document.activeElement as HTMLButtonElement);
    if (index < 0) return;
    const moves: Record<string, number> = {ArrowRight: index + 1, ArrowLeft: index - 1, Home: 0, End: count - 1};
    if (!(event.key in moves)) return;
    event.preventDefault();
    focusItem(moves[event.key]);
  }

  return <>
    <div role="toolbar" aria-label="Markdown formatting" className="markdown-toolbar" onKeyDown={onKeyDown}>
      {markdownToolbar.map((item, index) => {
        const shortcut = item.key && shortcutLabel(item.key, mac);
        return <Button key={item.action} ref={el => {buttons.current[index] = el;}} tabIndex={index === active ? 0 : -1}
          aria-label={spokenName[item.action] ?? item.label} aria-keyshortcuts={item.key ? ariaKeyShortcut(item.key, mac) : undefined}
          title={shortcut ? `${item.label} (${shortcut})` : item.label}
          onClick={() => onAction(item.action)}>{item.glyph}</Button>;
      })}
      <Button ref={helpButton} tabIndex={count - 1 === active ? 0 : -1} aria-label="Markdown shortcuts" title="Markdown shortcuts"
        onClick={() => {setActive(count - 1); helpDialog.current?.showModal();}}>?</Button>
    </div>
    <Dialog ref={helpDialog} labelledBy="markdown-shortcuts-title" className="shortcuts"
      onClose={() => helpButton.current?.focus()}>
      <h2 id="markdown-shortcuts-title">Markdown shortcuts</h2>
      <p>These work while the cursor is in the Markdown source. {mac ? 'Cmd' : 'Ctrl'}+S still saves the note.</p>
      <table>
        <thead><tr><th scope="col">Action</th><th scope="col">Shortcut</th></tr></thead>
        <tbody>
          {markdownToolbar.map(item => <tr key={item.action}><th scope="row">{item.label}</th>
            <td>{item.key ? <kbd>{shortcutLabel(item.key, mac)}</kbd> : 'Button only'}</td></tr>)}
        </tbody>
      </table>
      <div className="dialog-actions"><Button onClick={() => helpDialog.current?.close()}>Close</Button></div>
    </Dialog>
  </>;
}
