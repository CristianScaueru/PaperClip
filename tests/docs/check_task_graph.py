#!/usr/bin/env python3
"""Checks the implementation roadmap's prerequisite graph (T20, LOC-105).

Reads the "## Prerequisites" section of every docs/tasks/Txx-*.md file and the ordered
dependency table in docs/tasks/README.md, then fails when:

- a task file is missing for any of T01 to T21;
- a task names a prerequisite that does not exist (for example T99);
- the prerequisite graph has a cycle;
- the README table and the task files disagree about a task's prerequisites.

The checker runs on the tree it is stored in (ROOT is derived from this file's path), so
tests/negative/run_controls.py can run a copy of it against a deliberately broken copy
of the task files.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TASKS = ROOT / 'docs' / 'tasks'
EXPECTED = [f'T{n:02d}' for n in range(1, 22)]
# A task link in the README table or a Prerequisites section looks like [T15](T15-organization-ui.md).
TASK_LINK = re.compile(r'\[(T\d{2})\]\(')
# README table row: | [ ] | [T01 — title](T01-decisions.md) | prerequisites |
ROW = re.compile(r'^\|\s*\[[ xX]\]\s*\|\s*\[(T\d{2})\s[^\]]*\]\([^)]*\)\s*\|\s*([^|]*)\|\s*$', re.MULTILINE)


def prerequisites_from_file(path):
    text = path.read_text(encoding='utf-8')
    match = re.search(r'^## Prerequisites\s*$(.*?)(?=^## |\Z)', text, re.MULTILINE | re.DOTALL)
    if not match:
        return None
    body = match.group(1)
    return set(TASK_LINK.findall(body))


def prerequisites_from_readme(readme_text):
    table = {}
    for task, cell in ROW.findall(readme_text):
        table[task] = set(TASK_LINK.findall(cell))
    return table


def find_cycle(graph):
    """Return one cycle as a list of IDs (first repeated at the end), or None."""
    state = {}
    stack = []

    def visit(node):
        state[node] = 'active'
        stack.append(node)
        for nxt in sorted(graph.get(node, ())):
            if state.get(nxt) == 'active':
                return stack[stack.index(nxt):] + [nxt]
            if nxt not in state:
                found = visit(nxt)
                if found:
                    return found
        stack.pop()
        state[node] = 'done'
        return None

    for node in sorted(graph):
        if node not in state:
            found = visit(node)
            if found:
                return found
    return None


def check(tasks_dir):
    """Return a list of failure messages for the task directory (empty when it passes)."""
    failures = []
    graph = {}
    for task in EXPECTED:
        matches = [p for p in tasks_dir.glob(f'{task}-*.md')]
        if len(matches) != 1:
            failures.append(f'{task}: expected exactly one task file, found {len(matches)}')
            continue
        prereqs = prerequisites_from_file(matches[0])
        if prereqs is None:
            failures.append(f'{matches[0].name}: no "## Prerequisites" section')
            continue
        graph[task] = prereqs
    for task, prereqs in graph.items():
        for dep in sorted(prereqs):
            if dep not in EXPECTED:
                failures.append(f'{task}: prerequisite {dep} does not exist')
            elif dep not in graph:
                failures.append(f'{task}: prerequisite {dep} has no task file')
        if task in prereqs:
            failures.append(f'{task}: depends on itself')
    known = {k: {d for d in v if d in graph} for k, v in graph.items()}
    cycle = find_cycle(known)
    if cycle:
        failures.append('prerequisite cycle: ' + ' -> '.join(cycle))
    readme = tasks_dir / 'README.md'
    if not readme.exists():
        failures.append('docs/tasks/README.md is missing')
    else:
        table = prerequisites_from_readme(readme.read_text(encoding='utf-8'))
        if sorted(table) != EXPECTED:
            failures.append(f'README dependency table lists {len(table)} tasks, expected 21')
        for task in EXPECTED:
            if task in graph and task in table and table[task] != graph[task]:
                failures.append(f'{task}: README lists {sorted(table[task])}, task file lists {sorted(graph[task])}')
    return failures


def main():
    failures = check(TASKS)
    if failures:
        for item in failures:
            print('FAIL', item, file=sys.stderr)
        sys.exit(1)
    print(f'task prerequisite graph ok: {len(EXPECTED)} tasks, no cycle, all prerequisites exist, README agrees')


if __name__ == '__main__':
    main()
