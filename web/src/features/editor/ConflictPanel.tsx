import type {Note, Result} from '../../api';
import {Button} from '../../components/atoms/Button';

// Shown when the saved note changed elsewhere: the saved version is read-only until the user chooses how to proceed.
export function ConflictPanel({conflict, onKeepEditing, onUseSaved, onReviewSave}: {
  conflict: Result<Note>; onKeepEditing: () => void; onUseSaved: () => void; onReviewSave: () => void;
}) {
  return <div className="conflict"><h2>Saved version — review before writing</h2><strong>{conflict.body.title}</strong><pre>{conflict.body.content}</pre><Button onClick={onKeepEditing}>Keep editing</Button><Button onClick={onUseSaved}>Use saved version</Button><Button onClick={onReviewSave}>Review and save my version</Button></div>;
}
