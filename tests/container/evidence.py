#!/usr/bin/env python3
"""CI build evidence for the container job (T20, LOC-105).

  write     record one CI build of the image into EVIDENCE/evidence.json: the source revision,
            the image ID of the CI build, Docker and Python versions, the pinned base images
            and requirements, the fixtures used, and the outcome of every check printed by
            tests/container/image_checks.sh. Exits non-zero unless every check passed.
  validate  apply the same pass rule to a saved log (used by tests/negative/run_controls.py as
            the negative control: a log with one FAIL line must be rejected).

The image ID recorded here is the content digest of the image built in this CI job from this
revision. It is NOT a published release digest. A published digest exists only after a manual
release-candidate run with publish: true, and docs/deployment.md records it. The evidence file
says so in its "digest_note" field.

Usage:
  python3 -I tests/container/evidence.py write --image paperclip:ci --revision SHA \
      --evidence-dir DIR --outcome success|failure|cancelled|skipped
  python3 -I tests/container/evidence.py validate LOG --outcome success
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIGEST_NOTE = ('The image ID is the content digest of the image built by this CI job from this revision. '
               'It is not a published release digest; that comes only from a manual release-candidate run '
               'with publish: true and is recorded in docs/deployment.md.')
LOG_NAME = 'image-checks.log'


def docker(*args):
    return subprocess.run(['docker', *args], capture_output=True, text=True, check=True).stdout.strip()


def parse_checks(log_text):
    checks = []
    for line in log_text.splitlines():
        if line.startswith('PASS '):
            checks.append({'result': 'PASS', 'check': line[5:]})
        elif line.startswith('FAIL'):
            checks.append({'result': 'FAIL', 'check': line[5:].strip()})
    return checks


def validate_problems(log_text, outcome):
    problems = []
    if outcome != 'success':
        problems.append(f'image checks did not all pass (job outcome {outcome!r})')
    checks = parse_checks(log_text)
    failed = [c['check'] for c in checks if c['result'] == 'FAIL']
    problems += [f'check failed: {text}' for text in failed]
    if not any(c['result'] == 'PASS' for c in checks):
        problems.append('no PASS line in the image checks log')
    return problems


def base_images():
    text = (ROOT / 'Dockerfile').read_text(encoding='utf-8')
    found = dict(re.findall(r'^ARG ((?:NODE|PYTHON)_IMAGE)=(\S+)$', text, re.MULTILINE))
    if set(found) != {'NODE_IMAGE', 'PYTHON_IMAGE'}:
        raise SystemExit('Dockerfile must pin NODE_IMAGE and PYTHON_IMAGE with ARG lines')
    return found


def requirements():
    lines = (ROOT / 'requirements.txt').read_text(encoding='utf-8').splitlines()
    return [line.strip() for line in lines if line.strip() and not line.startswith('#')]


def write(args):
    evidence_dir = Path(args.evidence_dir)
    log_path = evidence_dir / LOG_NAME
    log_text = log_path.read_text(encoding='utf-8') if log_path.exists() else ''
    state_path = evidence_dir / 'concurrency.json'
    state = json.loads(state_path.read_text(encoding='utf-8')) if state_path.exists() else None
    checks = parse_checks(log_text)
    problems = validate_problems(log_text, args.outcome)

    record = {
        'sourceRevision': args.revision,
        'image': {
            'reference': args.image,
            'imageId': docker('image', 'inspect', '--format', '{{.Id}}', args.image),
            'repoDigests': json.loads(docker('image', 'inspect', '--format', '{{json .RepoDigests}}', args.image)),
            'digest_note': DIGEST_NOTE,
        },
        'versions': {
            'dockerServer': docker('version', '--format', '{{.Server.Version}}'),
            'imagePython': docker('run', '--rm', args.image, 'python', '--version'),
            'imageWaitress': docker('run', '--rm', args.image, 'python', '-c',
                                    'import importlib.metadata as m; print(m.version("waitress"))'),
            'baseImages': base_images(),
            'requirements': requirements(),
        },
        'fixtures': {
            'containerChecks': [
                'disposable named volumes created and removed by tests/container/image_checks.sh',
                '1 MiB tmpfs bind mount for the 507 check (passwordless sudo on the runner)',
            ],
            'concurrency': None if state is None else {
                'creates': len(state['creates']),
                'idempotencyReplays': len(state['replays']),
                'staleEtagEdits': len(state['edit'].get('results', [])),
                'folderRaces': len(state['races']),
            },
        },
        'checks': checks,
        'jobOutcome': args.outcome,
        'problems': problems,
    }
    out = evidence_dir / 'evidence.json'
    out.write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')
    print(f'wrote {out}: {len(checks)} check lines, {len(problems)} problem(s)')
    for item in problems:
        print('FAIL', item, file=sys.stderr)
    return 1 if problems else 0


def validate(args):
    text = Path(args.log).read_text(encoding='utf-8')
    problems = validate_problems(text, args.outcome)
    for item in problems:
        print('FAIL', item, file=sys.stderr)
    return 1 if problems else 0


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='command', required=True)
    w = sub.add_parser('write')
    w.add_argument('--image', required=True)
    w.add_argument('--revision', required=True)
    w.add_argument('--evidence-dir', required=True)
    w.add_argument('--outcome', required=True)
    v = sub.add_parser('validate')
    v.add_argument('log')
    v.add_argument('--outcome', required=True)
    args = parser.parse_args(argv)
    return write(args) if args.command == 'write' else validate(args)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
