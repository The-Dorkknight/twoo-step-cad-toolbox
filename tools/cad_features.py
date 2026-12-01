#!/usr/bin/env python3
# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""
cad_features — write small CAD-style test meshes (one band of long triangles per surface, like a CAD export) for
docs/research/OUTSTANDING_FIXES.md:

    python tools/cad_features.py OUTDIR
    python tools/guard_matrix.py OUTDIR/countersink.stl,OUTDIR/chamfcyl.stl classic,ladder base

countersink needs a boolean backend (pip install manifold3d); it is skipped without one.
"""
import os
import sys

import numpy as np
import trimesh
from shapely.geometry import Point, Polygon
from shapely.geometry import box as sbox
from trimesh.creation import box, revolve


def main(out):
    os.makedirs(out, exist_ok=True)
    rv = lambda pts: revolve(np.array(pts, float), sections=96)          # noqa: E731
    parts = {
        "cone": rv([[0, 0], [10, 0], [0, 25]]),
        "frustum": rv([[0, 0], [10, 0], [5, 25], [0, 25]]),
        "chamfcyl": rv([[0, 0], [9, 0], [10, 1], [10, 19], [9, 20], [0, 20]]),     # 1 mm 45° chamfers
        "torus": trimesh.creation.torus(15, 4, major_sections=96, minor_sections=48),
        "filletbox": trimesh.creation.extrude_polygon(sbox(-20, -15, 20, 15).buffer(-4).buffer(4, resolution=16), 10),
        "hexnut": trimesh.creation.extrude_polygon(
            Polygon([(10 * np.cos(a), 10 * np.sin(a)) for a in np.arange(6) * np.pi / 3])
            .difference(Point(0, 0).buffer(5, resolution=24)), 8),
    }
    try:
        cs = rv([[0, -5], [3, -5], [3, 1], [7, 4.05], [0, 4.05]])              # M6-ish countersunk hole, 90°
        parts["countersink"] = box(extents=[40, 40, 8]).difference(cs)
    except Exception as e:  # noqa
        print(f"countersink skipped ({e})")
    for n, m in parts.items():
        m.export(os.path.join(out, n + ".stl"))
        print(f"{n}: {len(m.faces)} triangles, closed {m.is_watertight}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "cad_features")
