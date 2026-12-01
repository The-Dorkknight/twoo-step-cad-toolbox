# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""0.11.5 batch A (TODO.md; docs/research/BATCH_A.md): log lines before silent steps, reductions that stay closed,
"closed" judged after an STL round trip, NumPy checks and STL writer."""
import os

import numpy as np
import trimesh

from tostep.core import meshnp
from tostep.plugins.mesh2step import classic


def _noisy_sphere():
    m = trimesh.creation.icosphere(subdivisions=6, radius=20.0)
    rng = np.random.default_rng(3)
    V = m.vertices * (1 + rng.normal(0, 0.03, len(m.vertices)) / 20.0)[:, None]
    return trimesh.Trimesh(V, m.faces, process=False)


# ---------------------------------------------------------------- A4: NumPy checks, volume, STL
def test_closed_and_volume_match_trimesh():
    for m in (trimesh.creation.icosphere(3), trimesh.creation.box((3, 2, 1)), trimesh.creation.torus(5, 1)):
        assert meshnp.closed(m.vertices, m.faces) is True
        assert abs(meshnp.volume(m.vertices, m.faces) - m.volume) < 1e-9 * max(1, abs(m.volume))
    o = trimesh.creation.icosphere(3)
    o = trimesh.Trimesh(o.vertices, o.faces[:-1], process=False)            # one face off: open
    assert meshnp.closed(o.vertices, o.faces) is False
    assert meshnp.open_edges(o.vertices, o.faces) == 3
    f = trimesh.creation.icosphere(2)
    F = f.faces.copy()
    F[0] = F[0][::-1]                                                       # one face flipped: not consistently wound
    assert meshnp.closed(f.vertices, F) is False
    assert meshnp.closed(f.vertices, F, wound=False) is True                # (but every edge still used twice)


def test_stl_round_trip(tmp_path):
    m = trimesh.creation.icosphere(4, radius=7.0)
    p = str(tmp_path / "s.stl")
    meshnp.write_stl(p, m.vertices, m.faces)
    t = trimesh.load(p)
    assert len(t.faces) == len(m.faces) and t.is_watertight
    assert abs(t.volume - m.volume) < 1e-4
    V, F = meshnp.read_stl(p)
    assert meshnp.closed(V, F, weld=False) and len(V) == len(m.vertices)
    assert meshnp.stl_count(p) == len(m.faces) and meshnp.is_binary_stl(p)


def test_low_memory_loader_gives_the_same_mesh(tmp_path, monkeypatch):
    m = _noisy_sphere()
    p = str(tmp_path / "n.stl")
    m.export(p)
    a = trimesh.load(p, force="mesh", process=True)
    monkeypatch.setenv("TOSTEP_LOW_MEMORY", "1")
    b = meshnp.load_mesh(p)
    a.merge_vertices(); b.merge_vertices()
    assert a.vertices.shape == b.vertices.shape and a.faces.shape == b.faces.shape
    assert np.allclose(np.sort(a.vertices, axis=0), np.sort(b.vertices, axis=0))
    assert abs(a.volume - b.volume) < 1e-6 * abs(a.volume)


# ---------------------------------------------------------------- A3: closed means closed as an STL
def test_closed_in_memory_but_not_as_stl():
    a = trimesh.creation.box((1, 1, 1))
    b = trimesh.creation.box((1, 1, 1))
    b.apply_translation((1, 1, 0))                                          # touches a along one edge
    c = trimesh.util.concatenate([a, b])
    assert meshnp.closed(c.vertices, c.faces, weld=False)                   # two separate closed boxes in memory
    ok, pieces = meshnp.stl_closed(c.vertices, c.faces)
    assert not ok                                                           # written as an STL, the edge pinches
    # and the float32 case: two distinct float64 corners that are one float32 spot
    s = trimesh.creation.icosphere(2, radius=1000.0)
    V = np.vstack([s.vertices, s.vertices[:1] * (1 + 1e-10)])              # distinct in float64 only
    F = s.faces.copy()
    at = np.flatnonzero((F == 0).any(axis=1))[:2]                         # two of the faces round corner 0...
    F[at] = np.where(F[at] == 0, len(V) - 1, F[at])                       # ...use its twin instead
    assert not meshnp.closed(V, F, weld=False)                              # open in memory (two corners)...
    assert meshnp.closed(V, F)                                              # ...closed once read back from an STL


# ---------------------------------------------------------------- A2: reductions stay closed
def test_reduction_keeps_noisy_sphere_closed():
    import pyfqmr
    m = _noisy_sphere()
    s = pyfqmr.Simplify()
    s.setMesh(np.asarray(m.vertices, np.float64), np.asarray(m.faces, np.int32))
    s.simplify_mesh(target_count=20480, aggressiveness=5, preserve_border=True, verbose=False)
    v, f, _ = s.getMesh()
    V, F = meshnp.clean_reduced(v, f)
    assert meshnp.closed(V, F, weld=False)
    assert trimesh.Trimesh(V, F, process=False).is_watertight
    assert len(F) >= 0.99 * len(f)                                          # only a handful of faces dropped


def test_guesstimate_reduces_further_than_before():
    m = _noisy_sphere()
    tol = max(0.01, 5e-4 * float(np.linalg.norm(m.extents)))
    r = classic.reduce_within(m, 4 * tol, lambda *a: None)
    assert r.is_watertight
    # 0.11.4 stopped at 40,960: the 25 % reduction opened under process=True (BATCH_A.md)
    assert len(r.faces) <= 20480


def test_clean_reduced_drops_both_copies_of_a_doubled_face():
    m = trimesh.creation.icosphere(2)
    V = np.asarray(m.vertices)
    F = np.vstack([m.faces, m.faces[:1][:, ::-1]])                          # a sliver: face 0 doubled back
    V2, F2 = meshnp.clean_reduced(V, F)
    assert len(F2) == len(m.faces) - 1                                      # both copies gone


# ---------------------------------------------------------------- A1: log line before silent steps
def test_silent_line():
    got = []
    s = meshnp.silent(got.append, "Reducing the mesh (pyfqmr)", 3_000_000)
    assert s > 3 and len(got) == 1 and "silent until it ends" in got[0] and "3,000,000" in got[0]
    got.clear()
    meshnp.silent(got.append, "small", 10_000)
    assert not got                                                          # a quick step gets no line
    meshnp.silent(got.append, "Sewing", 20_000, "sew", "faces")
    assert got and "faces" in got[0]


def test_plain_reduce_logs_before_a_big_reduction():
    m = trimesh.creation.icosphere(subdivisions=8, radius=30)              # 1.3 M triangles
    got = []
    classic.plain_reduce(m, 150_000, got.append)
    i = next(k for k, ln in enumerate(got) if "silent until it ends" in ln)
    j = next(k for k, ln in enumerate(got) if ln.startswith("Reduced plainly"))
    assert i < j
