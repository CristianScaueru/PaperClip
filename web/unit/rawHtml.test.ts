import {describe, it} from 'node:test';
import assert from 'node:assert/strict';
import {createElement} from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import Markdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import rehypeSanitize from 'rehype-sanitize';
import {rawHtmlAsText} from '../src/rawHtml.ts';

// Renders Markdown the same way the preview does (same plugins, same sanitizer) and returns the markup.
const render = (content: string) => renderToStaticMarkup(createElement(Markdown, {
  remarkPlugins: [remarkGfm, rawHtmlAsText], rehypePlugins: [rehypeSanitize]}, content));

describe('raw HTML in the preview is visible text (LOC-148)', () => {
  it('inline HTML is escaped text and creates no element', () => {
    assert.equal(render('<b>bold</b> and <em>em</em>'), '<p>&lt;b&gt;bold&lt;/b&gt; and &lt;em&gt;em&lt;/em&gt;</p>');
  });

  it('block HTML is escaped text inside a paragraph', () => {
    assert.equal(render('<div class="x">block</div>'), '<p>&lt;div class=&quot;x&quot;&gt;block&lt;/div&gt;</p>');
  });

  it('script, image handler and iframe are escaped, never active markup', () => {
    const html = render('<script>alert(1)</script>\n\n<img src="https://x.test/a.png" onerror="alert(2)">\n\n<iframe src="https://x.test/f"></iframe>');
    assert.doesNotMatch(html, /<(script|img|iframe)[\s>]/);
    assert.match(html, /&lt;script&gt;alert\(1\)&lt;\/script&gt;/);
    assert.match(html, /&lt;img src=&quot;https:\/\/x\.test\/a\.png&quot; onerror=&quot;alert\(2\)&quot;&gt;/);
    assert.match(html, /&lt;iframe src=&quot;https:\/\/x\.test\/f&quot;&gt;&lt;\/iframe&gt;/);
  });

  it('Markdown around raw HTML still renders normally', () => {
    assert.equal(render('# Title\n\n**ok** <i>x</i>'), '<h1>Title</h1>\n<p><strong>ok</strong> &lt;i&gt;x&lt;/i&gt;</p>');
  });
});
