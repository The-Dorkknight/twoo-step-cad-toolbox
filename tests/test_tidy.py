# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""Leftover files after a new version is copied over an old one (tostep/core/tidy.py)."""
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from tostep.core import tidy  # noqa: E402


def _touch(root, rel, text="x"):
    p = os.path.join(root, *rel.split("/"))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w") as fh:
        fh.write(text)


class Tidy(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        for f in ("run_tostep.py", "tostep/__init__.py", "tostep/plugins/mesh2step/manifest.toml", "docs/a.md"):
            _touch(self.d, f)
        tidy.write_list(self.d)
        # what the old version left behind, and the user's own things
        for f in ("tostep/plugins/oldplug/manifest.toml", "tostep/plugins/oldplug/__init__.py", "docs/old.md",
                  "Files/S99/S99.stl", "settings.json", "runtime/work/x.json", "tostep/__pycache__/a.cpython-313.pyc",
                  "job.log"):
            _touch(self.d, f)

    def test_only_old_files_count(self):
        self.assertEqual(tidy.leftovers(self.d), ["docs/old.md", "tostep/plugins/oldplug/__init__.py",
                                                  "tostep/plugins/oldplug/manifest.toml"])

    def test_startup_moves_old_code_only_and_keeps_it(self):
        dest = tidy.at_startup(self.d, lambda s: None)
        self.assertFalse(os.path.exists(os.path.join(self.d, "tostep", "plugins", "oldplug")))
        self.assertTrue(os.path.exists(os.path.join(dest, "tostep", "plugins", "oldplug", "manifest.toml")))
        for keep in ("docs/old.md", "Files/S99/S99.stl", "settings.json", "runtime/work/x.json", "job.log"):
            self.assertTrue(os.path.exists(os.path.join(self.d, *keep.split("/"))), keep)

    def test_a_git_copy_is_left_alone(self):
        os.makedirs(os.path.join(self.d, ".git"))
        self.assertIsNone(tidy.at_startup(self.d, lambda s: None))
        self.assertTrue(os.path.exists(os.path.join(self.d, "tostep", "plugins", "oldplug", "manifest.toml")))

    def test_hand_dropped_addon_is_moved_to_the_addon_folder(self):
        _touch(self.d, "tostep/plugins/unslice/manifest.toml", 'id = "unslice"\nentry = "unslice:run"\n')
        _touch(self.d, "tostep/plugins/unslice/__init__.py")
        tidy.at_startup(self.d, lambda s: None)
        self.assertTrue(os.path.exists(os.path.join(self.d, "plugins", "unslice", "manifest.toml")))
        self.assertFalse(os.path.exists(os.path.join(self.d, "tostep", "plugins", "unslice")))

    def test_installed_addons_are_never_leftovers(self):
        _touch(self.d, "plugins/README.md")
        _touch(self.d, "plugins/unslice/manifest.toml")
        self.assertNotIn("plugins/unslice/manifest.toml", tidy.leftovers(self.d))

    def test_no_list_no_action(self):
        os.remove(os.path.join(self.d, tidy.LIST))
        self.assertEqual(tidy.leftovers(self.d), [])


if __name__ == "__main__":
    unittest.main()
