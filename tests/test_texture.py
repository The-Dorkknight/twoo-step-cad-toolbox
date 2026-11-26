# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""Surface texture option (texture.py): a stippled patch on a cylinder is covered at its peaks, a vent next to it and
the plain surface are not touched, and 'off' changes nothing."""
import numpy as np
import pytest

trimesh = pytest.importorskip("trimesh")

from tostep.plugins.mesh2step import texture  # noqa: E402

R, L_, AMP, LAM = 10.0, 40.0, 0.3, 1.5


def _grip(el=0.2, seed=1):
    nt = int(2 * np.pi * R / el); nz = int(L_ / el) + 1
    th = np.linspace(0, 2 * np.pi, nt, endpoint=False); z = np.linspace(0, L_, nz)
    T, Z = np.meshgrid(th, z, indexing="ij")
    ang = np.angle(np.exp(1j * T)); s = ang * R
    h = np.zeros_like(T)
    tex = (Z > 5) & (Z < 25) & (np.abs(ang) < np.radians(100))
    h[tex] = AMP * np.maximum(0, np.cos(2 * np.pi * Z / LAM) * np.cos(2 * np.pi * s / LAM))[tex]
    vent = (Z > 29) & (Z < 36) & (np.abs(ang) < np.radians(20))
    h[vent] = -1.0
    h += np.random.default_rng(seed).normal(0, 0.01, h.shape)
    r = R + h
    P = np.c_[(r * np.cos(T)).ravel(), (r * np.sin(T)).ravel(), Z.ravel()]
    idx = np.arange(nt * nz).reshape(nt, nz); i1 = np.roll(idx, -1, 0)
    a, b, c, d = idx[:, :-1], i1[:, :-1], i1[:, 1:], idx[:, 1:]
    F = np.vstack([np.c_[a.ravel(), b.ravel(), c.ravel()], np.c_[a.ravel(), c.ravel(), d.ravel()]])
    c0 = len(P); P = np.vstack([P, [0, 0, 0], [0, 0, L_]])
    F = np.vstack([F, np.c_[np.full(nt, c0), np.roll(idx[:, 0], -1), idx[:, 0]],
                   np.c_[np.full(nt, c0 + 1), idx[:, -1], np.roll(idx[:, -1], -1)]])
    m = trimesh.Trimesh(P, F, process=True)
    m.fix_normals()
    return m


@pytest.fixture(scope="module")
def grip():
    m = _grip()
    out = texture.apply(m, 0.03, "peaks", lambda s: None)
    return m, out


def test_off_changes_nothing():
    m = _grip(el=0.4)
    assert texture.apply(m, 0.03, "off", lambda s: None) is m


def test_skin_at_peaks(grip):
    m, out = grip
    assert out is not m and "texture" in out.metadata
    V0 = np.asarray(m.vertices); V1 = np.asarray(out.vertices)
    a = np.arctan2(V0[:, 1], V0[:, 0])
    zone = (V0[:, 2] > 9) & (V0[:, 2] < 21) & (np.abs(a) < np.radians(70))
    r1 = np.linalg.norm(V1[zone, :2], axis=1)
    # the skin is at the bumps' tops (R + AMP), give or take the noise and the smoothing
    assert abs(np.median(r1) - (R + AMP)) < 0.04
    assert r1.std() < 0.03                          # smooth: no bumps left


def test_vent_and_plain_untouched(grip):
    m, out = grip
    V0 = np.asarray(m.vertices); V1 = np.asarray(out.vertices)
    a = np.arctan2(V0[:, 1], V0[:, 0])
    move = np.linalg.norm(V1 - V0, axis=1)
    vent = (V0[:, 2] > 28) & (V0[:, 2] < 37) & (np.abs(a) < np.radians(25))
    plain = (V0[:, 2] > 8) & (V0[:, 2] < 22) & (np.abs(a) > np.radians(140))
    assert move[vent].max() < 1e-9
    assert move[plain].max() < 1e-9
