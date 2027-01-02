import type {ComponentPropsWithRef} from 'react';
import {FieldLabel} from './TextField';

// Label and select box (its options are passed as children), with the same sibling layout as TextField.
export function SelectField({id, label, ...select}: ComponentPropsWithRef<'select'> & {id: string; label: string}) {
  return <>
    <FieldLabel htmlFor={id}>{label}</FieldLabel>
    <select id={id} {...select}/>
  </>;
}
