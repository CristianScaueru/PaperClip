// Pure Markdown text transformations for the source editor (feature 7A).
//
// Every action takes the source text and its selection and returns the new text and selection.
// Nothing here touches the DOM, the editor or the draft state. Offsets are UTF-16 code units,
// the same units as HTMLTextAreaElement.selectionStart and selectionEnd.
//
// Toggle rules: an action that has an "off" state removes its own formatting when the text
// already has it (wrapped selection, surrounding markers, or markers around the caret).

export type Range = {start: number; end: number};
export type Source = {text: string; selection: Range};

const ordered = ({start, end}: Range): Range => (start <= end ? {start, end} : {start: end, end: start});

function lineStartAt(text: string, position: number): number {
  return position <= 0 ? 0 : text.lastIndexOf('\n', position - 1) + 1;
}

function lineEndAt(text: string, position: number): number {
  const newline = text.indexOf('\n', position);
  return newline === -1 ? text.length : newline;
}

// The selected lines: a selection that ends just after a newline does not include the next line.
function selectedBlock(source: Source) {
  const {text} = source;
  const {start, end} = ordered(source.selection);
  const from = lineStartAt(text, start);
  const to = lineEndAt(text, end > start && text[end - 1] === '\n' ? end - 1 : end);
  return {from, to, lines: text.slice(from, to).split('\n')};
}

function replaceSpan(text: string, from: number, to: number, insert: string, selection: Range): Source {
  return {text: text.slice(0, from) + insert + text.slice(to), selection};
}

// Inserts a block at the end of the selection (the selection is kept). Blank lines separate the
// block from the text around it, so a `---` rule is not read as a setext heading underline.
function insertBlock(source: Source, block: string, inside: Range): Source {
  const {text} = source;
  const {end} = ordered(source.selection);
  const before = text.slice(0, end);
  const after = text.slice(end);
  const pre = before === '' ? '' : before.endsWith('\n\n') ? '' : before.endsWith('\n') ? '\n' : '\n\n';
  const post = after === '' ? '' : after.startsWith('\n\n') ? '' : after.startsWith('\n') ? '\n' : '\n\n';
  const base = end + pre.length;
  return {
    text: before + pre + block + post + after,
    selection: {start: base + inside.start, end: base + inside.end},
  };
}

// Wraps the selection in a marker, or removes the marker when the selection already has it.
// With no selection, inserts a marker pair with the caret between them, or removes the pair
// when the caret is already between one.
function toggleWrap(source: Source, marker: string): Source {
  const {text} = source;
  const {start, end} = ordered(source.selection);
  const m = marker.length;
  if (start === end) {
    if (start >= m && text.slice(start - m, start) === marker && text.slice(start, start + m) === marker) {
      return {text: text.slice(0, start - m) + text.slice(start + m), selection: {start: start - m, end: start - m}};
    }
    return {text: text.slice(0, start) + marker + marker + text.slice(end), selection: {start: start + m, end: start + m}};
  }
  const selected = text.slice(start, end);
  if (selected.length >= 2 * m && selected.startsWith(marker) && selected.endsWith(marker)) {
    const inner = selected.slice(m, -m);
    return {text: text.slice(0, start) + inner + text.slice(end), selection: {start, end: start + inner.length}};
  }
  if (start >= m && text.slice(start - m, start) === marker && text.slice(end, end + m) === marker) {
    return {text: text.slice(0, start - m) + selected + text.slice(end + m), selection: {start: start - m, end: end - m}};
  }
  return {text: text.slice(0, start) + marker + selected + marker + text.slice(end), selection: {start: start + m, end: end + m}};
}

// A per-line edit: replace the first `remove` characters of the line with `insert`.
type LineEdit = {remove: number; insert: string} | null;

// Applies line edits to the selected lines and maps the selection through them.
function editLines(source: Source, pick: (line: string, index: number, lines: string[]) => LineEdit): Source {
  const {text} = source;
  const {start, end} = ordered(source.selection);
  const {from, to, lines} = selectedBlock(source);
  const edits = lines.map((line, index) => pick(line, index, lines));
  const oldStarts: number[] = [];
  const newStarts: number[] = [];
  const newLines: string[] = [];
  let oldPos = from;
  let newPos = from;
  lines.forEach((line, index) => {
    const edit = edits[index];
    const replaced = edit ? edit.insert + line.slice(edit.remove) : line;
    oldStarts.push(oldPos);
    newStarts.push(newPos);
    newLines.push(replaced);
    oldPos += line.length + 1;
    newPos += replaced.length + 1;
  });
  const newBlock = newLines.join('\n');
  const delta = newBlock.length - (to - from);
  const map = (position: number): number => {
    if (position < from) return position;
    if (position > to) return position + delta;
    const index = lines.findIndex((line, i) => position <= oldStarts[i] + line.length);
    const offset = position - oldStarts[index];
    const edit = edits[index];
    if (!edit) return newStarts[index] + offset;
    return newStarts[index] + (offset < edit.remove ? edit.insert.length : offset - edit.remove + edit.insert.length);
  };
  return {
    text: text.slice(0, from) + newBlock + text.slice(to),
    selection: {start: map(start), end: map(end)},
  };
}

