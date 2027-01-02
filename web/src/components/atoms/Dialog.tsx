import type {ComponentPropsWithRef} from 'react';

// Native modal <dialog>. The caller owns showModal()/close() through its ref; this only supplies the accessible name.
export function Dialog({labelledBy, ...dialog}: ComponentPropsWithRef<'dialog'> & {labelledBy: string}) {
  return <dialog aria-labelledby={labelledBy} {...dialog}/>;
}
