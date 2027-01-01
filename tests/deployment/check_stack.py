#!/usr/bin/env python3
"""Static contract check for the Portainer CE stack template (T19).

Reads deploy/portainer/paperclip-stack.yml as text (no YAML dependency) and fails when
a contract line is missing or has drifted: digest pinning, loopback default binding,
the external retained volume, restart cap, stop grace and health timings.

It also checks the public origin (LOC-28): PAPERCLIP_PUBLIC_ORIGIN must be set in the
stack as an exact http(s) origin, and it must equal the address the operator guide
(docs/deployment.md) tells the operator to open, marked there as a single
"**Browser address:** `...`" line. The API refuses any other browser origin, so a
disagreement here means saving fails for the operator.

Usage:
  python3 tests/deployment/check_stack.py            # template with placeholder digest allowed
  python3 tests/deployment/check_stack.py --qualified  # release: a real sha256 digest is required
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STACK = ROOT / 'deploy' / 'portainer' / 'paperclip-stack.yml'
GUIDE = ROOT / 'docs' / 'deployment.md'
QUALIFIED = '--qualified' in sys.argv

text = STACK.read_text(encoding='utf-8')
failures = []


def require(condition, message):
    if not condition:
        failures.append(message)


def has_line(pattern):
    return re.search(pattern, text, re.MULTILINE) is not None


image = re.search(r'^\s+image:\s*(\S+)\s*$', text, re.MULTILINE)
require(image is not None, 'no image line')
if image:
    ref = image.group(1)
    digest = re.fullmatch(r'ghcr\.io/cristianscaueru/paperclip@sha256:([0-9a-f]{64}|REPLACE_WITH_QUALIFIED_DIGEST)', ref)
    require(digest is not None, f'image must be a digest reference, got {ref!r}')
    if digest and QUALIFIED:
        require(digest.group(1) != 'REPLACE_WITH_QUALIFIED_DIGEST', 'release requires the qualified digest, not the placeholder')
        require(re.fullmatch(r'[0-9a-f]{64}', digest.group(1) or '') is not None, 'release requires a sha256 digest')

require(has_line(r'^\s+restart:\s*on-failure:3\s*$'), 'restart must be on-failure:3')
require(has_line(r'^\s+stop_grace_period:\s*30s\s*$'), 'stop_grace_period must be 30s')
require(has_line(r'^\s+-\s*"127\.0\.0\.1:8080:8080"\s*$'), 'default port binding must be 127.0.0.1:8080:8080')
ports = re.findall(r'^\s+-\s*"([^"]+):8080"\s*$', text, re.MULTILINE)
require(all(p.startswith('127.0.0.1') for p in ports) and ports, 'every published port must default to loopback')
require(has_line(r'^\s+-\s*paperclip-data:/data\s*$'), 'the whole /data directory must be mounted from paperclip-data')
require(has_line(r'^volumes:\s*$') and has_line(r'^\s{2}paperclip-data:\s*$'), 'top-level paperclip-data volume is missing')
require(has_line(r'^\s+external:\s*true\s*$'), 'paperclip-data must be an external volume (never created by the stack)')
require(has_line(r'^\s+name:\s*paperclip-data\s*$'), 'external volume name must be paperclip-data')
require(not re.search(r'latest', text), 'template must not reference a mutable tag')
require(not re.search(r'driver:|driver_opts', text), 'template must not create a local/anonymous volume driver')
require(has_line(r'^\s+test:\s*\["CMD",\s*"python",\s*"-c",.*/health/ready'), 'healthcheck must probe /health/ready')
require(has_line(r'^\s+interval:\s*10s\s*$'), 'healthcheck interval must be 10s')
require(has_line(r'^\s+timeout:\s*2s\s*$'), 'healthcheck timeout must be 2s')
require(has_line(r'^\s+start_period:\s*30s\s*$'), 'healthcheck start_period must be 30s')
require(has_line(r'^\s+retries:\s*3\s*$'), 'healthcheck retries must be 3')

# Public origin (LOC-28). The stack value and the guide's documented browser address must
# be the same exact origin; otherwise the API answers 403 origin_not_allowed to saves.
origin_line = re.search(r'^\s+PAPERCLIP_PUBLIC_ORIGIN:\s*(\S+)\s*$', text, re.MULTILINE)
require(origin_line is not None, 'PAPERCLIP_PUBLIC_ORIGIN must be set in the stack environment')
origin_value = origin_line.group(1).strip('"\'') if origin_line else ''
require(re.fullmatch(r'https?://[A-Za-z0-9.\-\[\]:]+', origin_value) is not None,
        f'PAPERCLIP_PUBLIC_ORIGIN must be an exact http(s) origin with no path or slash, got {origin_value!r}')

guide = GUIDE.read_text(encoding='utf-8')
documented = re.findall(r'^\*\*Browser address:\*\*\s*`([^`]+)`', guide, re.MULTILINE)
require(len(documented) == 1, 'docs/deployment.md must state exactly one "**Browser address:** `...`" line')
if len(documented) == 1:
    require(origin_value == documented[0],
            f'PAPERCLIP_PUBLIC_ORIGIN ({origin_value!r}) must equal the documented browser address ({documented[0]!r})')


def section(start, end):
    match = re.search(rf'^## {start}.*?(?=^## {end})', guide, re.MULTILINE | re.DOTALL)
    return match.group(0) if match else ''


require(section('3\\.', '4\\.') and 'PAPERCLIP_PUBLIC_ORIGIN' in section('3\\.', '4\\.'),
        'docs/deployment.md section 3 must explain PAPERCLIP_PUBLIC_ORIGIN')
require('PAPERCLIP_PUBLIC_ORIGIN' in section('7\\.', '8\\.'),
        'docs/deployment.md section 7 must explain how to change PAPERCLIP_PUBLIC_ORIGIN for LAN use')
require(re.search(r'^### .*will not save', guide, re.MULTILINE) is not None,
        'docs/deployment.md needs a troubleshooting entry for "opens but will not save"')

if failures:
    for item in failures:
        print('FAIL', item, file=sys.stderr)
    sys.exit(1)
print(f'stack template contract ok ({"qualified" if QUALIFIED else "placeholder allowed"})')
