#!/usr/bin/env python3
"""Checks the MCP setup page (LOC-81, slice 9B, feature 9 criterion 11) without starting anything.

- docs/mcp.md states the required facts: no authentication, what a connected assistant can do,
  the read-only and delete switches, permanent deletion, and that note text is untrusted input.
- Every switch the page names exists in the server's command line (mcp_server/paperclip_mcp/__main__.py).
- The sample client configuration is valid JSON, starts the server with --api-url ending in /api/,
  uses only the switches the server has, and sets PYTHONPATH.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PAGE = ROOT / 'docs' / 'mcp.md'
MAIN = ROOT / 'mcp_server' / 'paperclip_mcp' / '__main__.py'

REQUIRED_PHRASES = [
    'no authentication',
    'untrusted input',
    '--read-only',
    '--enable-delete',
    'permanent',
    'stdio',
]
SWITCHES = ['--read-only', '--enable-delete', '--api-url']
FENCED_JSON = re.compile(r'^```json\s*$(.*?)^```\s*$', re.MULTILINE | re.DOTALL)


def main():
    failures = []
    text = PAGE.read_text(encoding='utf-8')
    lower = text.lower()
    for phrase in REQUIRED_PHRASES:
        if phrase not in lower:
            failures.append(f'setup page does not mention {phrase!r}')

    server_source = MAIN.read_text(encoding='utf-8')
    for switch in SWITCHES:
        if switch not in server_source:
            failures.append(f'server has no {switch} switch')
        if switch not in text:
            failures.append(f'setup page does not name {switch}')

    blocks = FENCED_JSON.findall(text)
    if not blocks:
        failures.append('setup page has no ```json sample client configuration')
    for block in blocks[:1]:
        try:
            config = json.loads(block)
        except json.JSONDecodeError as exc:
            failures.append(f'sample client configuration is not valid JSON: {exc}')
            config = {}
        servers = config.get('mcpServers', {})
        if len(servers) != 1:
            failures.append('sample configuration must define exactly one server under mcpServers')
        for name, entry in servers.items():
            args = entry.get('args', [])
            if entry.get('command') not in ('python3', 'python'):
                failures.append(f'{name}: command must be python3 or python')
            if args[:3] != ['-m', 'paperclip_mcp', '--api-url']:
                failures.append(f'{name}: args must start with -m paperclip_mcp --api-url')
            elif not args[3].startswith('http') or not args[3].endswith('/api/'):
                failures.append(f'{name}: --api-url must be an http URL ending in /api/')
            for arg in args:
                if arg.startswith('--') and arg not in ('--api-url', '--read-only', '--enable-delete', '-m'):
                    failures.append(f'{name}: unknown switch {arg}')
            if 'PYTHONPATH' not in entry.get('env', {}):
                failures.append(f'{name}: env must set PYTHONPATH to the mcp_server folder')

    if failures:
        for failure in failures:
            print('FAIL:', failure)
        return 1
    print(f'MCP setup page checks passed ({PAGE.relative_to(ROOT)})')
    return 0


if __name__ == '__main__':
    sys.exit(main())
