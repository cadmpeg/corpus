# SPDX-License-Identifier: CC0-1.0
"""Writes cases.jsonl and bases.json: the pilot cases, exactly as they were built.

usage: python3 generate_cases.py [OUTPUT_DIRECTORY]

Needs no CAD program. It produces the case descriptions, not the .f3d files;
vocabulary.md says what every key means. Lengths are mm, angles are degrees.
"""
import json
import os
import sys
from math import pi, sqrt, tan, radians, sin, cos, acos, asin
CASES = []
IDS = set()
DEF = ["bodies", "volume", "area", "faces", "edges", "bbox", "params", "feature_props", "timeline"]
J, C, I, N, NC = ("JoinFeatureOperation", "CutFeatureOperation", "IntersectFeatureOperation",
                  "NewBodyFeatureOperation", "NewComponentFeatureOperation")
OPS = {"join": J, "cut": C, "int": I, "new": N, "comp": NC}
POS, NEG, SYM = "PositiveExtentDirection", "NegativeExtentDirection", "SymmetricExtentDirection"

def case(id, recipe, base, factor, tests, params=None, refs=None, rb=(), vol=None, bodies=None, error=None, mode="api", tool=None, **extra):
    assert id not in IDS, id
    IDS.add(id)
    d = {"id": id, "mode": mode, "recipe": recipe, "base": base, "tool": tool or recipe, "factor": factor, "tests": tests,
         "params": params or {}, "refs": refs or {}, "readback": DEF + [r for r in rb if r not in DEF]}
    e = {}
    if vol is not None: e["volume_mm3"] = round(vol, 4)
    if bodies is not None: e["body_count"] = bodies
    if error: e["error"] = True
    if e: d["expect"] = e
    d.update(extra)
    CASES.append(d)
    return d

# references
def face(at, n=None, occ=None):
    f = {"at": list(at)}
    if n: f["n"] = list(n)
    if occ: f["occ"] = occ
    return {"face": f}
def edge(*at, occ=None):
    e = {"at": list(at)}
    if occ: e["occ"] = occ
    return {"edge": e}
def vert(*at, occ=None):
    e = {"at": list(at)}
    if occ: e["occ"] = occ
    return {"vertex": e}
def body(name): return {"body": name}
def body_at(*at): return {"body": {"at": list(at)}}
def origin(k): return {"origin": k}
def step(s): return {"step": s}
def prof(sk, x, y): return {"profile": {"sketch": sk, "at": [x, y]}}
def curve(sk, c): return {"curve": sk + "." + c}
def occ(name): return {"occ": name}
Z, X, Y = (0, 0, 1), (1, 0, 0), (0, 1, 0)
MZ, MX, MY = (0, 0, -1), (-1, 0, 0), (0, -1, 0)

# sketches
def line(a, b, **k): return dict({"line": [list(a), list(b)]}, **k)
def circ(x, y, r, **k): return dict({"circle": {"c": [x, y], "r": r}}, **k)
def arc3(a, b, c, **k): return dict({"arc3": [list(a), list(b), list(c)]}, **k)
def pt(x, y, **k): return dict({"point": [x, y]}, **k)
def poly(pts, close=True, names=None):
    n = len(pts); out = []
    for i in range(n if close else n - 1):
        l = line(pts[i], pts[(i + 1) % n])
        if names: l["name"] = names[i]
        out.append(l)
    return out
def rect(x0, y0, x1, y1): return poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
def sk(name, plane, curves, **k): return dict({"name": name, "plane": plane, "curves": curves}, **k)
def st(id, recipe, params=None, refs=None): return {"id": id, "recipe": recipe, "params": params or {}, "refs": refs or {}}

# extents
def dist(d, direction=POS, taper=0): 
    e = {"type": "distance", "distance": d, "direction": direction}
    if taper: e["taper"] = taper
    return e
def thru(direction=POS, taper=0):
    e = {"type": "through_all", "direction": direction}
    if taper: e["taper"] = taper
    return e
def to(ref, offset=0, chained=False, hint=None):
    e = {"type": "to_entity", "entity": ref, "offset": offset, "chained": chained}
    if hint: e["direction_hint"] = list(hint)
    return e
def symm(d, full, taper=0):
    e = {"type": "symmetric", "distance": d, "full_length": full}
    if taper: e["taper"] = taper
    return e
