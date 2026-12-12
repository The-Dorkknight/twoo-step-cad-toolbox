# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""rtree.index stand-in: Property and Index with intersection(), intersection_v() and count()."""
import numpy as np
from scipy.spatial import cKDTree


class Property:
    def __init__(self, dimension=2, **kw):
        self.dimension = int(dimension)


class Index:
    def __init__(self, stream=None, properties=None, **kw):
        self.dimension = int(getattr(properties, "dimension", 2))
        d = self.dimension
        ids, boxes = [], []
        for item in (stream or ()):
            i, b = item[0], np.asarray(item[1], float).reshape(-1)
            ids.append(int(i))
            boxes.append(b)
        if boxes:
            self._b = np.vstack(boxes)
            self._ids = np.asarray(ids, np.int64)
            lo, hi = self._b[:, :d], self._b[:, d:2 * d]
            self._centre = (lo + hi) / 2.0
            self._half = float(np.linalg.norm((hi - lo) / 2.0, axis=1).max()) if len(lo) else 0.0
            self._tree = cKDTree(self._centre)
        else:
            self._b = np.zeros((0, 2 * d))
            self._ids = np.zeros(0, np.int64)
            self._tree = None
            self._half = 0.0

    def _hits(self, lo, hi):
        """Ids of boxes that overlap the query box (touching counts, as in the real package)."""
        if self._tree is None:
            return np.zeros(0, np.int64)
        d = self.dimension
        c = (lo + hi) / 2.0
        r = float(np.linalg.norm((hi - lo) / 2.0)) + self._half + 1e-12
        cand = np.asarray(self._tree.query_ball_point(c, r), np.int64)
        if not len(cand):
            return cand
        b = self._b[cand]
        ok = np.all(b[:, :d] <= hi, axis=1) & np.all(b[:, d:2 * d] >= lo, axis=1)
        return self._ids[cand[ok]]

    def intersection(self, coordinates, objects=False):
        c = np.asarray(coordinates, float).reshape(-1)
        d = self.dimension
        return iter(self._hits(c[:d], c[d:2 * d]).tolist())

    def intersection_v(self, mins, maxs):
        """All query boxes at once: (ids, counts) with the ids of box i following those of box i-1."""
        mins = np.atleast_2d(np.asarray(mins, float))
        maxs = np.atleast_2d(np.asarray(maxs, float))
        ids, counts = [], np.zeros(len(mins), np.int64)
        for k in range(len(mins)):
            h = self._hits(mins[k], maxs[k])
            ids.append(h)
            counts[k] = len(h)
        return (np.concatenate(ids) if ids else np.zeros(0, np.int64)), counts

    @property
    def bounds(self):
        """The box around every box in the tree: [mins..., maxs...]."""
        d = self.dimension
        if not len(self._b):
            return [0.0] * (2 * d)
        return np.concatenate([self._b[:, :d].min(axis=0), self._b[:, d:2 * d].max(axis=0)]).tolist()

    def count(self, coordinates):
        return len(list(self.intersection(coordinates)))

    def __len__(self):
        return len(self._ids)
