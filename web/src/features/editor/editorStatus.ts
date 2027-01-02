import {dirty, type Editor} from '../../editor';

// The status line above the note editor; derived from the editor state, never from the DOM.
export function editorStatus(editor?: Editor) {
  if (!editor) return '';
  return editor.busy ? 'Saving…' : editor.pending ? 'Save outcome unknown' : editor.conflict ? 'Conflict — note changed elsewhere' : editor.missing ? 'Note unavailable — edits remain in this tab' : editor.error ? 'Save failed — edits remain in this tab' : !editor.baseline ? 'New draft — not saved' : dirty(editor) ? editor.changedAfterSave ? 'Changes not saved' : 'Unsaved changes' : `Saved at ${new Date(editor.baseline.body.updatedAt).toLocaleTimeString()}`;
}
