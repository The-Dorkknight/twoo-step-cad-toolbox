# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""
hardstep — a hard stop for a conversion step that does not end (0.11.4, 24 November 2026).

OpenCASCADE cannot be interrupted from inside Python, so the time ceiling inside a conversion never fires while it is
stuck (S99: its mesher refined one face without end, 30 minutes on one core, the laptop hot). A converting process
names its step and how long it has been in it in its heartbeat line; whoever started it (the app's server, or a sliced
job watching its pieces) reads that line, stops the process from outside and converts again as an exact faceted solid,
which needs none of the steps that can stick.

Steps that only check or write a result take seconds to a few minutes on any computer this runs on, so they get the
shorter limit; the fitting steps can legitimately run long on a slow computer. TOSTEP_HARD_STEP (seconds) overrides both.
"""
from __future__ import annotations

import os
import re

CHECK_S = 480.0
OTHER_S = 1800.0
CHECK_STEPS = ("checking the solid", "measuring the result", "merging faces", "writing the STEP", "verifying")
_BEAT = re.compile(r"still (.+?) \((?:(\d+):)?(\d+):(\d+) in this step")


def step_limit(step: str) -> float:
    try:
        base = float(os.environ.get("TOSTEP_HARD_STEP") or 0)
    except ValueError:
        base = 0.0
    if base > 0:
        return base
    return CHECK_S if any(k in step for k in CHECK_STEPS) else OTHER_S


def stuck_step(line: str):
    """(step name, seconds in it) from a heartbeat line, else None."""
    m = _BEAT.search(line or "")
    if not m:
        return None
    h, mi, se = int(m.group(2) or 0), int(m.group(3)), int(m.group(4))
    return m.group(1), h * 3600 + mi * 60 + se
