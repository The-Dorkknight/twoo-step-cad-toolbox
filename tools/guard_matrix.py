#!/usr/bin/env python3
# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""
guard_matrix — run parts through engines and settings and print one JSON line per run, to judge the volume guard,
strict outlines and the like by numbers (docs/research/LADDER_PLACEMENT.md).

    python tools/guard_matrix.py part1.stl,part2.stl classic,ladder,staged base,strict,fallback [workdir]

Parts are mesh files (comma separated); engines are engine names; configs are named below. Each run is its own process (bench.run).
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bench  # noqa: E402

CONFIGS = {"base": {"mode": "surface"},
           "noguard": {"mode": "surface", "volume_guard": "off"},
           "strict": {"mode": "surface", "strict_outlines": True},
           "fallback": {"mode": "surface", "volume_guard": "fallback"},
           "strict+fb": {"mode": "surface", "strict_outlines": True, "volume_guard": "fallback"},
           "cones": {"mode": "surface", "cone_mode": "experimental"}}


def main():
    if len(sys.argv) < 4:
        raise SystemExit(__doc__)
    parts, engines, cfgs = (a.split(",") for a in sys.argv[1:4])
    work = sys.argv[4] if len(sys.argv) > 4 else "guard_matrix_out"
    os.makedirs(work, exist_ok=True)
    for p in parts:
        name = os.path.splitext(os.path.basename(p))[0]
        for e in engines:
            for c in cfgs:
                label = f"{name}-{e}-{c}"
                r = bench.run(p, e, CONFIGS[c], work, 900, label=label)
                lp = os.path.join(work, f"{name}__{label}.log")
                text = open(lp, encoding="utf-8").read() if os.path.exists(lp) else ""
                t = re.search(r"tolerance ([\d.e-]+) mm", text)
                tol = float(t.group(1)) if t else None
                dev = r.get("max_dev")
                print(json.dumps(dict(part=name, engine=e, cfg=c, seconds=r.get("seconds"), faces=r.get("faces"),
                                      solid=r.get("solid"), facet_regions=r.get("triangle_regions"), max_dev=dev, tol=tol,
                                      dev_over_tol=round(dev / tol, 1) if dev is not None and tol else None,
                                      exact_pct=r.get("exact_area_pct"),
                                      volume_check=[l.strip().split("  ", 1)[-1] for l in text.splitlines() if "Volume check" in l or "cone recognition" in l][:2],
                                      error=r.get("error"))), flush=True)


if __name__ == "__main__":
    main()
