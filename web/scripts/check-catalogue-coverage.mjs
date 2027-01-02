#!/usr/bin/env node
// Coverage check for the component catalogue (LOC-71, slice 2A; feature 2 criterion 3).
//
// Every exported component in the scope folders must have at least one catalogue entry: a story file
// next to the component that imports it. The check fails, and lists each gap, when one does not.
//
// Scope: SCOPE_DIRS. Slice 2A covers the primitives (atoms). Slice 2B adds the composed components
// (molecules, organisms) by widening SCOPE_DIRS to 'src/components'. Until then, the check does not
// claim those folders are covered.
//
// Run from web/: node scripts/check-catalogue-coverage.mjs
// It reads the source only; it does not start Storybook or a browser.

import {readdirSync, readFileSync, statSync} from 'node:fs';
import {dirname, join, relative, resolve, sep} from 'node:path';
import {fileURLToPath} from 'node:url';

const webRoot = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const SCOPE_DIRS = ['src/components/atoms'];
const STORY_SUFFIX = '.stories.tsx';

function walk(dir) {
  return readdirSync(dir).flatMap(name => {
    const path = join(dir, name);
    return statSync(path).isDirectory() ? walk(path) : [path];
  });
}

const rel = path => relative(webRoot, path).split(sep).join('/');
const files = SCOPE_DIRS.flatMap(dir => walk(join(webRoot, dir)).filter(f => f.endsWith('.tsx')));
const sourceFiles = files.filter(f => !f.endsWith(STORY_SUFFIX));
const storyFiles = files.filter(f => f.endsWith(STORY_SUFFIX));

// Exported PascalCase functions, constants and classes are treated as components.
const EXPORT = /^export\s+(?:function|const|class)\s+([A-Z][A-Za-z0-9]*)/gm;
// Named imports from a relative module, e.g. import {Button, IconButton} from './Button';
const IMPORT = /import\s+(?:type\s+)?\{([^}]*)\}\s+from\s+['"](\.[^'"]+)['"]/g;

// Each story file contributes the components it imports from a source file next to it, as long as the
// file has a default meta export and at least one named story. A bare import with no story is not an entry.
const covered = new Map(); // source file path -> Set of component names with an entry
for (const story of storyFiles) {
  const text = readFileSync(story, 'utf8');
  if (!/export\s+default\s/.test(text) || !/export\s+const\s+\w+/.test(text)) continue;
  for (const [, names, spec] of text.matchAll(IMPORT)) {
    const target = resolve(dirname(story), spec) + '.tsx';
    const imported = names.split(',').map(n => n.trim().replace(/^type\s+/, '').split(/\s+as\s+/)[0]).filter(Boolean);
    if (!covered.has(target)) covered.set(target, new Set());
    for (const name of imported) covered.get(target).add(name);
  }
}

const missing = [];
let total = 0;
for (const source of sourceFiles.sort()) {
  const text = readFileSync(source, 'utf8');
  for (const [, name] of text.matchAll(EXPORT)) {
    total += 1;
    if (!covered.get(source)?.has(name)) missing.push(`${rel(source)}: export ${name} has no catalogue entry (add a *.stories.tsx next to it that imports ${name})`);
  }
}

if (missing.length > 0) {
  console.error(`Catalogue coverage FAILED: ${missing.length} of ${total} component(s) in ${SCOPE_DIRS.join(', ')} have no entry.`);
  for (const line of missing) console.error(`  - ${line}`);
  process.exit(1);
}
console.log(`Catalogue coverage OK: ${total} component(s) in ${SCOPE_DIRS.join(', ')} each have at least one entry.`);
