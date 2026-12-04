# OpenSCAD that will not start, and models that need other models (0.12.2)

*3 December 2026 (user report from a Linux Mint laptop and a Mac). Paper version 1.27, D46.*

## What went wrong

1. **A downloaded AppImage "failed to open".** An AppImage mounts itself through FUSE; many Linux installs lack the FUSE 2 library, and the failure is silent. An AppImage unpacked from a zip also loses its execute bit. The app only said "didn't start".
2. **No easy way to get OpenSCAD**, and no choice for someone who does not want to give an app admin rights.
3. **A model that depends on other models** (pogo_strip_easy uses pogo_strip, which uses pogo_pins) was not recognised as such when the file was dropped onto the page, because a dropped file arrives alone.

## What changed

| Problem | Change |
|---|---|
| AppImage will not start | `APPIMAGE_EXTRACT_AND_RUN=1` is set for every OpenSCAD run (the AppImage unpacks itself, no FUSE needed; a normal OpenSCAD ignores it). The execute bit is set when missing. A failed start now says why in one sentence (missing FUSE, wrong CPU, missing library, not OpenSCAD, no permission). Pointing the app at a folder searches inside it. |
| Install | An "or let this app get OpenSCAD for you" list on the prompt, most private first: **Flatpak for me only** (no password), **AppImage downloaded into the Twoo STEP folder** (no password, no install), **system package** (asks for the admin password through the system's own box, pkexec; the app never sees it; hidden on immutable systems such as Bazzite), Homebrew (Mac), winget (Windows), or **just open the download page**. Install lines stream into the page. |
| Dependencies | `scan_related` follows every `use <>`/`include <>` through the whole chain, resolves it beside the file and in OpenSCAD's library folders, looks for same-named files nearby when one is missing (adding their folder to OPENSCADPATH), and finds **tangential** files: the model calls a module that no used file defines, while a neighbouring file defines it. Those are `use`d automatically through a small wrapper (the model itself is `include`d from it, so its own relative paths still resolve). The page lists what it found and what is still missing. |
| Dropped files | Several files can be dropped (or chosen) together; they share one folder so they find each other, and the model itself is picked as the file nothing else uses that uses the most others. |

## Checked

Real pogo-pins project (3 chained files, 5 examples/tests): every chain resolved, nothing missing. Moved-file case, missing-library case, tangential case, and a stand-in OpenSCAD that records how it was called (library path set, wrapper contents): tests in `tests/test_scad_related.py` (9).

## Not checked

No real OpenSCAD was available to the build machine (no network route to openscad.org), so the AppImage extract-and-run path, the Flatpak install, pkexec, Homebrew and winget were checked by reading and by stand-ins only. The AppImage on offer is OpenSCAD 2021.01, the newest release build; newer features need a snapshot build (linked on openscad.org). `use <file>` of a file that is only reachable through a folder that the scan skips (docs, tests, hidden folders) is not found.