def two(a, b): return {"type": "two_sides", "one": a, "two": b}

def cone(r1, r2, h): return pi * h * (r1 * r1 + r1 * r2 + r2 * r2) / 3
TOP = face((20, 15, 10), Z)      # top of base `block`
V0 = 12000.0

# base models
def box_step(id, name, x0, y0, x1, y1, z0, z1, body):
    plane = "XY" if z0 == 0 else f"offset:XY:{z0}"
    return st(id, "extrude", {"sketches": [sk(name, plane, rect(x0, y0, x1, y1))], "operation": N, "extent": dist(z1 - z0), "body_names": [body]}, {"profile": [prof(name, (x0 + x1) / 2, (y0 + y1) / 2)]})
BLOCK = box_step("BF1", "BS1", 0, 0, 40, 30, 0, 10, "Base")
def surf(id, name, a, b, h, body): return st(id, "extrude", {"sketches": [sk(name, "XY", [line(a, b, name="a")])], "operation": N, "extent": dist(h), "solid": False, "body_names": [body]}, {"profile": [{"open_profile": [name + ".a"]}]})
BASES = {
 "empty": ("New empty design", 0, []),
 "block": ("Body `Base`: x 0..40, y 0..30, z 0..10", 12000, [BLOCK]),
 "holed": ("`block` with a hole of diameter 10 through at (20, 15)", 12000 - 250 * pi, [BLOCK, st("BF2", "extrude", {"sketches": [sk("BS2", TOP, [circ(20, 15, 5)])], "operation": C, "extent": thru(NEG)}, {"profile": [prof("BS2", 20, 15)]})]),
 "cyl": ("Body `Base`: cylinder of radius 10 about Z, z 0..20", 2000 * pi, [st("BF1", "extrude", {"sketches": [sk("BS1", "XY", [circ(0, 0, 10)])], "operation": N, "extent": dist(20), "body_names": ["Base"]}, {"profile": [prof("BS1", 0, 0)]})]),
 "lblock": ("Body `Base`: L outline (0,0) (40,0) (40,20) (20,20) (20,40) (0,40), z 0..20", 24000, [st("BF1", "extrude", {"sketches": [sk("BS1", "XY", poly([(0, 0), (40, 0), (40, 20), (20, 20), (20, 40), (0, 40)]))], "operation": N, "extent": dist(20), "body_names": ["Base"]}, {"profile": [prof("BS1", 10, 10)]})]),
 "boxes2": ("Overlapping bodies `T`: x, y -20..20, z 0..10, and `B`: x, y -10..10, z 0..20", 24000, [box_step("BF1", "BS1", -20, -20, 20, 20, 0, 10, "T"), box_step("BF2", "BS2", -10, -10, 10, 10, 0, 20, "B")]),
 "pair": ("Separate bodies `P1`: x 0..20, and `P2`: x 30..50; both y 0..20, z 0..10", 8000, [box_step("BF1", "BS1", 0, 0, 20, 20, 0, 10, "P1"), box_step("BF2", "BS2", 30, 0, 50, 20, 0, 10, "P2")]),
 "plate": ("Body `Base`: x, y 0..80, z 0..5, with a hole of diameter 4 through at (10, 10) (step `BF2`, the pattern seed)", 32000 - 20 * pi, [box_step("BF1", "BS1", 0, 0, 80, 80, 0, 5, "Base"), st("BF2", "extrude", {"sketches": [sk("BS2", face((40, 40, 5), Z), [circ(10, 10, 2)])], "operation": C, "extent": thru(NEG)}, {"profile": [prof("BS2", 10, 10)]})]),
 "tray": ("Body `Base`: x 0..40, y 0..30, z 0..20, with a pocket x 3..37, y 3..27, z 3..20", 24000 - 13872, [box_step("BF1", "BS1", 0, 0, 40, 30, 0, 20, "Base"), st("BF2", "extrude", {"sketches": [sk("BS2", face((20, 15, 20), Z), rect(3, 3, 37, 27))], "operation": C, "extent": dist(-17)}, {"profile": [prof("BS2", 20, 15)]})]),
 "bracket": ("Body `Base`: floor x 0..40, z 0..5 and wall x 0..5, z 5..30, both y 0..30", 9750, [st("BF1", "extrude", {"sketches": [sk("BS1", "XZ", poly([(0, 0), (40, 0), (40, -5), (5, -5), (5, -30), (0, -30)]))], "operation": N, "extent": dist(30), "body_names": ["Base"]}, {"profile": [prof("BS1", 20, -2)]})]),
 "surf": ("Surface body `S1`: plane y = 0, x 0..40, z 0..20", 0, [surf("BF1", "BS1", (0, 0), (40, 0), 20, "S1")]),
 "surfx": ("Surface bodies `S1`: plane y = 0, x 0..40, z 0..20, and `S2`: plane x = 20, y -10..10, z 0..20", 0, [surf("BF1", "BS1", (0, 0), (40, 0), 20, "S1"), surf("BF2", "BS2", (20, -10), (20, 10), 20, "S2")]),
 "surfl": ("Surface bodies `S1`: plane y = 0, x 0..40, z 0..20, and `S2`: plane x = 40, y 0..30, z 0..20; they share the edge x = 40, y = 0", 0, [surf("BF1", "BS1", (0, 0), (40, 0), 20, "S1"), surf("BF2", "BS2", (40, 0), (40, 30), 20, "S2")]),
 "surfbox": ("Surface body `S1`: the four side faces of x 0..40, y 0..30, z 0..10, open at top and bottom", 0, [st("BF1", "extrude", {"sketches": [sk("BS1", "XY", rect(0, 0, 40, 30))], "operation": N, "extent": dist(10), "solid": False, "body_names": ["S1"]}, {"profile": [prof("BS1", 20, 15)]})]),
 "assy": ("Component `A` (`A:1` at the origin, body `ABody` 40 x 30 x 10) and component `B` (`B:1` at (50, 0, 0), body `BBody` 10 x 10 x 10)", 13000, [st("CA", "component", {"name": "A", "at": [0, 0, 0], "body": [40, 30, 10]}), st("CB", "component", {"name": "B", "at": [50, 0, 0], "body": [10, 10, 10]})]),
 "smplate": ("Body `Base`: x 0..60, y 0..40, z 0..2, converted to sheet metal at its top face", 4800, [box_step("BF1", "BS1", 0, 0, 60, 40, 0, 2, "Base"), st("BSM", "to_sheet_metal", {}, {"face": face((30, 20, 2), Z)})]),
 "meshcube": ("Mesh body `M`: x, y, z 0..20", 0, [st("BM", "mesh_insert", {"mesh": "cube20", "body_names": ["M"]})]),
}

