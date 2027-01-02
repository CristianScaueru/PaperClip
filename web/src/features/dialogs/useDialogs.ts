import {useEffect, useRef, useState} from 'react';

export type Dialog = {title: string; message: string; action: () => Promise<void>; label: string; input?: string};

// Confirm/prompt dialog and the "Leave this note?" dialog share this state; the components only render it.
export function useDialogs() {
  const [dialog, setDialog] = useState<Dialog>();
  const [dialogBusy, setDialogBusy] = useState(false);
  const [dialogError, setDialogError] = useState('');
  const [input, setInput] = useState('');
  const dialogRef = useRef<HTMLDialogElement>(null);
  const cancelRef = useRef<HTMLButtonElement>(null);
  const [leave, setLeave] = useState<(() => void)>();
  const leaveRef = useRef<HTMLDialogElement>(null);
  useEffect(() => {if (dialog) {setDialogError(''); setInput(dialog.input || ''); dialogRef.current?.showModal(); cancelRef.current?.focus();} else dialogRef.current?.close();}, [dialog]);
  useEffect(() => {if (leave) leaveRef.current?.showModal(); else leaveRef.current?.close();}, [leave]);
  function ask(d: Dialog) {setDialog(d);}
  async function run() {setDialogBusy(true); setDialogError(''); try {await dialog?.action();} catch (e) {setDialogError((e as Error).message);} finally {setDialogBusy(false);}}
  return {dialog, setDialog, dialogBusy, dialogError, input, setInput, dialogRef, cancelRef, leave, setLeave, leaveRef, ask, run};
}
