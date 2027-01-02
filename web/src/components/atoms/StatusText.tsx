import type {ReactNode} from 'react';

// Text announced as a status update. `polite` adds aria-live="polite" where the app already had it.
export function StatusText({as: Tag = 'span', polite = false, className, children}: {as?: 'p' | 'span'; polite?: boolean; className?: string; children?: ReactNode}) {
  return <Tag role="status" aria-live={polite ? 'polite' : undefined} className={className}>{children}</Tag>;
}
