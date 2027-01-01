#!/usr/bin/env python3
"""Checks relative Markdown links and their #anchors across the repository (T20).

Every relative link must point at an existing file, and a #fragment that names a
Markdown file must match one of its headings (GitHub-style slug) or an explicit
<a id="..."> / <a name="..."> anchor. External http(s) links are not fetched.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKIP_DIRS = {'.git', 'node_modules', 'test-results', 'playwright-report', 'dist', '.claude'}
LINK = re.compile(r'(?<!!)\[[^\]]*\]\(([^)\s]+)(?:\s+"[^"]*")?\)')
HEADING = re.compile(r'^#{1,6}\s+(.*?)\s*#*\s*$', re.MULTILINE)
EXPLICIT = re.compile(r'<a\s+(?:id|name)="([^"]+)"', re.IGNORECASE)
FENCE = re.compile(r'^(```|~~~).*?^\1\s*$', re.MULTILINE | re.DOTALL)


def slug(heading):
    text = re.sub(r'<[^>]+>', '', heading).strip().lower()
    text = re.sub(r'[`*_]', '', text)
    text = re.sub(r'[^\w\- ]', '', text, flags=re.UNICODE)
    return text.replace(' ', '-')


def anchors(path):
    body = FENCE.sub('', path.read_text(encoding='utf-8'))
    # GitHub de-duplicates repeated heading slugs with -1, -2, ... suffixes.
    seen, found = {}, set()
    for m in HEADING.finditer(body):
        base = slug(m.group(1))
        count = seen.get(base, 0)
        found.add(base if count == 0 else f'{base}-{count}')
        seen[base] = count + 1
    found.update(m.group(1) for m in EXPLICIT.finditer(body))
    return found


def markdown_files():
    for path in ROOT.rglob('*.md'):
        if not any(part in SKIP_DIRS for part in path.relative_to(ROOT).parts):
            yield path


def main():
    errors = []
    checked = 0
    cache = {}
    for source in sorted(markdown_files()):
        body = FENCE.sub('', source.read_text(encoding='utf-8'))
        for match in LINK.finditer(body):
            target = match.group(1)
            if re.match(r'^(https?:|mailto:|tel:)', target):
                continue
            checked += 1
            file_part, _, fragment = target.partition('#')
            if file_part.startswith('/'):
                errors.append(f'{source.relative_to(ROOT)}: absolute path link {target!r}')
                continue
            dest = (source.parent / file_part).resolve() if file_part else source
            rel = source.relative_to(ROOT)
            if not dest.exists():
                errors.append(f'{rel}: missing target {target!r}')
                continue
            if fragment and dest.suffix == '.md':
                if dest not in cache:
                    cache[dest] = anchors(dest)
                if fragment not in cache[dest]:
                    errors.append(f'{rel}: no anchor #{fragment} in {dest.relative_to(ROOT)}')
    if errors:
        for item in errors:
            print('FAIL', item, file=sys.stderr)
        print(f'{len(errors)} broken link(s) out of {checked} relative links', file=sys.stderr)
        sys.exit(1)
    print(f'{checked} relative Markdown links and anchors ok')


if __name__ == '__main__':
    main()
