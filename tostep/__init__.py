# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.

# 0.11.5: .3mf files are read without lxml when it is missing (it was not in requirements.txt, so the portable
# install had none and every .3mf failed). Costs nothing when lxml is there: trimesh is not even imported here.
try:
    from tostep.core import threemf as _threemf
    if _threemf.lxml_missing():
        _threemf.install()
except Exception:            # never stop the app starting over this
    pass
