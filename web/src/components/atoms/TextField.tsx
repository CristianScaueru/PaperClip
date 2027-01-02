import type {ComponentPropsWithRef, ReactNode} from 'react';

// Label for a control. Callers pick where it sits, because some layouts keep it outside the wrapper that holds the control.
export function FieldLabel({htmlFor, className, children}: {htmlFor: string; className?: string; children: ReactNode}) {
  return <label htmlFor={htmlFor} className={className}>{children}</label>;
}

// Bare single-line input, for layouts where the label is placed separately with FieldLabel.
export function TextInput(props: ComponentPropsWithRef<'input'>) {
  return <input {...props}/>;
}

// Label and single-line input as siblings, so the surrounding layout is unchanged.
// The id is required: the label is associated with the input through htmlFor.
export function TextField({id, label, labelClassName, ...input}: ComponentPropsWithRef<'input'> & {id: string; label: string; labelClassName?: string}) {
  return <>
    <FieldLabel htmlFor={id} className={labelClassName}>{label}</FieldLabel>
    <TextInput id={id} {...input}/>
  </>;
}

// Label and multi-line text area, with the same sibling layout as TextField.
export function TextArea({id, label, labelClassName, ...area}: ComponentPropsWithRef<'textarea'> & {id: string; label: string; labelClassName?: string}) {
  return <>
    <FieldLabel htmlFor={id} className={labelClassName}>{label}</FieldLabel>
    <textarea id={id} {...area}/>
  </>;
}
