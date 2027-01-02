#!/usr/bin/env python3
"""Run the whole tests/ directory except the strict T17 shutdown test.

CI job `api` and the Compose service `api-tests` both call this script, so they run the
same selection. The strict T17 test is excluded here and runs on its own in CI job
`t17-strict-shutdown` and in its own Compose step. The script fails if that test is
renamed or removed, so it cannot drop out of coverage silently.

Usage (from the repository root): python3 tests/run_api_suite.py
"""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
# Test modules import the package as `tests.` and `api.`, so the repository root must be
# importable even though this script lives inside tests/.
sys.path.insert(0, str(HERE.parent))

STRICT_T17 = "test_task_acceptance.T17Shutdown.test_T17_new_writes_during_shutdown_receive_503_not_connection_refused"


def flatten(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from flatten(item)
        else:
            yield item


all_tests = list(flatten(unittest.defaultTestLoader.discover(str(HERE), pattern="test_*.py")))
if STRICT_T17 not in {t.id() for t in all_tests}:
    sys.exit(f"expected test missing from discovery: {STRICT_T17}")
selected = [t for t in all_tests if t.id() != STRICT_T17]
print(f"running {len(selected)} tests; {STRICT_T17} runs in its own job")
result = unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite(selected))
sys.exit(0 if result.wasSuccessful() else 1)