# pilot cases
T = "Pilot: schema and builder check"
def p(id, base, steps, **k): return case("pilot_" + id, "sequence", base, "pilot", T, {"steps": steps}, tool="pilot", **k)
def one(id, recipe, base, params, refs=None, **k): return case("pilot_" + id, recipe, base, "pilot", T, params, refs, tool="pilot", **k)
def cp(id, z, base="XY"): return st(id, "construction_plane", {"method": "offset", "offset": z}, {"plane": origin(base)})
def exs(id, name, plane, curves, at, op, ext, **k):
    pr = {"sketches": [sk(name, plane, curves)], "operation": OPS[op], "extent": ext}; pr.update(k)
    return st(id, "extrude", pr, {"profile": [prof(name, *at)]})
mb = lambda n: {"mesh_body": n}
one("extrude", "extrude", "block", {"sketches": [sk("T", TOP, [circ(20, 15, 4)])], "operation": J, "extent": two(dist(5, taper=-5), dist(4)), "start": {"type": "offset", "offset": 0}}, {"profile": [prof("T", 20, 15)], "participants": [body("Base")]}, vol=V0 + cone(4, 4 - 5 * tan(radians(5)), 5), bodies=1)
p("extrude_forms", "block", [cp("P1", 20),
  exs("E1", "S1", TOP, rect(5, 5, 10, 10), (7, 7), "new", to(step("P1")), body_names=["N1"]),
  st("E2", "extrude", {"sketches": [sk("S2", face((40, 15, 5), X), [line((40, 10, 3), (40, 20, 3)), line((40, 20, 3), (40, 20, 7)), line((40, 20, 7), (40, 10, 7)), line((40, 10, 7), (40, 10, 3))], space="model")], "operation": J, "extent": dist(5)}, {"profile": [{"profile": {"sketch": "S2", "at": [40, 15, 5], "space": "model"}}]}),
  exs("E3", "S3", "XY", [circ(-20, 0, 6)], (-20, 0), "new", dist(8), thin={"location_one": "Side1", "thickness_one": 1}, body_names=["N2"]),
  exs("E4", "S4", TOP, [circ(30, 15, 3)], (30, 15), "cut", thru(NEG)),
  st("E5", "extrude", {"sketches": [sk("S5", "XZ", [line((60, 0), (80, 0), name="a")])], "operation": N, "extent": symm(10, True), "solid": False}, {"profile": [{"open_profile": ["S5.a"]}]})],
  vol=V0 + 250 + 200 + 8 * 11 * pi - 90 * pi, bodies=4)
