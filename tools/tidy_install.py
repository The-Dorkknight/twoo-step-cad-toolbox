# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""Lists the files left over from an older version (after a new release was copied over the old folder) and moves
them into _old_files/ when you say yes. Nothing is deleted; your Files/, settings and logs are never touched.

    python tools/tidy_install.py          (asks first)
    python tools/tidy_install.py --yes
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tostep.core import tidy  # noqa: E402

sys.exit(tidy.main())
