// The single span that differs between two texts (feature 7B).
//
// Toolbar actions change one contiguous part of the Markdown source. Applying only that part with
// the browser's own insertText command keeps the textarea's native undo history (criterion 3).
// Pure string code: no DOM, so it is covered by the unit tests in web/unit.

export type Change = {from: number; to: number; insert: string};

// Everything before `from` and after `to` is identical in both texts; `insert` replaces [from, to).
export function changedSpan(before: string, after: string): Change {
  const shorter = Math.min(before.length, after.length);
  let prefix = 0;
  while (prefix < shorter && before[prefix] === after[prefix]) prefix++;
  let suffix = 0;
  while (suffix < shorter - prefix && before[before.length - 1 - suffix] === after[after.length - 1 - suffix]) suffix++;
  return {from: prefix, to: before.length - suffix, insert: after.slice(prefix, after.length - suffix)};
}