p("curves", "empty", [st("S", "sketch", {"sketches": [
   sk("A", "XY", rect(0, 0, 20, 10) + [circ(30, 5, 4), arc3((40, 0), (45, 5), (50, 0)), pt(55, 0), {"spline": [[60, 0], [65, 6], [70, 0]]}, {"cp_spline": {"points": [[80, 0], [85, 10], [95, 10], [100, 0]], "degree": 3}}, {"ellipse": {"c": [115, 5], "major": [125, 5], "minor_r": 4}}, {"ellipse_arc": {"c": [140, 0], "major": [10, 0], "minor": [0, 5], "start": 0, "sweep": 180}}, {"conic": {"start": [160, 0], "end": [180, 0], "apex": [170, 10], "rho": 0.5}}, line((0, 20), (20, 20), name="cl", centerline=True), line((0, 25), (20, 25), construction=True),
     {"text": {"expression": "'AB'", "height": 5, "font": "Arial", "corner": [0, 30], "diagonal": [30, 40], "h_align": "Left", "v_align": "Bottom", "spacing": 0}, "name": "t"}])]})], rb=["sketches"])
one("sketch_tools", "sketch", "block", {"sketches": [sk("A", TOP, [line((5, 5), (25, 5), name="a"), line((25, 5), (25, 20), name="b"), circ(10, 15, 3, name="c")])],
   "ops": [{"op": "project", "sketch": "A", "entities": [edge(20, 0, 10)], "linked": True, "name": "pe"}, {"op": "fillet", "sketch": "A", "one": curve("A", "a"), "two": curve("A", "b"), "radius": 2, "name": "f"}],
   "constraints": [{"type": "horizontal", "sketch": "A", "a": curve("A", "a")}, {"type": "perpendicular", "sketch": "A", "a": curve("A", "a"), "b": curve("A", "b")}],
   "dimensions": [{"type": "diameter", "sketch": "A", "a": curve("A", "c"), "value": 7, "driving": True}]}, rb=["sketches"], vol=V0, bodies=1)
p("svg", "empty", [st("S", "sketch", {"sketches": [sk("A", "XY", [])]}), st("I", "import_svg", {"x": 0, "y": 0, "scale": 1}, {"sketch": {"sketch": "A"}})], rb=["sketches"])
p("revolve_sweep_loft_pipe", "empty", [
  st("R", "revolve", {"sketches": [sk("S1", "XZ", rect(5, 0, 10, -8))], "operation": N, "extent": {"type": "angle", "angle": 90, "symmetric": False}}, {"profile": [prof("S1", 7, -4)], "axis": origin("Z")}),
  st("W", "sweep", {"sketches": [sk("S2", "XY", [circ(40, 0, 3)]), sk("S3", "XZ", [line((40, 0), (40, -20), name="p")])], "operation": N}, {"profile": [prof("S2", 40, 0)], "path": [curve("S3", "p")]}),
  st("L", "loft", {"sketches": [sk("S4", "XY", [circ(80, 0, 10)]), sk("S5", "offset:XY:20", [circ(80, 0, 6)])], "operation": N, "sections": [{"entity": prof("S4", 80, 0), "end": {"type": "free"}}, {"entity": prof("S5", 80, 0), "end": {"type": "free"}}]}),
  st("P", "pipe", {"sketches": [sk("S6", "XZ", [line((120, 0), (120, -30), name="p")])], "operation": N, "section": "CircularPipeSectionType", "size": 6}, {"path": [curve("S6", "p")]})],
  vol=pi * 150 + 180 * pi + cone(10, 6, 20) + 270 * pi, bodies=4, rb=["cyl_faces"])
