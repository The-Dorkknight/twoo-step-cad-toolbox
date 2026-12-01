# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""0.11.5 batch C (TODO C2; docs/research/LOFT_PICKER.md): the Douglas-Peucker loft section picker."""
import numpy as np
import trimesh

from tostep.plugins.mesh2step import profile2d as p2


def test_cone_needs_two_sections():
    m = trimesh.creation.cone(radius=15, height=30, sections=64)
    assert len(p2.pick_heights_dp(m, "z")) == 2


def test_prism_needs_two_sections():
    assert len(p2.pick_heights_dp(trimesh.creation.box((20, 10, 30)), "z")) == 2


def test_dome_gets_sections_where_it_bends_and_respects_the_cap():
    m = trimesh.creation.icosphere(4, radius=10)
    hs = p2.pick_heights_dp(m, "z")
    assert 6 <= len(hs) <= p2.DP_CAP
    assert len(p2.pick_heights_dp(m, "z", cap=5)) == 5


def test_every_sample_within_tolerance_when_under_the_cap():
    """Between neighbouring picks, every sampled section's size and centre lies within tol of the straight run."""
    z = np.linspace(0, 30, 31)
    prof = np.vstack([[0, 0], np.c_[10 + 3 * (z > 15) * (z - 15) / 15, z], [0, 30]])   # straight, then a taper
    m = trimesh.creation.revolve(prof, sections=64)
    H, X = p2.section_curve(m, "z")
    idx = p2._dp_pick(H, X, 0.02, 24)
    assert len(idx) < 24
    for i, j in zip(idx[:-1], idx[1:]):
        t = ((H[i:j + 1] - H[i]) / (H[j] - H[i]))[:, None]
        assert np.abs(X[i:j + 1] - (X[i] + t * (X[j] - X[i]))).max() <= 0.02 + 1e-9


def test_loft_with_shape_picker_is_closer_on_the_knob(tmp_path):
    src = "tests/data/knob_plain.stl"
    old = p2.convert(src, str(tmp_path / "a.step"), p2.ProfileParams(mode="loft"))
    logs = []
    new = p2.convert(src, str(tmp_path / "b.step"), p2.ProfileParams(mode="loft", picker="shape"),
                     log=logs.append)
    assert any("Section picker: shape" in ln for ln in logs)
    assert new.is_solid and new.is_valid
    assert new.mean_dev < 0.5 * old.mean_dev          # measured 0.048 against 0.166 mm


def test_option_reaches_profile_params():
    import argparse
    from tostep.plugins import mesh2step
    from tostep.plugins.mesh2step import cli
    assert mesh2step.profile_params(mesh2step.coerce({"mode": "loft"}), 1.0).picker == "area"
    assert mesh2step.profile_params(mesh2step.coerce({"mode": "loft", "loft_picker": "shape"}), 1.0).picker == "shape"
    ap = argparse.ArgumentParser()
    cli.add_arguments(ap)
    assert cli.params_from_args(ap.parse_args(["--loft-picker", "shape"]), "x.step")["loft_picker"] == "shape"
