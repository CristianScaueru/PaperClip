import type {RefObject, SyntheticEvent} from 'react';
import type {Dialog} from './useDialogs';

export function ConfirmDialog({dialog, dialogRef, cancelRef, busy, error, input, onInput, onCancelRequest, onCancel, onRun}: {
  dialog?: Dialog; dialogRef: RefObject<HTMLDialogElement | null>; cancelRef: RefObject<HTMLButtonElement | null>;
  busy: boolean; error: string; input: string; onInput: (value: string) => void;
  onCancelRequest: (event: SyntheticEvent<HTMLDialogElement>) => void; onCancel: () => void; onRun: () => void;
}) {
  return <dialog ref={dialogRef} onCancel={onCancelRequest} aria-labelledby="dialog-title">
    <h2 id="dialog-title">{dialog?.title}</h2><p>{dialog?.message}</p>{dialog?.input !== undefined && <><label htmlFor="dialog-input">Folder name</label><input id="dialog-input" value={input} onChange={e => onInput(e.target.value)} disabled={busy}/></>}
    {error && <p role="alert">{error}</p>}<div className="dialog-actions"><button ref={cancelRef} disabled={busy} onClick={onCancel}>Cancel</button><button className="primary" disabled={busy} onClick={onRun}>{busy ? 'Working…' : dialog?.label}</button></div>
  </dialog>;
}
