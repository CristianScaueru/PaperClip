import {Component, type ReactNode} from 'react';
import Markdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import rehypeSanitize from 'rehype-sanitize';

function safeUrl(value: string) {
  if (/^[\u0000-\u0020]|[\u0000-\u001f\u007f]/.test(value)) return '';
  if (/^(https?:|mailto:)/i.test(value) || value.startsWith('#')) return value;
  try {
    const url = new URL(value, window.location.href);
    if (url.origin === window.location.origin && /^\/notes\/[a-zA-Z0-9_-]+$/.test(url.pathname)) return url.href;
  } catch { /* inert destination */ }
  return '';
}
class Boundary extends Component<{children: ReactNode}, {failed: boolean}> {
  state = {failed: false};
  static getDerivedStateFromError() { return {failed: true}; }
  render() { return this.state.failed ? <p role="alert">Preview unavailable. <button onClick={() => this.setState({failed: false})}>Retry preview</button></p> : this.props.children; }
}
export function Preview({content}: {content: string}) {
  return <Boundary>{content ? <Markdown remarkPlugins={[remarkGfm]} rehypePlugins={[rehypeSanitize]}
    urlTransform={safeUrl} components={{
      img: ({alt}) => <span className="image-placeholder">[Image: {alt || 'no description'}]</span>,
      a: ({href, children}) => href ? <a href={href} target={href.startsWith('#') ? undefined : '_blank'} rel="noopener noreferrer" referrerPolicy="no-referrer">{children}</a> : <span>{children}</span>,
      input: ({checked}) => <input type="checkbox" checked={!!checked} disabled readOnly aria-label={checked ? 'Completed task' : 'Incomplete task'} />
    }}>{content}</Markdown> : <p className="muted">Nothing to preview yet</p>}</Boundary>;
}
