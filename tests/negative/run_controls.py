#!/usr/bin/env python3
"""Negative controls for the repository checks (T20, LOC-105).

A check that can never fail proves nothing. For each control below this script:

1. copies the repository (without .git, node_modules or web/) into a fresh temporary
   directory;
2. runs the real checker on the unmodified copy and requires exit 0 (baseline);
3. breaks one contract in the copy, runs the same checker and requires a non-zero exit
   with the expected message.

The checkers are run from the copy, so each one reads its own copy of the tree. The
concurrency checker's own negative control is its --self-test mode. Image-level checks
(tests/container/image_checks.sh) need a Docker daemon; their failure paths are forced
by the script itself (uninitialized volume, read-only volume, three-restart limit, full
volume) and are not duplicated here.

Exit status is 0 only when every baseline passes and every injected break is detected.
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
IGNORE = shutil.ignore_patterns('.git', 'node_modules', '__pycache__', 'web', 'test-results', 'playwright-report', 'dist')


def replace_once(path, old, new):
    text = path.read_text(encoding='utf-8')
    if text.count(old) != 1:
        raise SystemExit(f'control setup: {old!r} must occur exactly once in {path.name}, found {text.count(old)}')
    path.write_text(text.replace(old, new), encoding='utf-8')


def break_stack_restart(copy):
    replace_once(copy / 'deploy/portainer/paperclip-stack.yml', 'restart: on-failure:3', 'restart: always')


def break_stack_loopback(copy):
    replace_once(copy / 'deploy/portainer/paperclip-stack.yml', '"127.0.0.1:8080:8080"', '"0.0.0.0:8080:8080"')


def break_link(copy):
    with open(copy / 'docs/tasks/README.md', 'a', encoding='utf-8') as f:
        f.write('\n[negative control](does-not-exist.md)\n')


def break_cycle(copy):
    # T02 -> T21 -> T20 -> T18 -> ... -> T03 -> T02 closes a cycle; README is changed too so
    # the only reported problem is the cycle itself.
    replace_once(copy / 'docs/tasks/T02-tooling.md', '[T01](T01-decisions.md).', '[T01](T01-decisions.md), [T21](T21-release-verification.md).')
    text = (copy / 'docs/tasks/README.md').read_text(encoding='utf-8')
    # The T02 row is matched whatever its tick box says: the tick follows T02's own status.
    label = '[T02 — Establish module boundaries and reproducible tooling](T02-tooling.md) | [T01](T01-decisions.md) |'
    found = [mark for mark in ('[ ]', '[x]') if text.count(f'| {mark} | {label}') == 1]
    if len(found) != 1:
        raise SystemExit('control setup: README row for T02 not found')
    old = f'| {found[0]} | {label}'
    new = old.replace('[T01](T01-decisions.md) |', '[T01](T01-decisions.md), [T21](T21-release-verification.md) |')
    (copy / 'docs/tasks/README.md').write_text(text.replace(old, new), encoding='utf-8')


def break_missing_prerequisite(copy):
    replace_once(copy / 'docs/tasks/T05-validation.md', '[T02](T02-tooling.md).', '[T99](T99-missing.md).')


def break_gate_needs(copy):
    replace_once(copy / '.github/workflows/release.yml', '    needs: qualify\n', '')


def break_gate_soft_fail(copy):
    replace_once(copy / '.github/workflows/ci.yml',
                 '  repository-checks:\n    name: Markdown links and deployment template contract\n    runs-on: ubuntu-24.04\n',
                 '  repository-checks:\n    name: Markdown links and deployment template contract\n    runs-on: ubuntu-24.04\n    continue-on-error: true\n')


def break_gate_contract_step(copy):
    replace_once(copy / '.github/workflows/ci.yml', 'python3 tests/deployment/check_stack.py', 'true')


def break_dashboard_uid(copy):
    replace_once(copy / 'observability/grafana/dashboards/storage.json',
                 '"uid": "paperclip-storage"', '"uid": "paperclip-api-overview"')


def break_dashboard_metric(copy):
    replace_once(copy / 'observability/grafana/dashboards/notes-activity.json',
                 'paperclip_notes_count', 'paperclip_notes_made')


CONTROLS = [
    # (label, checker path, expected message in its output, break function or None for baseline-only)
    ('stack contract: restart cap', 'tests/deployment/check_stack.py', 'restart must be on-failure:3', break_stack_restart),
    ('stack contract: loopback-only binding', 'tests/deployment/check_stack.py', 'loopback', break_stack_loopback),
    ('documentation links: broken relative link', 'tests/docs/check_links.py', 'missing target', break_link),
    ('task graph: deliberate prerequisite cycle', 'tests/docs/check_task_graph.py', 'prerequisite cycle', break_cycle),
    ('task graph: prerequisite that does not exist', 'tests/docs/check_task_graph.py', 'T99 does not exist', break_missing_prerequisite),
    ('release gate: image job no longer needs qualify', 'tests/deployment/check_release_gate.py', 'must need qualify', break_gate_needs),
    ('release gate: gating job allowed to fail', 'tests/deployment/check_release_gate.py', 'must not be allowed to fail', break_gate_soft_fail),
    ('release gate: contract step removed from repository-checks', 'tests/deployment/check_release_gate.py', 'does not run tests/deployment/check_stack.py', break_gate_contract_step),
    ('dashboards: duplicate dashboard uid', 'tests/observability/check_dashboards.py', 'is already used by', break_dashboard_uid),
    ('dashboards: metric the app does not emit', 'tests/observability/check_dashboards.py', 'which the app does not emit', break_dashboard_metric),
]
BASELINES = [
    ('stack contract', 'tests/deployment/check_stack.py'),
    ('documentation links', 'tests/docs/check_links.py'),
    ('task graph', 'tests/docs/check_task_graph.py'),
    ('release gate wiring', 'tests/deployment/check_release_gate.py'),
    ('dashboards', 'tests/observability/check_dashboards.py'),
]


def run(copy, script):
    return subprocess.run([sys.executable, '-I', str(copy / script)], capture_output=True, text=True, cwd=copy)


def evidence_controls():
    """Negative controls for the CI build evidence validator (tests/container/evidence.py).

    It runs without Docker: the validator only reads a log and the job outcome. A log with one
    FAIL line must be rejected, and a clean log must be rejected when the job did not succeed.
    """
    problems = []
    script = ROOT / 'tests/container/evidence.py'
    with tempfile.TemporaryDirectory(prefix='pc-evidence-') as tmp:
        clean = Path(tmp) / 'clean.log'
        clean.write_text('PASS image runs as 10001:10001\nPASS concurrent writes before restart\n', encoding='utf-8')
        broken = Path(tmp) / 'broken.log'
        broken.write_text('PASS image runs as 10001:10001\nFAIL concurrent writes broke an invariant\n', encoding='utf-8')

        def validate(log, outcome):
            return subprocess.run([sys.executable, '-I', str(script), 'validate', str(log), '--outcome', outcome],
                                  capture_output=True, text=True)

        ok = validate(clean, 'success')
        if ok.returncode != 0:
            problems.append(f'evidence validator rejected a clean log: {ok.stderr.strip()}')
        bad = validate(broken, 'success')
        if bad.returncode == 0:
            problems.append('control not detected: evidence validator accepted a log with a FAIL line')
        elif 'check failed: concurrent writes broke an invariant' not in bad.stderr:
            problems.append(f'evidence control failed without the expected message: {bad.stderr.strip()}')
        else:
            print('PASS control detected: evidence validator rejects a FAIL line')
        if validate(clean, 'failure').returncode == 0:
            problems.append('control not detected: evidence validator accepted a failed job outcome')
        else:
            print('PASS control detected: evidence validator rejects a failed job outcome')
    return problems


def main():
    failures = []
    with tempfile.TemporaryDirectory(prefix='pc-controls-') as tmp:
        base = Path(tmp) / 'base'
        shutil.copytree(ROOT, base, ignore=IGNORE)
        for label, script in BASELINES:
            result = run(base, script)
            if result.returncode != 0:
                failures.append(f'baseline {label} failed on the unmodified tree: {result.stderr.strip()}')
            else:
                print(f'PASS baseline {label}: {result.stdout.strip()}')
        for index, (label, script, expected, breaker) in enumerate(CONTROLS):
            copy = Path(tmp) / f'control{index}'
            shutil.copytree(base, copy)
            breaker(copy)
            result = run(copy, script)
            output = result.stdout + result.stderr
            if result.returncode == 0:
                failures.append(f'control not detected: {label}')
            elif expected not in output:
                failures.append(f'control {label}: failed, but not with the expected message {expected!r}: {output.strip()}')
            else:
                print(f'PASS control detected: {label} (exit {result.returncode}, {expected!r})')
    failures += evidence_controls()
    if failures:
        for item in failures:
            print('FAIL', item, file=sys.stderr)
        return 1
    print(f'all {len(BASELINES)} baselines pass and all {len(CONTROLS)} injected breaks are detected')
    return 0


if __name__ == '__main__':
    sys.exit(main())
