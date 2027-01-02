#!/usr/bin/env python3
"""Run the example .http files and check each request's status against its Expect comment.

Standard library only. It reads the VS Code REST Client format used in this folder:

- `###` starts a request block. `# @name X` names it.
- `# Expect: 409 ...` (the comment above the request) gives the status to check. If the
  comment also says `code some_code`, the JSON body's `code` must match too.
- `@name = value` before the first block defines a variable. `{{name}}` substitutes it.
- `{{$guid}}` is a new UUID each time it appears.
- `{{name.response.headers.X}}` and `{{name.response.body.$.path}}` read an earlier named
  response. The path supports `.key`, `[n]` and one filter, `[?(@.key=='value')]`.

Usage:
    python3 examples/http/run_examples.py [--base-url URL] [FILE ...]

With no FILE, every `*.http` file in this folder runs, in name order. Without --base-url,
each file uses its own `@baseUrl`. Set --base-url to point at a different instance. The
files modify data, so run them only against an instance you control.

Exit status: 0 when every request returns its expected status, 1 on a mismatch or a failed
request, 2 when a file cannot be parsed.

Responses are not printed. Only the request line, the status and the check result are.
"""

import argparse
import json
import pathlib
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid

HERE = pathlib.Path(__file__).resolve().parent
VAR = re.compile(r'\{\{\s*([^}]+?)\s*\}\}')
EXPECT = re.compile(r'^#\s*Expect:\s*(\d{3})\b(.*)$')
CODE = re.compile(r'\bcode\s+([a-z_]+)')
FILTER = re.compile(r"^\[\?\(@\.(\w+)\s*==\s*'([^']*)'\)\]$")


class ParseError(Exception):
    pass


def parse_file(path):
    """Return (variables, blocks). Each block is a dict with name, expect, code, request, headers, body."""
    variables, blocks, current = {}, [], None
    for number, raw in enumerate(path.read_text(encoding='utf-8').splitlines(), start=1):
        line = raw.rstrip()
        if line.startswith('###'):
            current = {'line': number, 'title': line[3:].strip(), 'name': None, 'expect': None,
                       'code': None, 'request': None, 'headers': {}, 'body': [], 'in_body': False}
            blocks.append(current)
            continue
        if current is None:
            match = re.match(r'^@([A-Za-z_][\w]*)\s*=\s*(.*)$', line)
            if match:
                variables[match.group(1)] = match.group(2).strip()
            elif line.strip() and not line.startswith('#'):
                raise ParseError(f'{path.name}:{number}: unexpected line before the first ###')
            continue
        if current['request'] is None:
            if not line.strip():
                continue
            if line.startswith('#'):
                name = re.match(r'^#\s*@name\s+(\S+)', line)
                if name:
                    current['name'] = name.group(1)
                expect = EXPECT.match(line)
                if expect:
                    current['expect'] = int(expect.group(1))
                    code = CODE.search(expect.group(2))
                    current['code'] = code.group(1) if code else None
                continue
            method, _, rest = line.partition(' ')
            if method not in ('GET', 'POST', 'PUT', 'DELETE', 'PATCH', 'HEAD') or not rest.strip():
                raise ParseError(f'{path.name}:{number}: expected a request line, got {line[:60]!r}')
            current['request'] = (method, rest.strip(), number)
            continue
        if not current['in_body']:
            if not line.strip():
                current['in_body'] = True
                continue
            name, _, value = line.partition(':')
            if not value:
                raise ParseError(f'{path.name}:{number}: header line has no colon')
            current['headers'][name.strip()] = value.strip()
            continue
        current['body'].append(line)
    for block in blocks:
        if block['request'] is None:
            continue  # a heading with no request (not used here, tolerated)
        if block['expect'] is None:
            raise ParseError(f'{path.name}:{block["line"]}: request has no "# Expect:" comment above it')
        while block['body'] and not block['body'][-1].strip():
            block['body'].pop()
    return variables, [b for b in blocks if b['request'] is not None]


