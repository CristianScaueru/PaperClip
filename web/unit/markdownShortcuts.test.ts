import {describe, it} from 'node:test';
import assert from 'node:assert/strict';
import {ariaKeyShortcut, markdownToolbar, shortcutAction, shortcutLabel, type KeyEventLike} from '../src/markdownShortcuts.ts';
import {changedSpan} from '../src/sourceSpan.ts';

// Builds a key event. `mod` is the formatting modifier of the platform under test.
const press = (code: string, mods: Partial<Omit<KeyEventLike, 'code'>> = {}): KeyEventLike =>
  ({code, ctrlKey: false, metaKey: false, altKey: false, shiftKey: false, ...mods});

describe('shortcut mapping (feature 7B criteria 8 and 10)', () => {
  it('uses Cmd on macOS and Ctrl elsewhere, and rejects the other modifier', () => {
    assert.equal(shortcutAction(press('KeyB', {metaKey: true}), true), 'bold');
    assert.equal(shortcutAction(press('KeyB', {ctrlKey: true}), true), undefined);
    assert.equal(shortcutAction(press('KeyB', {ctrlKey: true}), false), 'bold');
    assert.equal(shortcutAction(press('KeyB', {metaKey: true}), false), undefined);
    assert.equal(shortcutAction(press('KeyB', {ctrlKey: true, metaKey: true}), false), undefined);
  });

  it('maps every shortcut in the catalogue, with Shift exactly where the catalogue says', () => {
    for (const item of markdownToolbar.filter(i => i.key)) {
      const {code, shift} = item.key!;
      assert.equal(shortcutAction(press(code, {ctrlKey: true, shiftKey: !!shift}), false), item.action, item.label);
      assert.equal(shortcutAction(press(code, {ctrlKey: true, shiftKey: !shift}), false), undefined, `${item.label} without expected Shift`);
    }
  });

  it('matches the table in feature 7', () => {
    const expected: Record<string, string> = {
      'Ctrl+B': 'bold', 'Ctrl+I': 'italic', 'Ctrl+Shift+X': 'strikethrough', 'Ctrl+E': 'inlineCode', 'Ctrl+K': 'link',
      'Ctrl+Shift+.': 'quote', 'Ctrl+Shift+8': 'bulletList', 'Ctrl+Shift+7': 'numberedList', 'Ctrl+Shift+L': 'taskList',
      'Ctrl+]': 'indent', 'Ctrl+[': 'outdent',
    };
    const codes: Record<string, string> = {B: 'KeyB', I: 'KeyI', X: 'KeyX', E: 'KeyE', K: 'KeyK', '.': 'Period', '8': 'Digit8', '7': 'Digit7', L: 'KeyL', ']': 'BracketRight', '[': 'BracketLeft'};
    for (const [combo, action] of Object.entries(expected)) {
      const parts = combo.split('+');
      const key = parts[parts.length - 1];
      const shiftKey = parts.includes('Shift');
      assert.equal(shortcutAction(press(codes[key], {ctrlKey: true, shiftKey}), false), action, combo);
    }
  });

  it('never uses Ctrl+Alt, so AltGr layouts keep typing (criterion 10)', () => {
    for (const item of markdownToolbar.filter(i => i.key)) {
      const {code, shift} = item.key!;
      assert.equal(shortcutAction(press(code, {ctrlKey: true, altKey: true, shiftKey: !!shift}), false), undefined, item.label);
      assert.equal(shortcutAction(press(code, {ctrlKey: true, altKey: true, shiftKey: !!shift}), true), undefined, item.label);
    }
  });

  it('gives headings, code block, table and rule no shortcut (buttons only)', () => {
    for (const action of ['heading1', 'heading2', 'heading3', 'codeBlock', 'table', 'horizontalRule']) {
      assert.equal(markdownToolbar.find(i => i.action === action)?.key, undefined, action);
    }
  });

  it('has no duplicate shortcut and labels them the same on both platforms', () => {
    const keys = markdownToolbar.flatMap(i => (i.key ? [`${i.key.code}/${!!i.key.shift}`] : []));
    assert.equal(new Set(keys).size, keys.length);
    const bold = {code: 'KeyB'};
    assert.equal(shortcutLabel(bold, true), 'Cmd+B');
    assert.equal(shortcutLabel(bold, false), 'Ctrl+B');
    assert.equal(shortcutLabel({code: 'Digit8', shift: true}, false), 'Ctrl+Shift+8');
    assert.equal(shortcutLabel({code: 'Period', shift: true}, true), 'Cmd+Shift+.');
    assert.equal(ariaKeyShortcut({code: 'KeyB'}, true), 'Meta+B');
    assert.equal(ariaKeyShortcut({code: 'KeyB'}, false), 'Control+B');
  });
});

describe('changedSpan', () => {
  it('finds the one span that differs', () => {
    assert.deepEqual(changedSpan('abc', 'abc'), {from: 3, to: 3, insert: ''});
    assert.deepEqual(changedSpan('hello world', 'hello **world**'), {from: 6, to: 11, insert: '**world**'});
    assert.deepEqual(changedSpan('a\nb', 'a\n\n\nb'), {from: 2, to: 2, insert: '\n\n'});
    assert.deepEqual(changedSpan('**x**', 'x'), {from: 0, to: 5, insert: 'x'});
    assert.deepEqual(changedSpan('', 'new'), {from: 0, to: 0, insert: 'new'});
  });

  it('rebuilds the new text from the old one, prefix + insert + suffix', () => {
    const pairs: Array<[string, string]> = [
      ['aaaa', 'aaaaaa'], ['abab', 'abba'], ['x', ''], ['', ''], ['one\ntwo', 'one\n- two'], ['ééé', 'é**é**é'],
    ];
    for (const [before, after] of pairs) {
      const {from, to, insert} = changedSpan(before, after);
      assert.equal(before.slice(0, from) + insert + before.slice(to), after, `${before} -> ${after}`);
    }
  });
});
