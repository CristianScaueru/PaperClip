# Test fixtures manifest

Every fixture the test suites create, where it lives and how it is removed. Tests never
use a retained operator volume. The cleanup guard in `tests/fixture_guard.py` refuses
any path outside the system temporary directory, any path overlapping `/data` or the
configured `PAPERCLIP_DATA_DIR`, and any path overlapping the source tree (the repository
root), even when the checkout itself lies under the temporary directory. The guard's unit
tests in `tests/test_fixture_guard.py` run against throwaway copies, so a regression in the
guard cannot delete a real checkout.

| Fixture | Created by | Location | Cleanup |
| --- | --- | --- | --- |
| Store directory with `initialized.json` and `paperclip.sqlite3` | `tests/test_api.py`, `tests/test_task_acceptance.py`, `tests/test_integration_client.py` | `tempfile.TemporaryDirectory()` | Removed by `TemporaryDirectory` at teardown. |
| Web assets stub (`index.html`) | Same tests as above | Inside the temporary directory | Removed with its parent. |
| Child server data directory (`data/`, `web/`) | `T17Shutdown` in `tests/test_task_acceptance.py` | `tempfile.mkdtemp()` | Removed through `remove_tree` (`tests/fixture_guard.py`) by `addCleanup` in the test, after the child server has exited. |
| Forced-kill child store | `T04ForcedKill` in `tests/test_task_acceptance.py` | Inside the temporary directory | Removed with the harness directory. |
| Disposable notes and folders from the smoke script | `examples/python_client/smoke.py` | Created via the API against the target instance, names start with `Smoke <tag>` | The script deletes exactly what it created, in reverse order. It never lists or deletes existing data. |
| Real-socket test server | `RealHttpTests` in `tests/test_integration_client.py` | Loopback port chosen by the OS | Server shut down and store closed in `finally`. |

## Not fixtures

- Operator data under `/data` or `PAPERCLIP_DATA_DIR`. No test reads, writes or removes it.
- The capacity fixture (2 CPUs, 2 GiB RAM, 1 GiB free storage, 1,000 notes up to 10 KiB)
  is a measurement target for T21, not a test fixture in this repository yet.