// Adds the prefix to every selected line that lacks it, or removes it when every line has it.
function togglePrefix(source: Source, prefix: string): Source {
  return editLines(source, (line, _index, lines) => {
    if (lines.every((l) => l.startsWith(prefix))) return {remove: prefix.length, insert: ''};
    return line.startsWith(prefix) ? null : {remove: 0, insert: prefix};
  });
}

const NUMBERED = /^\d+\. /;

// Numbers the selected lines 1, 2, 3 ... (replacing any existing number), or removes the numbers
// when every selected line is numbered.
function numberedList(source: Source): Source {
  return editLines(source, (line, index, lines) => {
    const existing = (NUMBERED.exec(line)?.[0].length) ?? 0;
    if (lines.every((l) => NUMBERED.test(l))) return {remove: existing, insert: ''};
    return {remove: existing, insert: `${index + 1}. `};
  });
}

// Sets the heading level of the line where the selection starts. The same level again removes it.
function heading(level: 1 | 2 | 3): (source: Source) => Source {
  const prefix = '#'.repeat(level) + ' ';
  return (source) =>
    editLines(source, (line, index) => {
      if (index !== 0) return null;
      const existing = /^#{1,6} /.exec(line);
      if (existing && existing[0] === prefix) {
        return {remove: existing[0].length, insert: ''};
      }
      return {remove: existing ? existing[0].length : 0, insert: prefix};
    });
}

// Fences the selected lines. Fenced lines are unfenced again: either the selection includes the
// fence lines, or the fence lines sit directly above and below the selection.
function codeBlock(source: Source): Source {
  const {text} = source;
  const {from, to, lines} = selectedBlock(source);
  const block = text.slice(from, to);
  const isOpen = (line: string) => line.startsWith('```');
  const isClose = (line: string) => line.trimEnd() === '```';

  if (lines.length >= 2 && isOpen(lines[0]) && isClose(lines[lines.length - 1])) {
    const inner = lines.slice(1, -1).join('\n');
    return replaceSpan(text, from, to, inner, {start: from, end: from + inner.length});
  }

  if (from > 0 && to < text.length) {
    const previousStart = lineStartAt(text, from - 1);
    const previous = text.slice(previousStart, from - 1);
    const nextEnd = lineEndAt(text, to + 1);
    const next = text.slice(to + 1, nextEnd);
    if (isOpen(previous) && isClose(next)) {
      return replaceSpan(text, previousStart, nextEnd, block, {start: previousStart, end: previousStart + block.length});
    }
  }

  return replaceSpan(text, from, to, '```\n' + block + '\n```', {start: from + 4, end: from + 4 + block.length});
}

// Inserts a link. With a selection the selected text becomes the link text and the URL part is
// selected. Without a selection the placeholder text is selected.
function link(source: Source): Source {
  const {text} = source;
  const {start, end} = ordered(source.selection);
  if (start === end) {
    return replaceSpan(text, start, end, '[text](url)', {start: start + 1, end: start + 5});
  }
  const selected = text.slice(start, end);
  const urlStart = start + selected.length + 3;
  return replaceSpan(text, start, end, `[${selected}](url)`, {start: urlStart, end: urlStart + 3});
}

export const markdownActions = {
  bold: (source: Source) => toggleWrap(source, '**'),
  italic: (source: Source) => toggleWrap(source, '_'),
  strikethrough: (source: Source) => toggleWrap(source, '~~'),
  inlineCode: (source: Source) => toggleWrap(source, '`'),
  link,
  quote: (source: Source) => togglePrefix(source, '> '),
  bulletList: (source: Source) => togglePrefix(source, '- '),
  numberedList,
  taskList: (source: Source) => togglePrefix(source, '- [ ] '),
  heading1: heading(1),
  heading2: heading(2),
  heading3: heading(3),
  codeBlock,
  table: (source: Source) =>
    insertBlock(source, '| Column 1 | Column 2 |\n| --- | --- |\n|  |  |', {start: 2, end: 10}),
  horizontalRule: (source: Source) => insertBlock(source, '---', {start: 3, end: 3}),
  indent: (source: Source) => editLines(source, () => ({remove: 0, insert: '  '})),
  outdent: (source: Source) =>
    editLines(source, (line) => {
      const spaces = Math.min(2, /^ */.exec(line)![0].length);
      return spaces > 0 ? {remove: spaces, insert: ''} : null;
    }),
} as const;

export type MarkdownAction = keyof typeof markdownActions;
