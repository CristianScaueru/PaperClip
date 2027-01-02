import {describe, it} from 'node:test';
import assert from 'node:assert/strict';
import {markdownActions, type MarkdownAction, type Source} from '../src/markdownActions.ts';

// Test notation: «...» marks a selection, ‸ marks a collapsed caret.
// The output is written back in the same notation, so each expectation reads like the editor.
function parse(marked: string): Source {
  const caret = marked.indexOf('‸');
  if (caret !== -1) {
    return {text: marked.replace('‸', ''), selection: {start: caret, end: caret}};
  }
  const start = marked.indexOf('«');
  const end = marked.indexOf('»') - 1;
  if (start === -1 || end < start) throw new Error(`no selection marker in ${JSON.stringify(marked)}`);
  return {text: marked.replace('«', '').replace('»', ''), selection: {start, end}};
}

function format({text, selection: {start, end}}: Source): string {
  if (start === end) return text.slice(0, start) + '‸' + text.slice(start);
  const withStart = text.slice(0, start) + '«' + text.slice(start, end) + '»' + text.slice(end);
  return withStart;
}

function run(action: MarkdownAction, marked: string): string {
  return format(markdownActions[action](parse(marked)));
}

type Case = [action: MarkdownAction, input: string, expected: string];

const cases: Array<[string, Case[]]> = [
  ['bold (Ctrl+B)', [
    ['bold', 'a «word» b', 'a **«word»** b'],
    ['bold', 'a ‸ b', 'a **‸** b'],
    ['bold', '‸', '**‸**'],
    ['bold', 'a **«word»** b', 'a «word» b'],
    ['bold', 'a «**word**» b', 'a «word» b'],
    ['bold', 'a **‸** b', 'a ‸ b'],
  ]],
  ['italic (Ctrl+I)', [
    ['italic', 'a «word» b', 'a _«word»_ b'],
    ['italic', 'a ‸ b', 'a _‸_ b'],
    ['italic', 'a _«word»_ b', 'a «word» b'],
    ['italic', 'a «_word_» b', 'a «word» b'],
    ['italic', 'a _‸_ b', 'a ‸ b'],
  ]],
  ['strikethrough (Ctrl+Shift+X)', [
    ['strikethrough', 'a «word» b', 'a ~~«word»~~ b'],
    ['strikethrough', 'a ‸ b', 'a ~~‸~~ b'],
    ['strikethrough', 'a ~~«word»~~ b', 'a «word» b'],
    ['strikethrough', 'a ~~‸~~ b', 'a ‸ b'],
  ]],
  ['inline code (Ctrl+E)', [
    ['inlineCode', 'a «word» b', 'a `«word»` b'],
    ['inlineCode', 'a ‸ b', 'a `‸` b'],
    ['inlineCode', 'a `«word»` b', 'a «word» b'],
    ['inlineCode', 'a `‸` b', 'a ‸ b'],
  ]],
  ['link (Ctrl+K)', [
    ['link', 'see «docs» now', 'see [docs](«url») now'],
    ['link', 'see ‸ now', 'see [«text»](url) now'],
  ]],
  ['quote (Ctrl+Shift+.)', [
    ['quote', 'a\n«line one\nline two»\nb', 'a\n> «line one\n> line two»\nb'],
    ['quote', 'a\n> «line one\n> line two»\nb', 'a\n«line one\nline two»\nb'],
    ['quote', 'ab‸', '> ab‸'],
    ['quote', '> ab‸', 'ab‸'],
  ]],
  ['bulleted list (Ctrl+Shift+8)', [
    ['bulletList', 'a\n«one\ntwo»', 'a\n- «one\n- two»'],
    ['bulletList', '- «one\n- two»', '«one\ntwo»'],
    ['bulletList', 'ab‸', '- ab‸'],
  ]],
  ['numbered list (Ctrl+Shift+7)', [
    ['numberedList', 'a\n«x\ny»', 'a\n1. «x\n2. y»'],
    ['numberedList', '1. «x\n2. y»', '«x\ny»'],
    ['numberedList', 'ab‸', '1. ab‸'],
    ['numberedList', '«2. x\ny»', '1. «x\n2. y»'],
    ['numberedList', '«2. x\n7. y»', '«x\ny»'],
  ]],
  ['task list (Ctrl+Shift+L)', [
    ['taskList', 'a\n«one\ntwo»', 'a\n- [ ] «one\n- [ ] two»'],
    ['taskList', '- [ ] «one\n- [ ] two»', '«one\ntwo»'],
    ['taskList', 'ab‸', '- [ ] ab‸'],
  ]],
  ['headings (buttons only)', [
    ['heading1', 'Title‸', '# Title‸'],
    ['heading2', 'Title‸', '## Title‸'],
    ['heading3', 'Title‸', '### Title‸'],
    ['heading2', '# Title‸', '## Title‸'],
    ['heading1', '## Title‸', '# Title‸'],
    ['heading1', '# «Title»', '«Title»'],
    ['heading1', 'a\n«b\nc»', 'a\n# «b\nc»'],
  ]],
  ['code block (button)', [
    ['codeBlock', 'x\n«y\nz»', 'x\n```\n«y\nz»\n```'],
    ['codeBlock', 'x‸', '```\n«x»\n```'],
    ['codeBlock', '```\n«y\nz»\n```', '«y\nz»'],
    ['codeBlock', '«```\ny\nz\n```»', '«y\nz»'],
    ['codeBlock', '```\n«y»\n```', '«y»'],
  ]],
  ['table (button)', [
    ['table', 'Intro‸', 'Intro\n\n| «Column 1» | Column 2 |\n| --- | --- |\n|  |  |'],
    ['table', '‸', '| «Column 1» | Column 2 |\n| --- | --- |\n|  |  |'],
  ]],
  ['horizontal rule (button)', [
    ['horizontalRule', 'Intro‸', 'Intro\n\n---‸'],
    ['horizontalRule', 'a‸\nb', 'a\n\n---‸\n\nb'],
    ['horizontalRule', '«x»', 'x\n\n---‸'],
  ]],
  ['indent and outdent (Ctrl+] / Ctrl+[)', [
    ['indent', 'a\n«b\nc»', 'a\n  «b\n  c»'],
    ['indent', 'a‸', '  a‸'],
    ['outdent', '  «a»', '«a»'],
    ['outdent', ' «a»', '«a»'],
    ['outdent', '   «a»', ' «a»'],
    ['outdent', '«a»', '«a»'],
  ]],
];

