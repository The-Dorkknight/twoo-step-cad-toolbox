# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""0.12.2: models that need other .scad files, an AppImage that won't start, install options (no real OpenSCAD needed)."""
import os
import stat
import sys

import pytest

from tostep.plugins.scad2step import scad2step_core as c

POSIX = not sys.platform.startswith("win")


def write(p, text):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)
    return str(p)


def test_use_chain_is_followed(tmp_path):                      # strip_easy needs strip, which needs pins
    write(tmp_path / "pins.scad", "module pin(){cube(1);}")
    write(tmp_path / "strip.scad", "use <pins.scad>\nmodule strip(n){pin();}")
    top = write(tmp_path / "easy.scad", "use <pins.scad>\nuse <strip.scad>\nstrip(3);")
    r = c.scan_related(top)
    assert sorted(os.path.basename(p) for p in r["uses"]) == ["pins.scad", "strip.scad"]
    assert r["missing"] == [] and r["related"] == []


def test_missing_use_is_found_nearby_and_its_folder_added(tmp_path):
    write(tmp_path / "b" / "lib" / "foo.scad", "module foo(){cube(2);}")
    top = write(tmp_path / "a" / "x.scad", "use <lib/foo.scad>\nfoo();")
    r = c.scan_related(top)
    assert r["missing"][0]["found"] == [str(tmp_path / "b" / "lib" / "foo.scad")]
    assert r["libdirs"] == [str(tmp_path / "b")]


def test_missing_and_nowhere_to_be_found_is_reported(tmp_path):
    top = write(tmp_path / "x.scad", "use <ghost.scad>\nghost();")
    r = c.scan_related(top)
    assert r["missing"] and r["missing"][0]["found"] == []


def test_called_but_never_used_module_finds_its_file(tmp_path):    # the tangential case
    write(tmp_path / "strip.scad", "module pogo_strip(n){cube(n);}")
    top = write(tmp_path / "loose.scad", "pogo_strip(3);")
    r = c.scan_related(top)
    assert [os.path.basename(x["path"]) for x in r["related"]] == ["strip.scad"]
    assert r["related"][0]["provides"] == ["pogo_strip"]


def test_builtins_and_own_modules_are_not_chased(tmp_path):
    write(tmp_path / "other.scad", "module cube2(){}\nmodule mine(){}")
    top = write(tmp_path / "x.scad", "module mine(){cube(1);}\nmine();\ntranslate([1,0,0]) cube(2);")
    assert c.scan_related(top)["related"] == []


@pytest.mark.skipif(not POSIX, reason="shell script stand-in")
def test_appimage_without_x_bit_is_made_runnable_and_extract_switch_is_on(tmp_path):
    fake = tmp_path / "OpenSCAD-2021.01-x86_64.AppImage"
    fake.write_text('#!/bin/sh\necho "OpenSCAD version 2021.01"\n')
    assert not os.access(fake, os.X_OK)
    assert c.why_not([str(fake)]) == ""
    assert os.environ.get("APPIMAGE_EXTRACT_AND_RUN") == "1"


@pytest.mark.skipif(not POSIX, reason="shell script stand-in")
def test_why_not_gives_plain_reasons(tmp_path):
    assert "doesn't exist" in c.why_not([str(tmp_path / "nope")])
    bad = tmp_path / "bad"
    bad.write_text('#!/bin/sh\necho "fuse: failed to exec fusermount"\nexit 1\n')
    bad.chmod(0o755)
    assert "FUSE" in c.why_not([str(bad)])
    other = tmp_path / "other"
    other.write_text('#!/bin/sh\necho "hello"\n')
    other.chmod(0o755)
    assert "isn't OpenSCAD" in c.why_not([str(other)])


def test_install_options_always_offer_the_download_page_and_mark_admin():
    o = {x["id"]: x for x in c.install_options()}
    assert o["link"]["available"] and not o["link"]["needs_admin"]
    if sys.platform.startswith("linux"):
        assert o["system"]["needs_admin"] and not o["appimage"]["needs_admin"] and not o["flatpak-user"]["needs_admin"]


@pytest.mark.skipif(not POSIX, reason="shell script stand-in")
def test_conversion_passes_libdirs_and_prelude_to_openscad(tmp_path, monkeypatch):
    """A fake OpenSCAD records how it was called: OPENSCADPATH set, a wrapper that uses the related file and includes the model."""
    rec = tmp_path / "rec.txt"
    fake = tmp_path / "openscad"
    fake.write_text('#!/bin/sh\nif [ "$1" = "--version" ]; then echo "OpenSCAD version 2021.01"; exit 0; fi\n'
                    f'echo "PATH=$OPENSCADPATH" >> {rec}\nfor a; do last=$a; done\ncat "$last" >> {rec}\n'
                    'out=""; while [ $# -gt 0 ]; do if [ "$1" = "-o" ]; then out=$2; fi; shift; done\n'
                    'echo "cube(size=[2,2,2],center=false);" > "$out"\n')
    fake.chmod(0o755)
    monkeypatch.setattr(c, "save_settings", lambda **kw: None)
    write(tmp_path / "m" / "strip.scad", "module pogo_strip(n){cube(n);}")
    top = write(tmp_path / "m" / "loose.scad", "pogo_strip(3);")
    prm = c.ScadParams(openscad=str(fake), verify=False)
    try:
        c.convert(top, str(tmp_path / "o.step"), prm, log=lambda s: None)
    except Exception:
        pass                                                    # the fake CSG is not the model: only the calls matter
    text = rec.read_text()
    assert "use <" + str(tmp_path / "m" / "strip.scad") in text and "include <" + top in text