def json_path(document, path):
    """Evaluate the JSONPath subset used in these files. `path` starts with `.$`, for example `.$.links[?(@.rel=='next')].href`."""
    if not path.startswith('.$'):
        raise ParseError(f'unsupported JSONPath {path!r}')
    rest = path[2:]
    tokens = re.findall(r"\[\?\(@\.\w+\s*==\s*'[^']*'\)\]|\[\d+\]|\.[^.\[]+", rest)
    if ''.join(tokens) != rest:
        raise ParseError(f'unsupported JSONPath {path!r}')
    value = document
    for token in tokens:
        if token.startswith('[?'):
            key, expected = FILTER.match(token).groups()
            matches = [item for item in value if isinstance(item, dict) and item.get(key) == expected]
            if not matches:
                raise KeyError(f'no element matches {token}')
            value = matches[0]
        elif token.startswith('['):
            value = value[int(token[1:-1])]
        else:
            value = value[token[1:]]
    return value


def substitute(text, variables, responses):
    def replace(match):
        expr = match.group(1)
        if expr == '$guid':
            return str(uuid.uuid4())
        if expr in variables:
            return variables[expr]
        head, _, rest = expr.partition('.')
        if head in responses and rest:
            status, headers, body = responses[head]
            if rest.startswith('response.headers.'):
                key = rest[len('response.headers.'):]
                lowered = {k.lower(): v for k, v in headers.items()}
                if key.lower() not in lowered:
                    raise KeyError(f'{head} has no header {key}')
                return lowered[key.lower()]
            if rest.startswith('response.body'):
                return str(json_path(body, rest[len('response.body'):]))
        raise KeyError(f'unknown variable {expr}')
    return VAR.sub(replace, text)


def send(method, url, headers, body):
    data = body.encode('utf-8') if body is not None else None
    request = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return response.status, dict(response.headers.items()), response.read()
    except urllib.error.HTTPError as error:
        return error.code, dict(error.headers.items()), error.read()


def run_file(path, base_override):
    variables, blocks = parse_file(path)
    if base_override:
        variables['baseUrl'] = base_override
    responses, failures = {}, 0
    print(f'== {path.name} (base {variables.get("baseUrl", "?")})')
    for block in blocks:
        method, target, _ = block['request']
        label = block['title'] or block['name'] or method
        try:
            url = substitute(target, variables, responses)
            headers = {k: substitute(v, variables, responses) for k, v in block['headers'].items()}
            body = substitute('\n'.join(block['body']), variables, responses) if block['body'] else None
            status, response_headers, raw = send(method, url, headers, body)
        except (KeyError, IndexError, ParseError, TypeError, ValueError, urllib.error.URLError) as error:
            print(f'  FAIL  {label}: {type(error).__name__}: {error}')
            failures += 1
            break  # later steps depend on this one
        parsed = None
        if raw and 'json' in response_headers.get('Content-Type', response_headers.get('content-type', '')):
            try:
                parsed = json.loads(raw.decode('utf-8'))
            except ValueError:
                parsed = None
        if block['name']:
            responses[block['name']] = (status, response_headers, parsed)
        problem = None
        if status != block['expect']:
            problem = f'expected {block["expect"]}, got {status}'
        elif block['code'] and (not isinstance(parsed, dict) or parsed.get('code') != block['code']):
            got = parsed.get('code') if isinstance(parsed, dict) else None
            problem = f'expected code {block["code"]}, got {got}'
        if problem:
            failures += 1
            print(f'  FAIL  {method} {urllib.parse.urlsplit(url).path}  {label}: {problem}')
            break
        print(f'  ok    {status}  {method} {urllib.parse.urlsplit(url).path}  {label}')
    return failures


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--base-url', help='override @baseUrl in every file')
    parser.add_argument('files', nargs='*', help='files to run (default: every *.http here)')
    args = parser.parse_args(argv)
    files = [pathlib.Path(f) for f in args.files] or sorted(HERE.glob('*.http'))
    failures = 0
    try:
        for path in files:
            failures += run_file(path, args.base_url)
    except ParseError as error:
        print(f'PARSE ERROR: {error}', file=sys.stderr)
        return 2
    print('PASS' if failures == 0 else f'FAILED: {failures} file(s) stopped at a mismatch')
    return 0 if failures == 0 else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
