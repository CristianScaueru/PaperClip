// Raw HTML in a note is shown as plain visible text, never interpreted. Each mdast `html` node (block or inline)
// becomes a text node, so React escapes it: `<b>x</b>` displays literally and no element is created.
// Block-level HTML is wrapped in a paragraph so it stays a normal block in the preview.
type MdNode = {type: string; value?: string; children?: MdNode[]};
export function rawHtmlAsText() {
  const walk = (node: MdNode) => {
    node.children?.forEach((child, index) => {
      if (child.type === 'html') {
        const text: MdNode = {type: 'text', value: child.value ?? ''};
        node.children![index] = node.type === 'root' ? {type: 'paragraph', children: [text]} : text;
      } else walk(child);
    });
  };
  return (tree: MdNode) => walk(tree);
}