describe('markdown text actions (feature 7A)', () => {
  it('covers every action in the feature 7 table', () => {
    assert.deepEqual(Object.keys(markdownActions).sort(), [
      'bold', 'bulletList', 'codeBlock', 'horizontalRule', 'indent', 'inlineCode', 'italic', 'heading1',
      'heading2', 'heading3', 'link', 'numberedList', 'outdent', 'quote', 'strikethrough', 'table', 'taskList',
    ].sort());
  });

  for (const [title, list] of cases) {
    describe(title, () => {
      for (const [action, input, expected] of list) {
        it(`${action}: ${JSON.stringify(input)} becomes ${JSON.stringify(expected)}`, () => {
          assert.equal(run(action, input), expected);
        });
      }
    });
  }

  it('does not truncate a result that passes the 1 MiB content limit', () => {
    const big = 'x'.repeat(1048576 - 2);
    const result = markdownActions.bold({text: big, selection: {start: 0, end: big.length}});
    assert.equal(result.text.length, big.length + 4);
    assert.ok(result.text.startsWith('**'));
    assert.ok(result.text.endsWith('**'));
    assert.ok(result.text.length > 1048576);
  });

  it('uses UTF-16 offsets, so selections after astral characters stay aligned', () => {
    assert.equal(run('bold', '😀 «word»'), '😀 **«word»**');
    assert.equal(run('italic', '«é» ü'), '_«é»_ ü');
  });
});
