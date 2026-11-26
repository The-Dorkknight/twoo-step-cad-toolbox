# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""(0.11.4) Shallow seam lines (seams.py) and the slit that keeps them through the reduction (classic._slit).

The test part is a dense tube made of two half-shells whose parting line stands out as a shallow ridge on both sides
(like the author's S99 grip): both seams must be found, along the tube, and nothing on a plain tube."""
import os
import sys
import unittest

import numpy as np
import trimesh

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from tostep.plugins.mesh2step import classic as c, seams  # noqa: E402


def _tube(seam_height=0.0, R=7.0, L=40.0, n_round=240, n_long=160, noise=0.0, seed=1):
    """A closed tube along x, its surface lifted by `seam_height` in a narrow ridge at +90 and -90 degrees."""
    th = np.linspace(0, 2 * np.pi, n_round, endpoint=False)
    xs = np.linspace(0, L, n_long)
    r = np.full(n_round, R)
    for c0 in (np.pi / 2, -np.pi / 2):
        d = np.angle(np.exp(1j * (th - c0)))
        r = r + seam_height * np.exp(-(d * R / 0.35) ** 2)          # a ridge about 0.7 mm wide
    rng = np.random.default_rng(seed)
    V = []
    for x in xs:
        rr = r + (rng.normal(0, noise, n_round) if noise else 0.0)
        V.append(np.c_[np.full(n_round, x), rr * np.cos(th), rr * np.sin(th)])
    V = np.vstack(V)
    F = []
    for i in range(n_long - 1):
        for j in range(n_round):
            a, b = i * n_round + j, i * n_round + (j + 1) % n_round
            c_, d = a + n_round, b + n_round
            F += [[a, b, d], [a, d, c_]]
    m = trimesh.Trimesh(V, np.array(F), process=True)
    m.fill_holes()
    return m


def _found(m, crease=21.0):
    adj = m.face_adjacency
    ang = np.degrees(m.face_adjacency_angles)
    mask = seams.detect(m.vertices, m.faces, adj, ang, crease)
    E = seams.shared_edges(m.faces, adj)[mask]
    return mask, E


class Seams(unittest.TestCase):
    def test_both_seams_of_a_two_shell_tube_are_found(self):
        m = _tube(seam_height=0.08, noise=0.004)
        mask, E = _found(m)
        self.assertTrue(mask.any())
        mid = m.vertices[E].mean(1)
        ang = np.degrees(np.arctan2(mid[:, 2], mid[:, 1]))
        on = (np.abs(np.abs(ang) - 90) < 15)
        self.assertGreater(on.mean(), 0.9)                       # on the seams, not elsewhere
        self.assertTrue((ang[on] > 0).any() and (ang[on] < 0).any())   # both sides
        span = np.ptp(mid[on & (ang > 0), 0])
        self.assertGreater(span, 25.0)                           # along most of the 40 mm tube

    def test_a_plain_tube_has_none(self):
        mask, _ = _found(_tube(seam_height=0.0, noise=0.004))
        self.assertFalse(mask.any())

    def test_cad_meshes_without_seams_have_none(self):
        """(seam lines on CAD meshes) a coarse cylinder's facet rows run between exactly flat facets: not seams"""
        parts = [trimesh.creation.cylinder(radius=10, height=30, sections=n).subdivide_to_size(1.0) for n in (24, 48, 96)]
        parts += [trimesh.creation.icosphere(subdivisions=5, radius=15),
                  trimesh.creation.box(extents=[40, 30, 20]).subdivide_to_size(1.0),
                  trimesh.load(os.path.join(ROOT, "tests", "data", "knob_plain.stl"), force="mesh"),
                  _tube(0.0, noise=0.0)]
        for m in parts:
            mask, _ = _found(m, crease=30.0)
            self.assertFalse(mask.any(), f"{len(m.faces)} triangles")

    def test_a_cad_parting_ridge_is_found(self):
        mask, E = _found(_tube(seam_height=0.08, noise=0.0), crease=30.0)
        self.assertTrue(mask.any())

    def test_the_slit_cuts_and_rejoins(self):
        # a slit along a seam turns the seam into a border; merging by coordinates joins it again
        m = _tube(seam_height=0.08)
        mask, E = _found(m)
        v, f = c._slit(np.asarray(m.vertices), np.asarray(m.faces), np.arange(len(m.vertices)),
                       {(min(a, b), max(a, b)) for a, b in E})
        self.assertGreater(len(v), len(m.vertices))                    # cut open: the seam's points doubled
        border = lambda t: int(np.sum(np.unique(np.sort(t.edges, axis=1), axis=0, return_counts=True)[1] == 1))  # noqa
        self.assertGreater(border(trimesh.Trimesh(v, f, process=False)), border(m))
        back = trimesh.Trimesh(v, f, process=True)                       # joined again by coordinates
        self.assertEqual(len(back.vertices), len(m.vertices))
        self.assertEqual(border(back), border(m))


if __name__ == "__main__":
    unittest.main()
