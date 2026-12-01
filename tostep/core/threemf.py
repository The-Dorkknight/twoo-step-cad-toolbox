# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""
threemf — read a .3mf mesh with Python's own zip and XML readers, for when the lxml package is missing.

trimesh reads 3MF with lxml; without it every .3mf failed with "No module named 'lxml'" (0.11.6, seen on a
user's portable install). `install()` puts this reader in trimesh's place for .3mf only, and only when lxml
cannot be imported, so nothing changes where lxml is there.

Handles plain 3MF (one 3D/3dmodel.model) and project files from Bambu Studio, OrcaSlicer and PrusaSlicer
(objects in 3D/Objects/*.model, pulled in as components with p:path, each with a transform). Every build item
is placed with its transform and all are joined into one mesh, as trimesh does with force="mesh".
"""
from __future__ import annotations

import importlib.util
import posixpath
import zipfile
import xml.etree.ElementTree as ET

import numpy as np

_P = "{http://schemas.microsoft.com/3dmanufacturing/production/2015/06}path"


def _local(tag):
    return tag.rsplit("}", 1)[-1]


def _transform(text):
    """3MF transform: 12 numbers, a 3x4 matrix written column by column (m00 m01 m02 m10 ... m32)."""
    m = np.eye(4)
    if text:
        v = [float(x) for x in text.split()]
        if len(v) == 12:
            m[:3, :3] = np.array(v[:9]).reshape(3, 3).T
            m[:3, 3] = v[9:12]
    return m


class _Model:
    def __init__(self, z, name):
        self.objects = {}      # id -> ("mesh", V, F) or ("components", [(path, id, matrix)])
        self.build = []        # (path, id, matrix)
        root = ET.fromstring(z.read(name))
        for el in root.iter():
            t = _local(el.tag)
            if t == "object":
                oid = el.get("id")
                mesh = next((c for c in el if _local(c.tag) == "mesh"), None)
                comps = next((c for c in el if _local(c.tag) == "components"), None)
                if mesh is not None:
                    V, F = [], []
                    for sub in mesh:
                        st = _local(sub.tag)
                        if st == "vertices":
                            V = [(float(v.get("x")), float(v.get("y")), float(v.get("z"))) for v in sub]
                        elif st == "triangles":
                            F = [(int(f.get("v1")), int(f.get("v2")), int(f.get("v3"))) for f in sub]
                    self.objects[oid] = ("mesh", np.array(V, float).reshape(-1, 3), np.array(F, np.int64).reshape(-1, 3))
                elif comps is not None:
                    self.objects[oid] = ("components", [(c.get(_P), c.get("objectid"), _transform(c.get("transform")))
                                                        for c in comps if _local(c.tag) == "component"])
            elif t == "item":
                self.build.append((el.get(_P), el.get("objectid"), _transform(el.get("transform"))))


def read(path_or_file):
    """Vertices and faces of every printed object in the 3MF, placed and joined: (V (n,3) float, F (m,3) int)."""
    with zipfile.ZipFile(path_or_file) as z:
        names = {"/" + n.lstrip("/"): n for n in z.namelist()}
        main = next((n for n in names if n.lower() == "/3d/3dmodel.model"), None) or \
            next((n for n in names if n.lower().endswith(".model")), None)
        if main is None:
            raise ValueError("this .3mf holds no 3D model")
        models = {}

        def model(p):
            p = p or main
            if p not in models:
                if p not in names:
                    raise ValueError(f"this .3mf refers to {p}, which is not in it")
                models[p] = _Model(z, names[p])
            return models[p]

        Vs, Fs, n = [], [], 0

        def place(p, oid, m, depth=0):
            nonlocal n
            if depth > 16:
                raise ValueError("this .3mf's components nest too deep")
            obj = model(p).objects.get(oid)
            if obj is None:
                return
            if obj[0] == "mesh":
                V, F = obj[1], obj[2]
                if len(V) and len(F):
                    Vs.append(V @ m[:3, :3].T + m[:3, 3])
                    Fs.append(F + n)
                    n += len(V)
            else:
                for cp, cid, cm in obj[1]:
                    place(cp or p, cid, m @ cm, depth + 1)

        top = model(main)
        items = top.build or [(None, oid, np.eye(4)) for oid in top.objects]
        for bp, oid, m in items:
            place(bp or main, oid, m)
        if not Vs:
            raise ValueError("this .3mf holds no triangles")
        return np.vstack(Vs), np.vstack(Fs)


def _loader(file_obj, file_type=None, **kwargs):
    V, F = read(file_obj)
    return {"vertices": V, "faces": F}


def lxml_missing():
    return importlib.util.find_spec("lxml") is None


def install(force=False):
    """Use this reader for .3mf in trimesh when lxml is missing (or when forced, for the tests). True if installed."""
    if not (force or lxml_missing()):
        return False
    import trimesh.exchange.load as L
    L.mesh_loaders["3mf"] = _loader
    return True
