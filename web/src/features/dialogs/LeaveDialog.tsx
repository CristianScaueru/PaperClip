import type {RefObject} from 'react';

export function LeaveDialog({dialogRef, saveDisabled, onStay, onDiscard, onSaveAndLeave}: {
  dialogRef: RefObject<HTMLDialogElement | null>; saveDisabled: boolean;
  onStay: () => void; onDiscard: () => void; onSaveAndLeave: () => void;
}) {
  return <dialog ref={dialogRef} onCancel={onStay} aria-labelledby="leave-title"><h2 id="leave-title">Leave this note?</h2><p>Your edits are only in this tab. An unresolved save may already have reached the server; discarding cannot undo it.</p><div className="dialog-actions"><button autoFocus onClick={onStay}>Stay</button><button onClick={onDiscard}>Discard and leave</button><button className="primary" disabled={saveDisabled} onClick={onSaveAndLeave}>Save and leave</button></div></dialog>;
}
