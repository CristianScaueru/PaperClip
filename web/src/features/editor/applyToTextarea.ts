// Writes a Markdown action's result into the source textarea (feature 7B).
//
// Only the changed span is replaced, through document.execCommand('insertText'). The browser then
// records the change in the textarea's own undo stack, so Ctrl/Cmd+Z and redo work after an action
// (criterion 3). Setting textarea.value would clear that stack. The insertText call also fires an
// input event, so the draft updates exactly as for typing and no action ever saves (criterion 4).
// Where execCommand is unavailable the value is set directly; undo then starts from that point.

import {markdownActions, type MarkdownAction} from '../../markdownActions';
import {changedSpan} from '../../sourceSpan';

const nativeValue = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value')!.set!;

export function runMarkdownAction(area: HTMLTextAreaElement, action: MarkdownAction) {
  const result = markdownActions[action]({text: area.value, selection: {start: area.selectionStart, end: area.selectionEnd}});
  if (area.value !== result.text) {
    const {from, to, insert} = changedSpan(area.value, result.text);
    area.focus();
    area.setSelectionRange(from, to);
    if (!document.execCommand('insertText', false, insert)) {
      nativeValue.call(area, result.text);
      area.dispatchEvent(new Event('input', {bubbles: true}));
    }
  }
  area.focus();
  area.setSelectionRange(result.selection.start, result.selection.end);
}
