import {Component, type ReactNode} from 'react';
import Markdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import rehypeSanitize from 'rehype-sanitize';
import {rawHtmlAsText} from './rawHtml';
import {Button} from './components/atoms/Button';

// rehype-sanitize compares protocols case-sensitively, so an explicit HTTPS:// link would be dropped.
// Normalize only the three allowed schemes before sanitizing; every other value is left for the sanitizer to reject.
type HastNode = {type: string; tagName?: string; properties?: Record<string, unknown>; children?: HastNode[]};
function lowercaseAllowedSchemes() {
  const walk = (node: HastNode) => {
    if (node.type === 'element' && node.tagName === 'a' && typeof node.properties?.href === 'string')
      node.properties.href = node.properties.href.replace(/^(https?|mailto):/i, m => m.toLowerCase());
    node.children?.forEach(walk);
  };
  return (tree: HastNode) => walk(tree);
}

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
  render() { return this.state.failed ? <p role="alert">Preview unavailable. <Button onClick={() => this.setState({failed: false})}>Retry preview</Button></p> : this.props.children; }
}
// Test seam: the browser suite sets this key to make rendering throw, proving the error boundary keeps editing and saving usable.
const FAULT_KEY = 'paperclip.test.previewFault';
function Rendered({content}: {content: string}) {
  if (typeof localStorage !== 'undefined' && localStorage.getItem(FAULT_KEY) === 'throw') throw new Error('Simulated renderer failure');
  return content ? <Markdown remarkPlugins={[remarkGfm, rawHtmlAsText]} rehypePlugins={[lowercaseAllowedSchemes, rehypeSanitize]}
    urlTransform={safeUrl} components={{
      img: ({alt}) => <span className="image-placeholder">[Image: {alt || 'no description'}]</span>,
      a: ({href, children}) => href ? <a href={href} target={href.startsWith('#') ? undefined : '_blank'} rel="noopener noreferrer" referrerPolicy="no-referrer">{children}</a> : <span>{children}</span>,
      input: ({checked}) => <input type="checkbox" checked={!!checked} disabled readOnly aria-label={checked ? 'Completed task' : 'Incomplete task'} />
    }}>{content}</Markdown> : <p className="muted">Nothing to preview yet</p>;
}
export function Preview({content}: {content: string}) {
  return <Boundary><Rendered content={content}/></Boundary>;
}
