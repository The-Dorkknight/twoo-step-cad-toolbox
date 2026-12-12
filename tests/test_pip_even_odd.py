# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""0.12.7: tostep/core/pip_even_odd.py replaces matplotlib.path (which only ever arrived through VTK).

The reference below is matplotlib's own rule written out point by point (its `point_in_path_impl`), so the vectorised code is
held to the answers matplotlib gave, including for points sitting exactly on an outline, which a grid of samples hits often.
"""
from __future__ import annotations

import ast
import os
import unittest

import numpy as np

from tostep.core.pip_even_odd import contains_grid, contains_points

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def reference(poly, q):
    """matplotlib's crossing rule, one point at a time."""
    inside = False
    n = len(poly)
    for k in range(n):
        x0, y0 = poly[k]
        x1, y1 = poly[(k + 1) % n]
        f1 = y1 >= q[1]
        if (y0 >= q[1]) != f1 and ((y1 - q[1]) * (x0 - x1) >= (x1 - q[0]) * (y0 - y1)) == f1:
            inside = not inside
    return inside


def star(rng, n):
    a = np.sort(rng.random(n)) * 2 * np.pi
    r = 0.3 + 0.2 * rng.random(n)
    return np.c_[0.5 + r * np.cos(a), 0.5 + r * np.sin(a)]


def grid(nu, nv):
    us, vs = np.linspace(0, 1, nu), np.linspace(0, 1, nv)
    uu, vv = np.meshgrid(us, vs, indexing="ij")
    return us, vs, np.c_[uu.ravel(), vv.ravel()]


class PointInPolygon(unittest.TestCase):
    def check(self, poly, nu=23, nv=31):
        us, vs, Q = grid(nu, nv)
        ref = np.array([reference(poly, q) for q in Q])
        self.assertTrue(np.array_equal(contains_points(poly, Q), ref), "contains_points differs")
        self.assertTrue(np.array_equal(contains_grid(poly, us, vs).ravel(), ref), "contains_grid differs")

    def test_random_outlines_and_self_crossing_ones(self):
        rng = np.random.default_rng(3)
        for _ in range(25):
            self.check(star(rng, int(rng.integers(3, 80))))
        for _ in range(15):
            self.check(rng.random((int(rng.integers(3, 40)), 2)))

    def test_outlines_lying_exactly_on_the_grid(self):
        """A face's outline is usually its parameter bounds, so samples land on it: the answer must be matplotlib's."""
        for pts in ([[0, 0], [1, 0], [1, 1], [0, 1]], [[0, 0], [0, 1], [1, 1], [1, 0]],
                    [[0, 0], [1, 0], [1, .5], [.5, .5], [.5, 1], [0, 1]], [[.5, 0], [1, .5], [.5, 1], [0, .5]],
                    [[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]], [[0, 0], [0, 0], [1, 0], [1, 1], [1, 1], [0, 1]]):
            self.check(np.array(pts, float))

    def test_holes_by_xor_and_axes_either_way_round(self):
        rng = np.random.default_rng(5)
        outer, hole = star(rng, 60) * 8 - 3, star(rng, 25) * 3
        us, vs = np.linspace(-3, 5, 41), np.linspace(10, 2, 37)           # v runs downwards
        uu, vv = np.meshgrid(us, vs, indexing="ij")
        Q = np.c_[uu.ravel(), vv.ravel()]
        want = np.array([reference(outer, q) ^ reference(hole + [0, 4], q) for q in Q])
        got = contains_grid(outer, us, vs) ^ contains_grid(hole + [0, 4], us, vs)
        self.assertTrue(np.array_equal(got.ravel(), want))

    def test_degenerate_input(self):
        self.assertEqual(contains_points(np.zeros((2, 2)), np.zeros((3, 2))).tolist(), [False] * 3)
        self.assertEqual(contains_grid(np.zeros((2, 2)), [0, 1], [0, 1]).shape, (2, 2))
        self.assertEqual(contains_points(star(np.random.default_rng(1), 9), np.zeros((0, 2))).shape, (0,))

    def test_memory_stays_bounded_on_a_big_outline(self):
        """5,000 edges x 20,000 points at once would be 100 million cells; the budget keeps each step small."""
        rng = np.random.default_rng(2)
        poly = star(rng, 5000)
        Q = rng.random((20000, 2))
        self.assertTrue(np.array_equal(contains_points(poly, Q, budget=100_000), contains_points(poly, Q)))

    def test_matches_matplotlib_when_it_happens_to_be_installed(self):
        try:
            from matplotlib.path import Path
        except ImportError:
            self.skipTest("matplotlib is not installed (it is no longer needed)")
        rng = np.random.default_rng(9)
        for _ in range(20):
            poly = star(rng, int(rng.integers(3, 200)))
            us, vs, Q = grid(40, 40)
            self.assertTrue(np.array_equal(contains_grid(poly, us, vs).ravel(), Path(poly).contains_points(Q)))


class NoHiddenDependencies(unittest.TestCase):
    def test_the_app_does_not_import_matplotlib(self):
        """matplotlib is not in requirements.txt; it only used to arrive through VTK. Nothing in tostep/ may import it."""
        offenders = []
        for base, _, files in os.walk(os.path.join(ROOT, "tostep")):
            for f in files:
                if not f.endswith(".py"):
                    continue
                path = os.path.join(base, f)
                with open(path, encoding="utf-8") as fh:
                    try:
                        tree = ast.parse(fh.read())
                    except SyntaxError:
                        continue
                for node in ast.walk(tree):
                    names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                        [node.module or ""] if isinstance(node, ast.ImportFrom) else []
                    if any(n == "matplotlib" or n.startswith("matplotlib.") for n in names):
                        offenders.append(os.path.relpath(path, ROOT))
        self.assertEqual(offenders, [], "imports matplotlib, which requirements.txt does not install")


if __name__ == "__main__":
    unittest.main()
