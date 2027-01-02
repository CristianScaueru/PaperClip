import type {RefObject} from 'react';
import {Button} from '../../components/atoms/Button';
import {Dialog} from '../../components/atoms/Dialog';

export function LeaveDialog({dialogRef, saveDisabled, onStay, onDiscard, onSaveAndLeave}: {
  dialogRef: RefObject<HTMLDialogElement | null>; saveDisabled: boolean;
  onStay: () => void; onDiscard: () => void; onSaveAndLeave: () => void;
}) {
  return <Dialog ref={dialogRef} onCancel={onStay} labelledBy="leave-title"><h2 id="leave-title">Leave this note?</h2><p>Your edits are only in this tab. An unresolved save may already have reached the server; discarding cannot undo it.</p><div className="dialog-actions"><Button autoFocus onClick={onStay}>Stay</Button><Button onClick={onDiscard}>Discard and leave</Button><Button className="primary" disabled={saveDisabled} onClick={onSaveAndLeave}>Save and leave</Button></div></Dialog>;
}
