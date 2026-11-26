# Required Notice: Copyright Matthew Armstrong (https://github.com/The-Dorkknight)
# Licensed under the PolyForm Noncommercial License 1.0.0. No warranty.
"""
voids — sealed cavities (0.11.4, 24 November 2026).

A part with a sealed cavity (a hollow box, a ball with a bubble inside) is, as a mesh, two closed surfaces: the outside
and, inside it, the cavity's wall. Until now every closed surface became a solid of its own (the right reading for an
assembly of separate parts), so the cavity came out **filled in, as a second solid** (a hollow box: +67 % volume), and
when the part was sliced the cavity was lost at the stitch. A bore that runs through (a tube) was fine: its inside is one
surface with the outside.

The rule here is the one slicers use when printing: **nesting depth**. A solid inside one other solid is a cavity; inside
a cavity it is material again (a rattle's ball); and so on. Each material solid has the cavities directly inside it cut
out of it (an OpenCASCADE Boolean cut: the result is one solid with an inner shell). The orientation of the surfaces in the
file is not used: loading the mesh turns every closed surface outwards. A cut that fails or changes the volume by more
than CHECK leaves that solid as it was.
"""
from __future__ import annotations

CHECK = 0.01        # the cut must give the outer volume minus the cavities', to 1 %


def _parts(shape):
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS
    out = []
    ex = TopExp_Explorer(shape, TopAbs_SOLID)
    while ex.More():
        try:
            out.append(TopoDS.Solid_s(ex.Current()))
        except AttributeError:
            out.append(TopoDS.Solid(ex.Current()))
        ex.Next()
    return out


def _volume(s):
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    g = GProp_GProps()
    try:
        BRepGProp.VolumeProperties_s(s, g)
    except AttributeError:
        BRepGProp.VolumeProperties(s, g)
    return abs(g.Mass())


def _box(s):
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    b = Bnd_Box()
    try:
        BRepBndLib.Add_s(s, b)
    except AttributeError:
        BRepBndLib.Add(s, b)
    lo, hi = b.CornerMin(), b.CornerMax()
    return (lo.X(), lo.Y(), lo.Z(), hi.X(), hi.Y(), hi.Z())


def _a_point(s):
    from OCP.TopAbs import TopAbs_VERTEX
    from OCP.TopExp import TopExp_Explorer
    from OCP.BRep import BRep_Tool
    from . import classic as c
    ex = TopExp_Explorer(s, TopAbs_VERTEX)
    return c._S(BRep_Tool, "Pnt")(c._cast("Vertex", ex.Current()))


def _inside(inner, outer, tol):
    """Is solid `inner` inside solid `outer` (its boxes nest and a point of it classifies IN)?"""
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.TopAbs import TopAbs_IN
    a, b = _box(inner), _box(outer)
    if not (b[0] <= a[0] and b[1] <= a[1] and b[2] <= a[2] and a[3] <= b[3] and a[4] <= b[4] and a[5] <= b[5]):
        return False
    # a few of its corners: none outside and at least one inside (a half-cavity in a sliced piece has its flat side
    # on the piece's cap, so some of its corners are ON the outer surface)
    from OCP.TopAbs import TopAbs_OUT, TopAbs_VERTEX
    from OCP.TopExp import TopExp_Explorer
    from OCP.BRep import BRep_Tool
    from . import classic as c
    ex = TopExp_Explorer(inner, TopAbs_VERTEX)
    n_in, k = 0, 0
    while ex.More() and k < 24:
        p = c._S(BRep_Tool, "Pnt")(c._cast("Vertex", ex.Current()))
        st = BRepClass3d_SolidClassifier(outer, p, tol).State()
        if st == TopAbs_OUT:
            return False
        n_in += st == TopAbs_IN
        ex.Next()
        k += 1
    if n_in:
        return True
    # every corner on the outer surface (a half-cavity whose edges are all on the cap): try its middle
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    g = GProp_GProps()
    c._S(BRepGProp, "VolumeProperties")(inner, g)
    return BRepClass3d_SolidClassifier(outer, g.CentreOfMass(), tol).State() == TopAbs_IN


def make_hollow(shape, tol=1e-3, log=None):
    """`shape` with every solid nested an odd number of levels deep cut out of the solid directly round it.
    Returns the shape unchanged if there is nothing to do or anything goes wrong."""
    try:
        solids = _parts(shape)
        if len(solids) < 2:
            return shape
        n = len(solids)
        inside = [[j for j in range(n) if j != i and _inside(solids[i], solids[j], tol)] for i in range(n)]
        if not any(inside):
            return shape
        depth = [len(x) for x in inside]
        # the solid directly round each one: of those it is inside, the one nested deepest
        parent = [max(x, key=lambda j: depth[j]) if x else None for x in inside]
        from OCP.BRep import BRep_Builder
        from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
        from OCP.BRepCheck import BRepCheck_Analyzer
        from OCP.TopoDS import TopoDS_Compound
        out, made, kept = [], 0, 0
        for i in range(n):
            if depth[i] % 2 == 1:
                continue                                    # a cavity: it goes into its parent below
            kids = [j for j in range(n) if parent[j] == i and depth[j] % 2 == 1]
            s = solids[i]
            if kids:
                b = BRep_Builder()
                tools = TopoDS_Compound()
                b.MakeCompound(tools)
                for j in kids:
                    b.Add(tools, solids[j])
                want = _volume(s) - sum(_volume(solids[j]) for j in kids)
                try:
                    cut = BRepAlgoAPI_Cut(s, tools)
                    r = cut.Shape() if cut.IsDone() else None
                except Exception:  # noqa
                    r = None
                if (r is not None and BRepCheck_Analyzer(r).IsValid() and want > 0
                        and abs(_volume(r) - want) <= CHECK * want):
                    rs = _parts(r)
                    out.extend(rs if rs else [r])
                    made += len(kids)
                else:
                    out.append(s)
                    out.extend(solids[j] for j in kids)       # left as they were
                    kept += len(kids)
            else:
                out.append(s)
        if not made:
            if log and kept:
                log(f"Cavities: {kept} closed surface(s) lie inside another, but cutting them out did not work; "
                    "they are written as separate solids")
            return shape
        b = BRep_Builder()
        comp = TopoDS_Compound()
        b.MakeCompound(comp)
        for s in out:
            b.Add(comp, s)
        if log:
            log(f"Cavities: {made} closed surface(s) lie inside another solid; taken as sealed cavities (hollow), "
                f"as a slicer reads them" + (f" ({kept} could not be cut out and stay separate solids)" if kept else ""))
        return comp if len(out) > 1 else out[0]
    except Exception as e:  # noqa  (never a reason to fail a conversion)
        if log:
            log(f"(Cavities not checked: {e})")
        return shape
