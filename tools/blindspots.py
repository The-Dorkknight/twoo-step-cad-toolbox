#!/usr/bin/env python3
# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""
blindspots — four meshes chosen for features the app has no special handling for (docs/research/BLINDSPOTS.md):

    python tools/blindspots.py OUTDIR
    python tools/guard_matrix.py OUTDIR/threaded_rod.stl,OUTDIR/hollow_housing.stl classic,ladder,staged base,cones

  tilted_countersink  a countersunk hole 30° off every main axis (cone recognition looks along x, y, z only)
  threaded_rod        a helical thread: a screw motion, no flat bands to find (the lathe finder rejects it)
  spur_gear           24 teeth, bore: many small flat and root faces on one extrusion
  hollow_housing      shelled box with rounded corners, inner cavity and an obround slot through the wall

Needs shapely and a boolean backend (pip install manifold3d).
"""
import os
import sys

import numpy as np
import trimesh
from shapely.geometry import Point, Polygon
from trimesh.creation import box, cylinder, extrude_polygon, revolve


def main(out):
    os.makedirs(out, exist_ok=True)
    plate = box(extents=[40, 40, 10])
    cs = revolve(np.array([[0, -12], [3, -12], [3, 2], [7, 6], [0, 6]], float), sections=96)
    cs.apply_transform(trimesh.transformations.rotation_matrix(np.radians(30), [1, 0, 0]))
    parts = {"tilted_countersink": plate.difference(cs)}
    turns, per, pitch = 6, 48, 4.0                     # a triangular ridge swept along a helix round a core
    prof = np.array([[4.0, -0.9], [5.2, -0.2], [5.2, 0.2], [4.0, 0.9]])
    verts, faces = [], []
    for i in range(turns * per + 1):
        a, z = 2 * np.pi * i / per, -12 + pitch * i / per
        verts += [[r * np.cos(a), r * np.sin(a), z + dz] for r, dz in prof]
    for i in range(turns * per):
        for j in range(4):
            a, b, c, d = i * 4 + j, i * 4 + (j + 1) % 4, (i + 1) * 4 + j, (i + 1) * 4 + (j + 1) % 4
            faces += [[a, c, b], [b, c, d]]
    ridge = trimesh.Trimesh(verts, faces, process=True)
    ridge.fill_holes()
    parts["threaded_rod"] = cylinder(radius=4, height=30, sections=64).union(ridge)
    teeth, ro, ri, pts = 24, 20, 17, []
    for t in range(teeth):
        a0, w = 2 * np.pi * t / teeth, 2 * np.pi / teeth
        pts += [((r * np.cos(a0 + f * w)), (r * np.sin(a0 + f * w))) for f, r in
                [(0.0, ri), (0.18, ri), (0.30, ro), (0.58, ro), (0.70, ri)]]
    parts["spur_gear"] = extrude_polygon(Polygon(pts).buffer(0).difference(Point(0, 0).buffer(5, resolution=32)), 8)
    rect = lambda x, y: Polygon([(-x, -y), (x, -y), (x, y), (-x, y)])           # noqa: E731
    outer = extrude_polygon(rect(25, 18).buffer(-5).buffer(5, resolution=16), 30)
    inner = extrude_polygon(rect(22, 15).buffer(-3).buffer(3, resolution=16), 24)
    inner.apply_translation([0, 0, 3])
    slot = extrude_polygon(Point(-8, 0).buffer(3, resolution=32).union(Point(8, 0).buffer(3, resolution=32))
                           .union(Polygon([(-8, -3), (8, -3), (8, 3), (-8, 3)])), 40)
    slot.apply_translation([0, 0, -5])
    parts["hollow_housing"] = outer.difference(inner).difference(slot)
    for n, m in parts.items():
        m.export(os.path.join(out, n + ".stl"))
        print(f"{n}: {len(m.faces)} triangles, closed {m.is_watertight}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "blindspots")
