// Toolbar catalogue and keyboard shortcuts for the Markdown source (feature 7B).
//
// One list drives the toolbar, the tooltips, the aria-keyshortcuts attribute and the help dialog,
// so they cannot disagree. Shortcuts are matched on the physical key (event.code), never on the
// typed character, so they do not change with the keyboard layout's symbols. Ctrl+Alt is never
// used: on keyboards with AltGr it types characters (criterion 10), so a shortcut with altKey is ignored.

import type {MarkdownAction} from './markdownActions';

export type ShortcutKey = {code: string; shift?: boolean};
export type ToolbarItem = {action: MarkdownAction; label: string; glyph: string; key?: ShortcutKey};

// Order is the order in the toolbar. Items without a key are buttons only.
export const markdownToolbar: readonly ToolbarItem[] = [
  {action: 'bold', label: 'Bold', glyph: 'B', key: {code: 'KeyB'}},
  {action: 'italic', label: 'Italic', glyph: 'I', key: {code: 'KeyI'}},
  {action: 'strikethrough', label: 'Strikethrough', glyph: 'S', key: {code: 'KeyX', shift: true}},
  {action: 'inlineCode', label: 'Inline code', glyph: 'Code', key: {code: 'KeyE'}},
  {action: 'link', label: 'Link', glyph: 'Link', key: {code: 'KeyK'}},
  {action: 'quote', label: 'Quote', glyph: 'Quote', key: {code: 'Period', shift: true}},
  {action: 'bulletList', label: 'Bulleted list', glyph: '• List', key: {code: 'Digit8', shift: true}},
  {action: 'numberedList', label: 'Numbered list', glyph: '1. List', key: {code: 'Digit7', shift: true}},
  {action: 'taskList', label: 'Task list', glyph: 'Task', key: {code: 'KeyL', shift: true}},
  {action: 'heading1', label: 'Heading 1', glyph: 'H1'},
  {action: 'heading2', label: 'Heading 2', glyph: 'H2'},
  {action: 'heading3', label: 'Heading 3', glyph: 'H3'},
  {action: 'codeBlock', label: 'Code block', glyph: 'Code block'},
  {action: 'table', label: 'Table', glyph: 'Table'},
  {action: 'horizontalRule', label: 'Horizontal rule', glyph: 'Rule'},
  {action: 'indent', label: 'Indent list item', glyph: 'Indent', key: {code: 'BracketRight'}},
  {action: 'outdent', label: 'Outdent list item', glyph: 'Outdent', key: {code: 'BracketLeft'}},
];

export type KeyEventLike = {code: string; ctrlKey: boolean; metaKey: boolean; altKey: boolean; shiftKey: boolean};

// The platform's formatting modifier: Cmd on macOS, Ctrl elsewhere. The other one must not be held.
export function isMacPlatform(): boolean {
  if (typeof navigator === 'undefined') return false;
  return /Mac|iPhone|iPad|iPod/.test(navigator.platform || navigator.userAgent);
}

export function shortcutAction(event: KeyEventLike, isMac: boolean): MarkdownAction | undefined {
  if (event.altKey) return undefined;
  const primary = isMac ? event.metaKey && !event.ctrlKey : event.ctrlKey && !event.metaKey;
  if (!primary) return undefined;
  return markdownToolbar.find(item => item.key && item.key.code === event.code && !!item.key.shift === event.shiftKey)?.action;
}

const PUNCTUATION: Record<string, string> = {Period: '.', BracketLeft: '[', BracketRight: ']'};

// The key as a character: KeyB -> B, Digit8 -> 8, Period -> .
function keyCharacter({code}: ShortcutKey): string {
  if (code.startsWith('Key')) return code.slice(3);
  if (code.startsWith('Digit')) return code.slice(5);
  return PUNCTUATION[code] ?? code;
}

// Label shown to people: "Cmd+Shift+8" on macOS, "Ctrl+Shift+8" elsewhere.
export function shortcutLabel(key: ShortcutKey, isMac: boolean): string {
  return `${isMac ? 'Cmd' : 'Ctrl'}+${key.shift ? 'Shift+' : ''}${keyCharacter(key)}`;
}

// Value for aria-keyshortcuts, in the WAI-ARIA notation.
export function ariaKeyShortcut(key: ShortcutKey, isMac: boolean): string {
  return `${isMac ? 'Meta' : 'Control'}+${key.shift ? 'Shift+' : ''}${keyCharacter(key)}`;
}