one("rib", "rib", "bracket", {"sketches": [sk("RS", "offset:XZ:15", [line((5, -25), (35, -5), name="r")])], "thickness": 4, "extentType": "next", "isSymmetric": True}, {"curves": [curve("RS", "r")], "target": body("Base")}, vol=9750 + 1200, bodies=1)
one("web", "web", "tray", {"sketches": [sk("WS", "offset:XY:15", [line((3, 15), (37, 15), name="a")])], "thickness": 2, "extentType": "next", "isSymmetric": True}, {"curves": [curve("WS", "a")], "target": body("Base")}, vol=10128 + 816, bodies=1)
one("thread", "thread", "cyl", {"thread_type": "ISO Metric profile", "designation": "M20x2.5", "class": "6g", "internal": False, "full_length": False, "length": 10, "offset": 2, "location": "HighEndThreadLocation"}, {"faces": [face((10, 0, 10))]}, bodies=1, rb=["cyl_faces"])
p("edge_treatments", "block", [
  st("F1", "fillet", {"sets": [{"type": "constant", "radius": 2, "entities": [edge(0, 0, 5)]}, {"type": "variable", "start": 1, "end": 3, "mid": [[0.5, 1.5]], "entities": [edge(40, 0, 5)]}]}),
  st("C1", "chamfer", {"sets": [{"type": "two", "distance_one": 2, "distance_two": 3, "flipped": False, "entities": [edge(40, 30, 5)]}]}),
  st("D", "draft", {"angle": 3}, {"faces": [face((0, 15, 5), MX)], "plane": face((20, 15, 0), MZ)}),
  st("FR", "fillet_rule", {"rule": "AllEdgesRuleFilletRuleType", "radius": 0.5, "topology": "RoundsOnlyRuleFilletTopologyType"}, {"faces_one": [face((20, 15, 10), Z)]})], bodies=1, rb=["cyl_faces"])
one("full_round", "fillet_full_round", "block", {}, {"side_one": face((20, 15, 10), Z), "center": face((40, 15, 5), X), "side_two": face((20, 15, 0), MZ)}, vol=V0 - 30 * (50 - 12.5 * pi), bodies=1)
p("shell_split", "block", [st("SH", "shell", {"inside": 2}, {"faces": [TOP]}), cp("P1", 5), st("SB", "split_body", {"extended": True}, {"bodies": [body("Base")], "tool": step("P1")})], vol=V0 - 36 * 26 * 8, bodies=2)
p("replace_scale_move", "pair", [
  cp("P1", 14), st("RF", "replace_face", {}, {"faces": [face((10, 10, 10), Z)], "targets": [step("P1")]}),
  st("SC", "scale", {"factor": 2}, {"entities": [body("P2")], "point": vert(30, 0, 0)}),
  st("MV", "move", {"how": "xyz", "x": 0, "y": -30, "z": 0}, {"entities": [body("P1")]})], vol=5600 + 32000, bodies=2)
p("combine_mirror_remove", "boxes2", [st("CO", "combine", {"operation": J, "keep_tools": False}, {"target": body("T"), "tools": [body("B")]}),
  st("PM", "construction_plane", {"method": "offset", "offset": 30}, {"plane": origin("YZ")}), st("MI", "mirror", {"compute": "AdjustPatternCompute"}, {"entities": [body("T")], "plane": step("PM")}),
  st("RM", "remove", {}, {"entity": body("T")})], vol=20000, bodies=1)
p("silhouette", "cyl", [st("SI", "silhouette_split", {"operation": "SilhouetteSplitFacesOnlyOperation"}, {"body": body("Base"), "direction": origin("XZ")})], vol=2000 * pi, bodies=1)
p("patterns", "plate", [
  st("PR", "pattern_rect", {"q1": 3, "d1": 10, "distance_type": "SpacingPatternDistanceType", "q2": 2, "d2": 10}, {"entities": [step("BF2")], "dir1": origin("X"), "dir2": origin("Y")}),
  exs("E2", "S2", face((40, 40, 5), Z), [circ(60, 40, 2)], (60, 40), "cut", thru(NEG)),
  st("AX", "construction_axis", {"method": "normal_at_point"}, {"face": face((40, 45, 5), Z), "a": curve("S3", "c")}),
  st("PC", "pattern_circ", {"quantity": 4, "angle": 360}, {"entities": [step("E2")], "axis": step("AX")}),
  exs("E3", "S4", face((40, 45, 5), Z), [circ(40, 75, 1)], (40, 75), "cut", thru(NEG)),
  st("PP", "pattern_path", {"quantity": 3, "distance": 10, "distance_type": "SpacingPatternDistanceType"}, {"entities": [step("E3")], "path": [edge(40, 80, 5)]})],
  vol=32000 - 6 * 20 * pi - 4 * 20 * pi - 15 * pi, bodies=1)
