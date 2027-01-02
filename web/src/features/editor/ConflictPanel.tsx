import type {Note, Result} from '../../api';

// Shown when the saved note changed elsewhere: the saved version is read-only until the user chooses how to proceed.
export function ConflictPanel({conflict, onKeepEditing, onUseSaved, onReviewSave}: {
  conflict: Result<Note>; onKeepEditing: () => void; onUseSaved: () => void; onReviewSave: () => void;
}) {
  return <div className="conflict"><h2>Saved version — review before writing</h2><strong>{conflict.body.title}</strong><pre>{conflict.body.content}</pre><button onClick={onKeepEditing}>Keep editing</button><button onClick={onUseSaved}>Use saved version</button><button onClick={onReviewSave}>Review and save my version</button></div>;
}
