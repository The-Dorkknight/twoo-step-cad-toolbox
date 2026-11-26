# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""The slice-and-stitch test bench. See tostep/plugins/mesh2step/slicebench.py."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tostep.plugins.mesh2step.slicebench import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
