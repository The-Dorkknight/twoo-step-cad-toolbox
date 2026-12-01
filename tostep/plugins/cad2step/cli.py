# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""cad2step's command line:  tostep cad part.igs [part.step] --sew-tolerance 0.01 --no-solid"""
from __future__ import annotations

CLI_HELP = "CAD to STEP: IGES, BREP and wrapped STEP files to a clean STEP."


def add_arguments(ap):
    ap.add_argument("--no-solid", action="store_true", help="keep surfaces as they are; do not sew them into a solid")
    ap.add_argument("--no-repair", action="store_true", help="skip OpenCASCADE's shape repair")
    ap.add_argument("--sew-tolerance", type=float, default=0.01, help="mm; edges closer than this are sewn together")


def params_from_args(a, output):
    return dict(make_solid=not a.no_solid, repair=not a.no_repair, sew_tolerance=a.sew_tolerance)


def check(rep):
    if not getattr(rep, "ok", True):
        raise RuntimeError("conversion failed")
