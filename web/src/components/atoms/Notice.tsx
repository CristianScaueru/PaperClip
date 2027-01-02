export function Notice({message, onDismiss}: {message: string; onDismiss: () => void}) {
  return <p role="status" className="notice">{message} <button onClick={onDismiss} aria-label="Dismiss message">×</button></p>;
}
