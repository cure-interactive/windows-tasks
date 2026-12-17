"""Filesystem behavior for the empty directory maintenance task."""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
SCRATCH_ROOT = REPOSITORY_ROOT / "__temp"
SCRIPT_PATH = REPOSITORY_ROOT / "windows-tasks.py"
SPEC = importlib.util.spec_from_file_location("windows_tasks", SCRIPT_PATH)
assert SPEC is not None and SPEC.loader is not None
WINDOWS_TASKS = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = WINDOWS_TASKS
SPEC.loader.exec_module(WINDOWS_TASKS)
PreviewChangedError = WINDOWS_TASKS.PreviewChangedError
remove_empty_directories = WINDOWS_TASKS.remove_empty_directories
scan_empty_directories = WINDOWS_TASKS.scan_empty_directories


class EmptyDirectoryTests(unittest.TestCase):
    def setUp(self) -> None:
        SCRATCH_ROOT.mkdir(exist_ok=True)
        self.fixture = tempfile.TemporaryDirectory(prefix="empty-directory-test-", dir=SCRATCH_ROOT)
        self.root = Path(self.fixture.name)
        self.assertTrue(self.root.resolve().is_relative_to(SCRATCH_ROOT.resolve()))

    def tearDown(self) -> None:
        self.fixture.cleanup()

    def test_scan_and_remove_only_empty_descendants(self) -> None:
        deepest = self.root / "chain" / "child" / "deepest"
        deepest.mkdir(parents=True)
        kept = self.root / "kept"
        kept.mkdir()
        (kept / "data.txt").write_text("keep", encoding="utf-8")

        preview = scan_empty_directories(str(self.root))
        self.assertEqual(preview.paths, (
            str(deepest), str(deepest.parent), str(deepest.parent.parent)
        ))
        result = remove_empty_directories(preview)
        self.assertEqual(result.removed, preview.paths)
        self.assertEqual(result.failed, ())
        self.assertTrue(self.root.is_dir())
        self.assertEqual((kept / "data.txt").read_text(encoding="utf-8"), "keep")

    def test_nested_git_checkout_is_not_scanned(self) -> None:
        checkout = self.root / "checkout"
        (checkout / "empty").mkdir(parents=True)
        (checkout / ".git").mkdir()
        (self.root / "ordinary-empty").mkdir()

        preview = scan_empty_directories(str(self.root))
        self.assertEqual(preview.paths, (str(self.root / "ordinary-empty"),))
        self.assertIn((str(checkout), "nested Git checkout"), preview.skipped)

    def test_changed_preview_cannot_remove_new_content(self) -> None:
        empty = self.root / "empty"
        empty.mkdir()
        preview = scan_empty_directories(str(self.root))
        (empty / "new.txt").write_text("new", encoding="utf-8")

        with self.assertRaises(PreviewChangedError):
            remove_empty_directories(preview)
        self.assertTrue((empty / "new.txt").exists())

    def test_directory_link_is_not_followed(self) -> None:
        target = self.root / "target"
        target.mkdir()
        link = self.root / "link"
        try:
            os.symlink(target, link, target_is_directory=True)
        except (OSError, NotImplementedError) as error:
            self.skipTest(f"Directory links unavailable: {error}")

        preview = scan_empty_directories(str(self.root))
        self.assertEqual(preview.paths, (str(target),))
        remove_empty_directories(preview)
        self.assertTrue(link.is_symlink())

    @unittest.skipUnless(os.name == "nt", "Windows junctions only")
    def test_junction_is_not_followed(self) -> None:
        target = self.root / "target"
        target.mkdir()
        junction = self.root / "junction"
        created = subprocess.run(
            ["cmd.exe", "/c", "mklink", "/J", str(junction), str(target)],
            capture_output=True, text=True, check=False,
        )
        if created.returncode:
            self.skipTest(f"Junctions unavailable: {created.stderr.strip()}")

        preview = scan_empty_directories(str(self.root))
        self.assertEqual(preview.paths, (str(target),))
        remove_empty_directories(preview)
        self.assertTrue(os.path.isjunction(junction))


if __name__ == "__main__":
    unittest.main()
