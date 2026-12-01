# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""Experimental thread recognition (0.11.9): finds a screw thread along x, y or z and reports it.

A thread is a helical groove. Cut the part across its axis at many heights and the outline is a round shape with
one bump (or a few) per turn; moving up, the bump walks round at a steady rate. That steady walk is the signature:
the first harmonic of radius against angle has a phase that is a straight line in height, with a size well above the
tolerance. Nothing else in CAD-like parts does this (a cylinder has no bump, a hex or a gear has a bump count that
does not move).

What the app does with a thread is the user's choice (`thread_mode`):
  classic       Fit it like anything else (slow: hundreds of tiny facet regions) and say in the log that it was a thread.
  experimental  Keep the threaded stretch as exact facets right away (fast; no deviation) and fit everything around it.
"""
from __future__ import annotations

import math
import os

import numpy as np

SECTIONS = int(os.environ.get("TOSTEP_THREAD_SECTIONS", "160"))
MIN_TURNS = 3.0              # fewer turns than this is a feature, not a thread
MIN_FIT = 0.97               # how straight the phase line must be (R squared)
MAX_TRIANGLES = 400_000


def _section(V, F, k, h):
    """Points (n, 2) in the plane across axis k at height h, midpoints of the cut segments."""
    z = V[F][:, :, k] - h
    cut = (z.min(1) < 0) & (z.max(1) >= 0)
    T = V[F[cut]]
    zz = z[cut]
    pts = []
    for i in range(3):
        j = (i + 1) % 3
        m = (zz[:, i] < 0) != (zz[:, j] < 0)
        if m.any():
            t = zz[m, i] / (zz[m, i] - zz[m, j])
            pts.append(T[m, i] + (T[m, j] - T[m, i]) * t[:, None])
    if not pts:
        return None
    P = np.vstack(pts)
    o = [a for a in range(3) if a != k]
    return P[:, o]


def _axis_scan(V, F, k, tol):
    lo, hi = float(V[:, k].min()), float(V[:, k].max())
    span = hi - lo
    if span <= 0:
        return None
    hs = np.linspace(lo + 0.02 * span, hi - 0.02 * span, SECTIONS)
    o = [a for a in range(3) if a != k]
    c0 = (V[:, o].min(0) + V[:, o].max(0)) / 2.0
    amp, ph, rad, ok = [], [], [], []
    for h in hs:
        P = _section(V, F, k, h)
        if P is None or len(P) < 24:
            amp.append(0.0); ph.append(0.0); rad.append(0.0); ok.append(False)
            continue
        d = P - c0                                    # fixed centre: refining it would absorb the very bump we look for
        r = np.hypot(d[:, 0], d[:, 1])
        th = np.arctan2(d[:, 1], d[:, 0])
        keep = r > 0.5 * r.max()                      # the outer outline (a bore would confuse the harmonic)
        r, th = r[keep], th[keep]
        z1 = (r * np.exp(-1j * th)).mean() * 2.0
        amp.append(float(abs(z1))); ph.append(float(np.angle(z1))); rad.append(float(r.mean())); ok.append(True)
    return hs, np.array(amp), np.array(ph), np.array(rad), np.array(ok)


def _fit_run(hs, amp, ph, a, b):
    """Straight-line fit of the unwrapped phase over samples a..b. (slope, R squared)."""
    h = hs[a:b + 1]
    p = np.unwrap(ph[a:b + 1])
    A = np.c_[h, np.ones_like(h)]
    (s, c), *_ = np.linalg.lstsq(A, p, rcond=None)
    res = p - A @ np.array([s, c])
    var = float(((p - p.mean()) ** 2).sum())
    return float(s), 1.0 - float((res ** 2).sum()) / max(var, 1e-30)


def find(mesh, tol):
    """[dict(axis k, h0, h1, pitch, turns, depth, hand)] — threads found; [] when none. Never raises."""
    try:
        if len(mesh.faces) > MAX_TRIANGLES:
            return []
        V = np.asarray(mesh.vertices, float)
        F = np.asarray(mesh.faces, int)
        out = []
        ext = V.max(0) - V.min(0)
        for k in np.argsort(-ext):
            hs, amp, ph, rad, ok = _axis_scan(V, F, int(k), tol)
            good = ok & (amp > 1.5 * tol)
            if good.sum() < 20:
                continue
            idx = np.flatnonzero(good)
            # the longest run of consecutive good sections
            runs = np.split(idx, np.flatnonzero(np.diff(idx) > 1) + 1)
            run = max(runs, key=len)
            if len(run) < 20:
                continue
            a, b = int(run[0]), int(run[-1])
            s, r2 = _fit_run(hs, amp, ph, a, b)
            if r2 < MIN_FIT or abs(s) < 1e-9:
                continue
            pitch = 2.0 * math.pi / abs(s)
            length = float(hs[b] - hs[a])
            turns = length / pitch
            if turns < MIN_TURNS:
                continue
            step = hs[1] - hs[0]
            if pitch < 4.0 * step:                      # sections too sparse to follow the walk: can't say
                continue
            out.append(dict(axis=int(k), h0=float(hs[a] - step), h1=float(hs[b] + step), pitch=pitch,
                            turns=turns, depth=float(2.0 * amp[a:b + 1].mean()), hand="right" if s < 0 else "left",
                            r=float(rad[a:b + 1].mean())))
            break                                        # one threaded axis per part
        return out
    except Exception:  # noqa  (an extra, never a failure)
        return []


def describe(t):
    return (f"thread along {'xyz'[t['axis']]}: pitch {t['pitch']:.3g} mm, {t['turns']:.0f} turns, "
            f"{t['hand']}-hand, r≈{t['r']:.3g} mm")


def detect(mesh, tol=0.0):
    """The page's quick question: [descriptions] of threads found."""
    if tol <= 0:
        tol = max(0.01, 5e-4 * float(np.linalg.norm(mesh.bounds[1] - mesh.bounds[0])))
    return [describe(t) for t in find(mesh, tol)]


def facets_in(ctx, t):
    """Boolean mask over facets: those whose middle lies in the threaded stretch (and are not end caps)."""
    k = t["axis"]
    h = ctx.C[:, k]
    m = (h >= t["h0"]) & (h <= t["h1"])
    m &= np.abs(ctx.N[:, k]) < 0.98                       # flat ends and shoulders stay for the plane search
    return m


def claim(ctx, prm, tol, log):
    """Classic's hook. Finds a thread (always: it is only a look, 0.2 s) and, when thread_mode is experimental, keeps its
    stretch as exact facets (ctx.known_threads, a facet mask) instead of fitting hundreds of tiny regions. Returns the
    number of threads found."""
    import time
    mode = getattr(prm, "thread_mode", "classic")
    if not getattr(prm, "fit_primitives", True) or ctx.m.metadata.get("scan_noisy"):
        return 0
    t0 = time.time()
    found = find(ctx.m, tol)
    if not found:
        return 0
    t = found[0]
    if mode != "experimental":
        log(f"  a {describe(t)} was found. Classic fits it as many small pieces and can be slow here; "
            f"the 'Threads' setting (experimental) keeps the threaded stretch as exact facets instead")
        return 0
    mask = facets_in(ctx, t)
    if int(mask.sum()) < 50:
        return 0
    ctx.known_threads = mask
    log(f"  thread handling (EXPERIMENTAL): {describe(t)}; {int(mask.sum())} facets kept as exact facets "
        f"(no fitting there), {time.time() - t0:.2f} s")
    return 1