CASES[-1]["params"]["steps"].insert(2, st("SK3", "sketch", {"sketches": [sk("S3", face((40, 45, 5), Z), [pt(40, 40, name="c")])]}))
p("patch_stitch", "surfbox", [
  st("PA", "patch", {"operation": N}, {"boundary": [edge(20, 0, 0), edge(40, 15, 0), edge(20, 30, 0), edge(0, 15, 0)]}),
  st("PB", "patch", {"operation": N}, {"boundary": [edge(20, 0, 10), edge(40, 15, 10), edge(20, 30, 10), edge(0, 15, 10)]}),
  st("ST", "stitch", {"tolerance": 0.1, "operation": N}, {"bodies": [body("S1"), body_at(20, 15, 0), body_at(20, 15, 10)]}),
  st("US", "unstitch", {"chain": False}, {"faces": [face((20, 15, 10))]})])
p("boundary_fill", "surfbox", [cp("PL", 0), cp("PT", 10), st("BF", "boundary_fill", {"operation": N, "cells": [[20, 15, 5]], "remove_tools": False}, {"tools": [body("S1"), step("PL"), step("PT")]})], vol=V0, bodies=2)
p("construction", "holed", [
  st("A1", "construction_axis", {"method": "circular_face"}, {"face": face((25, 15, 5))}), st("C1", "construction_point", {"method": "point"}, {"entity": vert(40, 30, 10)}),
  st("PA", "construction_plane", {"method": "angle", "angle": 30}, {"line": edge(20, 0, 10), "plane": TOP and face((5, 5, 10), Z)}), st("U1", "ucs", {"offset": [1, 2, 3]}, {"at": vert(0, 0, 10)})], vol=12000 - 250 * pi, bodies=1)
p("base_feature", "empty", [st("BA", "base_feature", {"boxes": [{"min": [0, 0, 0], "max": [10, 20, 30], "name": "K"}]}), st("UB", "update_base", {"min": [0, 0, 0], "max": [10, 20, 40]}, {"feature": step("BA"), "body": body("K")})], vol=8000, bodies=1)
p("sheet_hem", "smplate", [st("HE", "hem", {"type": "flat", "length": 8}, {"edge": edge(60, 20, 2)}), st("FP", "flat_pattern", {}, {"stationary": face((30, 20, 2), Z)})], rb=["sheet_metal"])
p("sheet_fold", "smplate", [st("FO", "fold", {"sketches": [sk("S1", face((30, 20, 2), Z), [line((40, 0), (40, 40), name="b")])], "angle": 90}, {"stationary": face((10, 20, 2), Z), "lines": [curve("S1", "b")]})], rb=["sheet_metal", "cyl_faces"])
p("sheet_flanges", "empty", [st("BF", "base_flange", {"sketches": [sk("S1", "XY", rect(0, 0, 60, 40))], "side": "side_one"}, {"profile": [prof("S1", 30, 20)]}),
  st("CF", "contour_flange", {"sketches": [sk("S2", "XZ", [line((100, 0), (130, 0), name="a"), line((130, 0), (130, -20), name="b")])], "distance": 25}, {"curves": [curve("S2", "a"), curve("S2", "b")]})], rb=["sheet_metal", "cyl_faces"])
p("mesh_ops", "meshcube", [cp("P1", 8), st("MG", "mesh_groups", {"method": "FastGenerateFaceGroupsType"}, {"mesh": mb("M")}), st("RM", "mesh_remesh", {"method": "UniformRemeshType", "density": 0.3}, {"mesh": mb("M")}),
  st("RD", "mesh_reduce", {"method": "AdaptiveReduceType", "target": "ProportionMeshReduceTargetType", "proportion": 0.5}, {"mesh": mb("M")}), st("SM", "mesh_smooth", {"smoothness": 0.1}, {"mesh": mb("M")}),
  st("RP", "mesh_repair", {"type": "StitchAndRemoveMeshRepairType"}, {"mesh": mb("M")}), st("RN", "mesh_reverse_normal", {}, {"mesh": mb("M")}), st("PC", "mesh_plane_cut", {"type": "trim", "flip": False, "fill": "minimal"}, {"mesh": mb("M"), "plane": step("P1")})], rb=["mesh"])
