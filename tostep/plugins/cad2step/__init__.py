# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""cad2step — the plugin's front door. The reading, repair and writing are in cad2step.py beside this file."""
from __future__ import annotations

from tostep.core import params as _params
from tostep.core import registry as _registry


def manifest():
    return _registry.discover().get("cad2step").m


def run(job):
    from . import cad2step
    p = _params.coerce(manifest(), job.params)
    return cad2step.convert(job.src, job.out, make_solid=bool(p["make_solid"]), repair=bool(p["repair"]),
                            sew_tol=float(p["sew_tolerance"] or 0.01), log=job.log, progress=job.progress)
