"""Cleanup guard for test fixtures (LOC-13 defect D5).

Tests may delete only directories they created inside the system temporary directory.
The guard refuses operator volume paths: the configured PAPERCLIP_DATA_DIR and the
conventional container volume /data, including anything inside or around them. It also
refuses the source tree (the repository root this module belongs to), wherever that
checkout sits, including when the checkout itself lies under the temporary directory.
It never deletes on its own; callers use remove_tree(), which checks first.
"""
import os
from pathlib import Path
import shutil
import tempfile

OPERATOR_VOLUME_DEFAULT = Path('/data')
# The checkout this module belongs to. Tests may patch it to point at a throwaway copy.
SOURCE_ROOT = Path(__file__).resolve().parent.parent


class UnsafeCleanup(RuntimeError):
    """Raised instead of deleting a path that is not a disposable test directory."""


def _related(target, other):
    return target == other or target.is_relative_to(other) or other.is_relative_to(target)


def assert_disposable(path):
    target = Path(path).resolve()
    temp = Path(tempfile.gettempdir()).resolve()
    if target == temp or not target.is_relative_to(temp):
        raise UnsafeCleanup(f'refusing to clean {target}: not inside the temporary test directory')
    operator = [OPERATOR_VOLUME_DEFAULT]
    configured = os.environ.get('PAPERCLIP_DATA_DIR')
    if configured:
        operator.append(Path(configured))
    for volume in operator:
        if _related(target, volume.resolve()):
            raise UnsafeCleanup(f'refusing to clean {target}: it overlaps an operator volume')
    source = Path(SOURCE_ROOT).resolve()
    if _related(target, source):
        raise UnsafeCleanup(f'refusing to clean {target}: it overlaps the source tree {source}')
    return target


def remove_tree(path):
    shutil.rmtree(assert_disposable(path))
