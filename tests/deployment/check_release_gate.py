#!/usr/bin/env python3
"""Checks that a failing contract check keeps the release candidate from qualifying (T20, LOC-105).

The wiring that does this:
- .github/workflows/release.yml job `qualify` calls ./.github/workflows/ci.yml;
- job `image` (build, container checks, optional publish) declares `needs: qualify`;
- in ci.yml, the gating jobs (api, repository-checks, container) have no continue-on-error,
  so any failure in them makes the called workflow fail, `qualify` fail, and `image` skip.

The T17 strict job is allowed to fail (LOC-20) and is not checked here.
This is a fixed-pattern text check: it reads only the lines above. tests/negative/run_controls.py
breaks each line on a copy and requires this checker to reject it.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RELEASE = ROOT / '.github' / 'workflows' / 'release.yml'
CI = ROOT / '.github' / 'workflows' / 'ci.yml'
GATING_JOBS = ['api', 'repository-checks', 'container']
CONTRACT_STEPS = ['tests/deployment/check_stack.py', 'tests/docs/check_task_graph.py',
                  'tests/negative/run_controls.py', 'tests/container/concurrency_checks.py --self-test']


def job_block(text, name):
    """Text of one job: from its "  name:" line to the next job line at the same indent."""
    match = re.search(rf'^  {re.escape(name)}:\n(.*?)(?=^  [A-Za-z0-9_-]+:\s*$|\Z)', text, re.MULTILINE | re.DOTALL)
    return match.group(1) if match else None


def main():
    failures = []
    release = RELEASE.read_text(encoding='utf-8')
    ci = CI.read_text(encoding='utf-8')

    qualify = job_block(release, 'qualify')
    if qualify is None:
        failures.append('release.yml has no job "qualify"')
    elif 'uses: ./.github/workflows/ci.yml' not in qualify:
        failures.append('job "qualify" must call ./.github/workflows/ci.yml')

    image = job_block(release, 'image')
    if image is None:
        failures.append('release.yml has no job "image"')
    else:
        if not re.search(r'^    needs: qualify\s*$', image, re.MULTILINE):
            failures.append('job "image" must need qualify (a failing check must stop the candidate step)')
        if 'tests/container/image_checks.sh' not in image:
            failures.append('job "image" must run tests/container/image_checks.sh on the candidate')

    for name in GATING_JOBS:
        block = job_block(ci, name)
        if block is None:
            failures.append(f'ci.yml has no job "{name}"')
        elif 'continue-on-error' in block:
            failures.append(f'gating job "{name}" must not be allowed to fail (continue-on-error found)')

    repo_checks = job_block(ci, 'repository-checks') or ''
    for step in CONTRACT_STEPS:
        if step not in repo_checks:
            failures.append(f'job "repository-checks" does not run {step}')

    if failures:
        for item in failures:
            print('FAIL', item, file=sys.stderr)
        return 1
    print('release gate wiring ok: qualify calls ci.yml, image needs qualify, gating jobs cannot soft-fail, '
          'contract and negative-control steps run in repository-checks')
    return 0


if __name__ == '__main__':
    sys.exit(main())
