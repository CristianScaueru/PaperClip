import {IconButton} from './Button';
import {StatusText} from './StatusText';

export function Notice({message, onDismiss}: {message: string; onDismiss: () => void}) {
  return <StatusText as="p" className="notice">{message} <IconButton label="Dismiss message" onClick={onDismiss}>×</IconButton></StatusText>;
}
