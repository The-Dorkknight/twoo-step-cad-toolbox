# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""A small stand-in for the `rtree` package, for the browser build only (Pyodide has no libspatialindex).

trimesh uses an R-tree for one job: which triangles' boxes overlap this box (nearest-point and ray queries).
This answers the same question with a SciPy KD-tree over the box centres and an exact overlap filter, so the
answers are the same ones the real package gives. Only what trimesh calls is here."""
from . import index  # noqa: F401
__version__ = "0.0-twoo-shim"
