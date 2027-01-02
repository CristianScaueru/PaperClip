import type {RefObject, SyntheticEvent} from 'react';
import {Button} from '../../components/atoms/Button';
import {Dialog} from '../../components/atoms/Dialog';
import {TextField} from '../../components/atoms/TextField';
import type {Dialog as DialogState} from './useDialogs';

export function ConfirmDialog({dialog, dialogRef, cancelRef, busy, error, input, onInput, onCancelRequest, onCancel, onRun}: {
  dialog?: DialogState; dialogRef: RefObject<HTMLDialogElement | null>; cancelRef: RefObject<HTMLButtonElement | null>;
  busy: boolean; error: string; input: string; onInput: (value: string) => void;
  onCancelRequest: (event: SyntheticEvent<HTMLDialogElement>) => void; onCancel: () => void; onRun: () => void;
}) {
  return <Dialog ref={dialogRef} onCancel={onCancelRequest} labelledBy="dialog-title">
    <h2 id="dialog-title">{dialog?.title}</h2><p>{dialog?.message}</p>{dialog?.input !== undefined && <TextField id="dialog-input" label="Folder name" value={input} onChange={e => onInput(e.target.value)} disabled={busy}/>}
    {error && <p role="alert">{error}</p>}<div className="dialog-actions"><Button ref={cancelRef} disabled={busy} onClick={onCancel}>Cancel</Button><Button className="primary" disabled={busy} onClick={onRun}>{busy ? 'Working…' : dialog?.label}</Button></div>
  </Dialog>;
}
