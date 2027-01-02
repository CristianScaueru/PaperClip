"""Tests for the cleanup guard (LOC-13 defect D5).

Every test that could reach a real deletion works on a throwaway copy of the source tree
inside a temporary directory. If the guard regresses, only that copy is removed.
"""
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from tests import fixture_guard
from tests.fixture_guard import UnsafeCleanup, assert_disposable, remove_tree

REAL_SOURCE_ROOT = fixture_guard.SOURCE_ROOT
REAL_TESTS = REAL_SOURCE_ROOT / 'tests'


class CleanupGuardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.scratch = Path(self.tmp.name) / 'fixture'
        self.scratch.mkdir()
        # A throwaway copy of the source tree, living under the temporary directory.
        self.checkout = Path(self.tmp.name) / 'checkout'
        shutil.copytree(REAL_TESTS, self.checkout / 'tests',
                        ignore=shutil.ignore_patterns('__pycache__'))
        self.copy_tests = self.checkout / 'tests'

    def tearDown(self):
        self.tmp.cleanup()

    def test_fresh_directory_under_temp_is_accepted_and_removed(self):
        remove_tree(self.scratch)
        self.assertFalse(self.scratch.exists())

    def test_temp_root_itself_is_refused(self):
        with self.assertRaises(UnsafeCleanup):
            assert_disposable(tempfile.gettempdir())

    def test_path_outside_temp_is_refused_and_untouched(self):
        # Pretend the temporary directory is the scratch folder, so the copy sits outside it.
        with patch.object(tempfile, 'gettempdir', return_value=str(self.scratch)):
            with self.assertRaises(UnsafeCleanup):
                remove_tree(self.copy_tests)
        self.assertTrue((self.copy_tests / 'test_fixture_guard.py').exists())

    def test_source_tree_under_temp_is_refused_and_untouched(self):
        # The checkout lies under the temporary directory, as when TMPDIR holds the repo.
        with patch.object(fixture_guard, 'SOURCE_ROOT', self.checkout.resolve()):
            with self.assertRaises(UnsafeCleanup):
                remove_tree(self.copy_tests)
            with self.assertRaises(UnsafeCleanup):
                remove_tree(self.checkout)  # the root, which contains the source tree
            with self.assertRaises(UnsafeCleanup):
                remove_tree(self.copy_tests / 'fixture_guard.py')  # a file in the tree
        self.assertTrue((self.copy_tests / 'test_fixture_guard.py').exists())
        self.assertTrue((self.copy_tests / 'fixture_guard.py').exists())

    def test_real_checkout_is_refused_without_deleting_anything(self):
        # Non-destructive: only the check runs, so nothing real can be removed. The temp
        # directory is set to contain the real checkout, as when TMPDIR holds the repo.
        with patch.object(tempfile, 'gettempdir', return_value=str(REAL_SOURCE_ROOT.parent)):
            with self.assertRaises(UnsafeCleanup):
                assert_disposable(REAL_TESTS)
            with self.assertRaises(UnsafeCleanup):
                assert_disposable(REAL_SOURCE_ROOT)
        self.assertTrue((REAL_TESTS / 'fixture_guard.py').exists())

    def test_default_operator_volume_is_refused(self):
        with self.assertRaises(UnsafeCleanup):
            assert_disposable('/data')
        with self.assertRaises(UnsafeCleanup):
            assert_disposable('/data/notes')

    def test_configured_operator_volume_is_refused_even_when_under_temp(self):
        volume = self.scratch / 'operator-volume'
        volume.mkdir()
        with patch.dict(os.environ, {'PAPERCLIP_DATA_DIR': str(volume)}):
            with self.assertRaises(UnsafeCleanup):
                remove_tree(volume)
            with self.assertRaises(UnsafeCleanup):
                remove_tree(self.scratch)  # a parent of the volume
            self.assertTrue(volume.exists())
