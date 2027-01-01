"""Tests for the cleanup guard (LOC-13 defect D5)."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tests.fixture_guard import UnsafeCleanup, assert_disposable, remove_tree


class CleanupGuardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.scratch = Path(self.tmp.name) / 'fixture'
        self.scratch.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def test_fresh_directory_under_temp_is_accepted_and_removed(self):
        remove_tree(self.scratch)
        self.assertFalse(self.scratch.exists())

    def test_temp_root_itself_is_refused(self):
        with self.assertRaises(UnsafeCleanup):
            assert_disposable(tempfile.gettempdir())

    def test_path_outside_temp_is_refused_and_untouched(self):
        repo_like = Path(__file__).resolve().parent
        with self.assertRaises(UnsafeCleanup):
            remove_tree(repo_like)
        self.assertTrue((repo_like / 'test_fixture_guard.py').exists())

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
