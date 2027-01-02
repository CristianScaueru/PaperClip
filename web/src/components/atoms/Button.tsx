import type {ComponentPropsWithRef} from 'react';

// Shared button. It renders the same <button> the app always used: no default type and no extra
// attributes, so forms, classes and accessible names stay exactly as they were.
export function Button(props: ComponentPropsWithRef<'button'>) {
  return <button {...props}/>;
}

// Icon-only button. The accessible name is required so a symbol such as ×, ✎ or ＋ is never announced alone.
export function IconButton({label, ...props}: ComponentPropsWithRef<'button'> & {label: string}) {
  return <button aria-label={label} {...props}/>;
}