p("mesh_ops2", "meshcube", [st("M2", "mesh_insert", {"mesh": "cube20_open", "body_names": ["M2"]}), st("MC", "mesh_combine", {"operation": "MergeMeshCombineType"}, {"target": mb("M"), "tools": [mb("M2")]}),
  st("SE", "mesh_separate", {"type": "ShellMeshSeparateType", "keep_body": False}, {"mesh": mb("M")})], rb=["mesh"])
p("mesh_ops3", "block", [st("TE", "tessellate", {"refinement": "MediumTessellateRefinementType", "body_names": ["TM"]}, {"bodies": [body("Base")]}), st("SH", "mesh_shell", {"thickness": 1}, {"mesh": mb("TM")}),
  st("M3", "mesh_insert", {"mesh": "cube20", "body_names": ["M3"]}), st("CV", "mesh_convert", {"method": "FacetedMeshConvertMethodType"}, {"mesh": mb("M3")}), st("M4", "mesh_insert", {"mesh": "cube20", "body_names": ["M4"]}), st("RX", "mesh_remove", {}, {"mesh": mb("M4")})], rb=["mesh"])
one("form", "form", "empty", {"shape": "box", "length": 40, "width": 30, "height": 20, "faces": [2, 2, 2]}, rb=["tspline"])
p("copies", "pair", [st("C3", "component", {"name": "K", "at": [0, 40, 0], "body": [10, 10, 10]}), st("CP", "copy_paste", {}, {"bodies": [body("P1")], "into": occ("K:1")}), st("XP", "cut_paste", {}, {"bodies": [body("P2")], "into": occ("K:1")}),
  st("B2", "body_to_component", {}, {"body": body("P1")})], rb=["occurrences"], vol=4000 * 3 + 1000, bodies=4)
p("assembly", "assy", [st("G", "ground", {"how": "ground", "value": True}, {"occ": occ("A:1")}), st("I2", "instance", {"at": [50, 40, 0]}, {"of": occ("B:1")}), st("K2", "component_copy", {"at": [0, 60, 0]}, {"of": occ("B:1")}),
  st("M1", "move_occurrence", {"at": [60, 0, 0], "rotate_z": 30}, {"occ": occ("B:1")}), st("CA1", "capture_position"), st("M2", "move_occurrence", {"at": [70, 0, 0]}, {"occ": occ("B:1")}), st("RV", "revert_position"),
  st("JO", "joint_origin", {"offset": [1, 0, 0]}, {"at": face((20, 15, 10), Z, "A:1")}), st("RG", "rigid_group", {"include_children": True}, {"occs": [occ("B:2"), occ("B (1):1")]}), st("CS", "contact_set", {}, {"entities": [occ("A:1"), occ("B:1")]})], rb=["occurrences", "joints"], vol=15000, bodies=4)
p("joints", "assy", [st("I2", "instance", {"at": [80, 0, 0]}, {"of": occ("B:1")}),
  st("J1", "joint", {"motion": "RevoluteJointType", "axis": "ZAxisJointDirection", "limits": {"rotate": {"min": -30, "max": 60, "rest": 0}}, "drive": {"rotate": 20}}, {"one": face((55, 5, 0), MZ, "B:1"), "two": face((20, 15, 10), Z, "A:1")}),
  st("J2", "as_built_joint", {"motion": "RevoluteJointType", "axis": "ZAxisJointDirection"}, {"one": occ("B:2"), "two": occ("A:1"), "at": face((85, 5, 10), Z, "B:2")}),
  st("ML", "motion_link", {"motion_one": "RevoluteJointRotateMotionType", "motion_two": "RevoluteJointRotateMotionType", "value_one": 30, "value_two": 60}, {"one": step("J1"), "two": step("J2")})], rb=["occurrences", "joints"], vol=14000, bodies=3)
p("constrain_arrange", "assy", [st("AC", "assembly_constraint", {"relationships": [{"one": face((55, 5, 0), MZ, "B:1"), "two": face((20, 15, 10), Z, "A:1"), "mate": True, "value": 0}]}),
  st("AR", "arrange", {"solver": "Arrange2DRectangularSolverType", "length": 100, "width": 100}, {"occs": [occ("A:1"), occ("B:1")], "plane": origin("XY")})], rb=["occurrences", "joints"], vol=13000, bodies=2)
