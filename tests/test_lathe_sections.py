# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""(0.11.4) The lathe search, section by section (rough._axis_sections). On the author's S99 scan one axis was fitted
to the whole tip end; the fat grip dominated it and the thin tip, round to 0.015 mm about its own axis, sat 0.1 mm
off that one, so almost nothing was claimed and the tip came out as freeform patches ("porridge-y")."""
import os
import sys
import time
import unittest

import numpy as np
import trimesh

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from tostep.plugins.mesh2step import classic as c, rough as r  # noqa: E402


def _cyl(R, L, x0, off):
    m = trimesh.creation.cylinder(radius=R, height=L, sections=96)
    m.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 1, 0]))
    m.apply_translation([x0 + L / 2, off, 0])
    return m.subdivide_to_size(2.5)


class Sections(unittest.TestCase):
    def setUp(self):
        # a stepped shaft whose thin end is 0.15 mm off the thick part's axis (five times the tolerance)
        m = trimesh.util.concatenate([_cyl(7, 50, 0, 0), _cyl(2, 30, 50, 0.15)])
        self.ctx = c.MeshCtx(m)
        ids = np.arange(self.ctx.nF)
        self.ids = ids[np.abs(self.ctx.N[ids, 0]) < 0.5]
        self.small = self.ids[self.ctx.C[self.ids, 0] > 50]
        self.big = self.ids[self.ctx.C[self.ids, 0] < 50]

    def test_one_axis_misses_the_offset_end(self):
        g = r._one_revolve(self.ctx, self.ids, 0.03)
        claimed = 0.0 if g is None else np.isin(self.small, g[0]).mean()
        self.assertLess(claimed, 0.2)

    def test_sections_claim_both(self):
        t = time.time()
        out, _rest = r.find_revolves(self.ctx, self.ids, 0.03)
        got = np.concatenate([f for f, _ in out])
        self.assertGreater(np.isin(self.small, got).mean(), 0.9)
        self.assertGreater(np.isin(self.big, got).mean(), 0.9)
        self.assertLess(time.time() - t, 60)

    def test_a_plain_cylinder_is_not_cut(self):
        ctx = c.MeshCtx(_cyl(5, 40, 0, 0))
        ids = np.arange(ctx.nF)
        ids = ids[np.abs(ctx.N[ids, 0]) < 0.5]
        self.assertEqual(r._axis_sections(ctx, ids, 0.03), [])


if __name__ == "__main__":
    unittest.main()
