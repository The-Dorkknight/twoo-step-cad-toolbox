# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""Every file of the release is on RELEASE_FILES.txt. A file left off is a "leftover" to the clean-up, which moves
it aside at start-up when it is under tostep/ (texture.py was left off the 25 November 2026 zip)."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_DIRS = {"__pycache__", ".pytest_cache", ".git", "Files", "Output", "runtime", "_old_files", ".venv", "venv"}


def test_every_release_file_is_listed():
    listed = {l.strip() for l in open(os.path.join(ROOT, "RELEASE_FILES.txt"), encoding="utf-8")
              if l.strip() and not l.startswith("#")}
    missing = []
    for top in ("tostep", "tests", "docs", "tools", "benchmarks"):
        for d, ds, fs in os.walk(os.path.join(ROOT, top)):
            ds[:] = [x for x in ds if x not in SKIP_DIRS]
            for f in fs:
                if f.endswith((".pyc", ".log")):
                    continue
                rel = os.path.relpath(os.path.join(d, f), ROOT).replace(os.sep, "/")
                if rel not in listed:
                    missing.append(rel)
    assert not missing, "not on RELEASE_FILES.txt (run python -m tostep.core.tidy --write-list): " + ", ".join(missing)