p("timeline", "block", [st("UP", "user_param", {"name": "w", "expression": "5 mm", "unit": "mm", "comment": "pilot"}),
  exs("E1", "S1", TOP, [circ(10, 10, 3)], (10, 10), "cut", dist({"expr": "-w"})), exs("E2", "S2", TOP, [circ(30, 10, 3)], (30, 10), "join", dist(4)),
  exs("E3", "S3", TOP, [circ(30, 22, 3)], (30, 22), "join", dist(4)), exs("E4", "S4", TOP, [circ(10, 22, 3)], (10, 22), "join", dist(4)),
  st("EP", "edit_param", {"name": "w", "expression": "6 mm"}), st("RD", "redefine", {"set": {"extent": dist(5)}}, {"feature": step("E2")}), st("RR", "redefine_refs", {}, {"feature": step("E3"), "profile": [prof("S3", 30, 22)]}),
  st("NM", "rename", {"name": "Hole 1"}, {"entity": step("E1")}), st("RO", "reorder", {}, {"feature": step("S4x"), "before": step("E1")}), st("SU", "suppress", {"value": True}, {"feature": step("E3")}),
  st("GR", "group", {"name": "G1", "collapsed": True, "suppressed": False}, {"first": step("E1"), "last": step("E2")}), st("DE", "delete_feature", {}, {"feature": step("E4")}), st("RT", "roll_to", {"before": True}, {"feature": step("E3")})], rb=["params"])
_s = CASES[-1]["params"]["steps"]
_s[:] = [q for q in _s if q["id"] != "RO"]
_s.insert(8, st("CP9", "construction_plane", {"method": "offset", "offset": 50}, {"plane": origin("XY")}))
_s.insert(9, st("RO", "reorder", {}, {"feature": step("CP9"), "before": step("E1")}))
p("document", "block", [st("DS", "doc_settings", {"units": "InchDistanceUnits"}), st("MA", "material", {"name": "Aluminum 6061"}, {"entity": body("Base")}), st("AP", "appearance", {"name": "Paint - Enamel Glossy (Red)"}, {"entity": face((20, 15, 10), Z)}),
  st("OP", "opacity", {"value": 0.5}, {"entity": body("Base")}), st("VI", "visibility", {"value": False}, {"entity": {"sketch": "BS1"}}), st("AT", "attribute", {"group": "suite", "name": "k", "value": "v"}, {"entity": body("Base")}),
  st("NV", "named_view", {"name": "V1", "eye": [100, 100, 100], "target": [20, 15, 5], "up": [0, 0, 1]}), st("CN", "canvas", {"opacity": 50}, {"plane": origin("XY")}), st("DC", "decal", {"at": [20, 15, 10], "opacity": 1}, {"faces": [face((20, 15, 10), Z)]}),
  st("AN", "analysis", {"type": "zebra"}, {"bodies": [body("Base")]})], rb=["appearance", "views", "attributes"], vol=V0, bodies=1)
p("direct", "block", [st("DT", "design_type", {"type": "DirectDesignType"}), exs("E1", "S1", TOP, [circ(20, 15, 5)], (20, 15), "cut", dist(-5))], vol=V0 - 125 * pi, bodies=1)
p("base_lblock", "lblock", [st("F1", "fillet", {"sets": [{"type": "constant", "radius": 3, "entities": [edge(20, 20, 10)]}]})], vol=24000 + 20 * 9 * (1 - pi / 4), bodies=1)
one("base_surf", "thicken", "surf", {"thickness": 2, "operation": N, "symmetric": True}, {"faces": [face((20, 0, 10))]}, vol=1600)
one("base_surfl", "stitch", "surfl", {"tolerance": 0.1, "operation": N}, {"bodies": [body("S1"), body("S2")]}, bodies=1)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(out, "cases.jsonl"), "w", encoding="utf-8", newline="\n") as f:
        for c in CASES: f.write(json.dumps(c, ensure_ascii=False) + "\n")
    with open(os.path.join(out, "bases.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump({k: {"model": t, "volume_mm3": round(v, 4), "steps": s} for k, (t, v, s) in BASES.items()}, f, indent=1)
        f.write("\n")

if __name__ == "__main__":
    main()
