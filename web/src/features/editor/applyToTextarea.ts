// Writes a Markdown action's result into the source textarea (feature 7B).
//
// Only the changed span is replaced, through document.execCommand('insertText'). The browser then
// records the change in the textarea's own undo stack, so Ctrl/Cmd+Z and redo work after an action
// (criterion 3). Setting textarea.value would clear that stack. The insertText call also fires an
// input event, so the draft updates exactly as for typing and no action ever saves (criterion 4).
// Where execCommand is unavailable the value is set directly; undo then starts from that point.
//
// The browser's undo restores the text but not the selection: Chromium leaves the caret at the edit point
// after undo and at the end of the reapplied text after redo (LOC-93, criterion 3). So each action records
// its text and selection before and after, and an input listener on the textarea puts the recorded
// selection back when an undo or redo lands on an action's text. Entries are matched by text, so typing
// between actions (which the browser may merge into one undo step) cannot shift them out of line.

import {markdownActions, type MarkdownAction} from '../../markdownActions';
import {changedSpan} from '../../sourceSpan';

const nativeValue = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value')!.set!;

type Step = {before: string; beforeSel: [number, number]; after: string; afterSel: [number, number]; undone: boolean};
const LIMIT = 100;
const steps = new WeakMap<HTMLTextAreaElement, Step[]>();

function restoreSelection(event: Event) {
  const area = event.target as HTMLTextAreaElement;
  const type = (event as InputEvent).inputType;
  const list = steps.get(area);
  if (!list) return;
  if (type !== 'historyUndo' && type !== 'historyRedo') {
    // A new edit discards the browser's redo stack, so undone actions can no longer be redone.
    for (let i = list.length - 1; i >= 0; i--) if (list[i].undone) list.splice(i, 1);
    return;
  }
  const undo = type === 'historyUndo';
  const value = area.value;
  for (let i = list.length - 1; i >= 0; i--) {
    const step = list[i];
    if (step.undone === undo || (undo ? step.before : step.after) !== value) continue;
    step.undone = undo;
    const [start, end] = undo ? step.beforeSel : step.afterSel;
    area.setSelectionRange(start, end);
    return;
  }
}

function record(area: HTMLTextAreaElement, step: Step) {
  let list = steps.get(area);
  if (!list) {
    list = [];
    steps.set(area, list);
    area.addEventListener('input', restoreSelection);
  }
  list.push(step);
  if (list.length > LIMIT) list.splice(0, list.length - LIMIT);
}

export function runMarkdownAction(area: HTMLTextAreaElement, action: MarkdownAction) {
  const before = area.value;
  const beforeSel: [number, number] = [area.selectionStart, area.selectionEnd];
  const result = markdownActions[action]({text: before, selection: {start: beforeSel[0], end: beforeSel[1]}});
  if (before !== result.text) {
    const {from, to, insert} = changedSpan(before, result.text);
    area.focus();
    area.setSelectionRange(from, to);
    if (document.execCommand('insertText', false, insert)) {
      record(area, {before, beforeSel, after: result.text, afterSel: [result.selection.start, result.selection.end], undone: false});
    } else {
      nativeValue.call(area, result.text);
      area.dispatchEvent(new Event('input', {bubbles: true}));
    }
  }
  area.focus();
  area.setSelectionRange(result.selection.start, result.selection.end);
}
