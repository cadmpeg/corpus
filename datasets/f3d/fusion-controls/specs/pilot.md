<!-- SPDX-License-Identifier: CC0-1.0 -->
# Pilot cases

Each section is one design. *Base* is the model that the case starts from ([vocabulary.md](vocabulary.md#base-models)). The table lists the steps after it, in build order. The pilot cases test the tools and the vocabulary, so most of them have several steps; `cases.jsonl` holds the same data for programs.

The result of each case is what Fusion reported. The `expect` value in `cases.jsonl` is our estimate from before the build; it was wrong for `pilot_rib`, `pilot_base_surf` and `pilot_constrain_arrange`. In four more designs one setting did not arrive as asked: Through All in `pilot_extrude_forms`, `pilot_patterns` and `pilot_construction`, and the joint angle in `pilot_joints`.

## pilot_extrude

**Extrude Join on both sides, with a taper.** Joins a circle of radius 4 mm on the top face of the block, 5 mm up with a taper of -5 degrees and 4 mm down without a taper. The upper part becomes a cone; the lower part is inside the block. The body has a Cone face and a volume of 12224.844 mm3.

Base: `block`. Files: [design](../files/pilot/pilot_extrude.f3d), [readback](../readbacks/pilot/pilot_extrude.json).

| Step | Recipe | Settings | References |
| --- | --- | --- | --- |
| F | `extrude` | `{"sketches": [{"name": "T", "plane": {"face": {"at": [20, 15, 10], "n": [0, 0, 1]}}, "curves": [{"circle": {"c": [20, 15], "r": 4}}]}], "operation": "JoinFeatureOperation", "extent": {"type": "two_sides", "one": {"type": "distance", "distance": 5, "direction": "PositiveExtentDirection", "taper": -5}, "two": {"type": "distance", "distance": 4, "direction": "PositiveExtentDirection"}}, "start": {"type": "offset", "offset": 0}}` | `{"profile": [{"profile": {"sketch": "T", "at": [20, 15]}}], "participants": [{"body": "Base"}]}` |

## pilot_extrude_forms

**Five more Extrude forms.** A new body up to a construction plane, a Join from a sketch on a side face, a thin-walled new body, a Cut with Through All, and a surface Extrude with a symmetric extent. The result is three solids and one surface body.

Base: `block`. Files: [design](../files/pilot/pilot_extrude_forms.f3d), [readback](../readbacks/pilot/pilot_extrude_forms.json).

| Step | Recipe | Settings | References |
| --- | --- | --- | --- |
| P1 | `construction_plane` | `{"method": "offset", "offset": 20}` | `{"plane": {"origin": "XY"}}` |
| E1 | `extrude` | `{"sketches": [{"name": "S1", "plane": {"face": {"at": [20, 15, 10], "n": [0, 0, 1]}}, "curves": [{"line": [[5, 5], [10, 5]]}, {"line": [[10, 5], [10, 10]]}, {"line": [[10, 10], [5, 10]]}, {"line": [[5, 10], [5, 5]]}]}], "operation": "NewBodyFeatureOperation", "extent": {"type": "to_entity", "entity": {"step": "P1"}, "offset": 0, "chained": false}, "body_names": ["N1"]}` | `{"profile": [{"profile": {"sketch": "S1", "at": [7, 7]}}]}` |
| E2 | `extrude` | `{"sketches": [{"name": "S2", "plane": {"face": {"at": [40, 15, 5], "n": [1, 0, 0]}}, "curves": [{"line": [[40, 10, 3], [40, 20, 3]]}, {"line": [[40, 20, 3], [40, 20, 7]]}, {"line": [[40, 20, 7], [40, 10, 7]]}, {"line": [[40, 10, 7], [40, 10, 3]]}], "space": "model"}], "operation": "JoinFeatureOperation", "extent": {"type": "distance", "distance": 5, "direction": "PositiveExtentDirection"}}` | `{"profile": [{"profile": {"sketch": "S2", "at": [40, 15, 5], "space": "model"}}]}` |
| E3 | `extrude` | `{"sketches": [{"name": "S3", "plane": "XY", "curves": [{"circle": {"c": [-20, 0], "r": 6}}]}], "operation": "NewBodyFeatureOperation", "extent": {"type": "distance", "distance": 8, "direction": "PositiveExtentDirection"}, "thin": {"location_one": "Side1", "thickness_one": 1}, "body_names": ["N2"]}` | `{"profile": [{"profile": {"sketch": "S3", "at": [-20, 0]}}]}` |
| E4 | `extrude` | `{"sketches": [{"name": "S4", "plane": {"face": {"at": [20, 15, 10], "n": [0, 0, 1]}}, "curves": [{"circle": {"c": [30, 15], "r": 3}}]}], "operation": "CutFeatureOperation", "extent": {"type": "through_all", "direction": "NegativeExtentDirection"}}` | `{"profile": [{"profile": {"sketch": "S4", "at": [30, 15]}}]}` |
| E5 | `extrude` | `{"sketches": [{"name": "S5", "plane": "XZ", "curves": [{"line": [[60, 0], [80, 0]], "name": "a"}]}], "operation": "NewBodyFeatureOperation", "extent": {"type": "symmetric", "distance": 10, "full_length": true}, "solid": false}` | `{"profile": [{"open_profile": ["S5.a"]}]}` |

The case asks for Through All in the negative direction. The file and the readback have `isPositiveDirection` true, because the API ignored the direction in the call that was used (see [vocabulary.md](vocabulary.md#notes-on-the-fusion-api)). The hole is cut all the same.

## pilot_curves

**Every sketch curve type.** One sketch with lines, a circle, an arc, a point, a fitted spline, a control-point spline, an ellipse, an elliptical arc, a conic, a centre line, a construction line and a text. No body.

Base: `empty`. Files: [design](../files/pilot/pilot_curves.f3d), [readback](../readbacks/pilot/pilot_curves.json).

| Step | Recipe | Settings | References |
| --- | --- | --- | --- |
| S | `sketch` | `{"sketches": [{"name": "A", "plane": "XY", "curves": [{"line": [[0, 0], [20, 0]]}, {"line": [[20, 0], [20, 10]]}, {"line": [[20, 10], [0, 10]]}, {"line": [[0, 10], [0, 0]]}, {"circle": {"c": [30, 5], "r": 4}}, {"arc3": [[40, 0], [45, 5], [50, 0]]}, {"point": [55, 0]}, {"spline": [[60, 0], [65, 6], [70, 0]]}, {"cp_spline": {"points": [[80, 0], [85, 10], [95, 10], [100, 0]], "degree": 3}}, {"ellipse": {"c": [115, 5], "major": [125, 5], "minor_r": 4}}, {"ellipse_arc": {"c": [140, 0], "major": [10, 0], "minor": [0, 5], "start": 0, "sweep": 180}}, {"conic": {"start": [160, 0], "end": [180, 0], "apex": [170, 10], "rho": 0.5}}, {"line": [[0, 20], [20, 20]], "name": "cl", "centerline": true}, {"line": [[0, 25], [20, 25]], "construction": true}, {"text": {"expression": "'AB'", "height": 5, "font": "Arial", "corner": [0, 30], "diagonal": [30, 40], "h_align": "Left", "v_align": "Bottom", "spacing": 0}, "name": "t"}]}]}` |  |

## pilot_sketch_tools

**Sketch tools, constraints and a dimension.** On the top face of the block: a projected edge, a sketch fillet, a horizontal and a perpendicular constraint, and a driving diameter dimension that changes a circle from 6 mm to 7 mm. The block does not change.

Base: `block`. Files: [design](../files/pilot/pilot_sketch_tools.f3d), [readback](../readbacks/pilot/pilot_sketch_tools.json).

| Step | Recipe | Settings | References |
| --- | --- | --- | --- |
| F | `sketch` | `{"sketches": [{"name": "A", "plane": {"face": {"at": [20, 15, 10], "n": [0, 0, 1]}}, "curves": [{"line": [[5, 5], [25, 5]], "name": "a"}, {"line": [[25, 5], [25, 20]], "name": "b"}, {"circle": {"c": [10, 15], "r": 3}, "name": "c"}]}], "ops": [{"op": "project", "sketch": "A", "entities": [{"edge": {"at": [20, 0, 10]}}], "linked": true, "name": "pe"}, {"op": "fillet", "sketch": "A", "one": {"curve": "A.a"}, "two": {"curve": "A.b"}, "radius": 2, "name": "f"}], "constraints": [{"type": "horizontal", "sketch": "A", "a": {"curve": "A.a"}}, {"type": "perpendicular", "sketch": "A", "a": {"curve": "A.a"}, "b": {"curve": "A.b"}}], "dimensions": [{"type": "diameter", "sketch": "A", "a": {"curve": "A.c"}, "value": 7, "driving": true}]}` |  |

## pilot_svg

**Imported SVG.** Imports one closed triangle from an SVG file into an empty sketch. No body.

Base: `empty`. Files: [design](../files/pilot/pilot_svg.f3d), [readback](../readbacks/pilot/pilot_svg.json).

| Step | Recipe | Settings | References |
| --- | --- | --- | --- |
| S | `sketch` | `{"sketches": [{"name": "A", "plane": "XY", "curves": []}]}` |  |
| I | `import_svg` | `{"x": 0, "y": 0, "scale": 1}` | `{"sketch": {"sketch": "A"}}` |

## pilot_revolve_sweep_loft_pipe

**Revolve, Sweep, Loft and Pipe.** One separate solid from each tool: a 90 degree Revolve, a Sweep along a line, a Loft between two circles, and a circular Pipe.

Base: `empty`. Files: [design](../files/pilot/pilot_revolve_sweep_loft_pipe.f3d), [readback](../readbacks/pilot/pilot_revolve_sweep_loft_pipe.json).

| Step | Recipe | Settings | References |
| --- | --- | --- | --- |
| R | `revolve` | `{"sketches": [{"name": "S1", "plane": "XZ", "curves": [{"line": [[5, 0], [10, 0]]}, {"line": [[10, 0], [10, -8]]}, {"line": [[10, -8], [5, -8]]}, {"line": [[5, -8], [5, 0]]}]}], "operation": "NewBodyFeatureOperation", "extent": {"type": "angle", "angle": 90, "symmetric": false}}` | `{"profile": [{"profile": {"sketch": "S1", "at": [7, -4]}}], "axis": {"origin": "Z"}}` |
| W | `sweep` | `{"sketches": [{"name": "S2", "plane": "XY", "curves": [{"circle": {"c": [40, 0], "r": 3}}]}, {"name": "S3", "plane": "XZ", "curves": [{"line": [[40, 0], [40, -20]], "name": "p"}]}], "operation": "NewBodyFeatureOperation"}` | `{"profile": [{"profile": {"sketch": "S2", "at": [40, 0]}}], "path": [{"curve": "S3.p"}]}` |
| L | `loft` | `{"sketches": [{"name": "S4", "plane": "XY", "curves": [{"circle": {"c": [80, 0], "r": 10}}]}, {"name": "S5", "plane": "offset:XY:20", "curves": [{"circle": {"c": [80, 0], "r": 6}}]}], "operation": "NewBodyFeatureOperation", "sections": [{"entity": {"profile": {"sketch": "S4", "at": [80, 0]}}, "end": {"type": "free"}}, {"entity": {"profile": {"sketch": "S5", "at": [80, 0]}}, "end": {"type": "free"}}]}` |  |
| P | `pipe` | `{"sketches": [{"name": "S6", "plane": "XZ", "curves": [{"line": [[120, 0], [120, -30]], "name": "p"}]}], "operation": "NewBodyFeatureOperation", "section": "CircularPipeSectionType", "size": 6}` | `{"path": [{"curve": "S6.p"}]}` |

## pilot_rib

**Rib.** A 4 mm Rib from one line, up to the next face, on the L-shaped bracket. It grows away from the inner corner, and Fusion gives the Rib a warning (health state 1). The volume is 12554 mm3.

Base: `bracket`. Files: [design](../files/pilot/pilot_rib.f3d), [readback](../readbacks/pilot/pilot_rib.json).

| Step | Recipe | Settings | References |
| --- | --- | --- | --- |
| F | `rib` | `{"sketches": [{"name": "RS", "plane": "offset:XZ:15", "curves": [{"line": [[5, -25], [35, -5]], "name": "r"}]}], "thickness": 4, "extentType": "next", "isSymmetric": true}` | `{"curves": [{"curve": "RS.r"}], "target": {"body": "Base"}}` |

## pilot_web

**Web.** A 2 mm Web from one line, down to the floor of the tray. The volume grows from 10128 to 10944 mm3.

Base: `tray`. Files: [design](../files/pilot/pilot_web.f3d), [readback](../readbacks/pilot/pilot_web.json).

| Step | Recipe | Settings | References |
| --- | --- | --- | --- |
| F | `web` | `{"sketches": [{"name": "WS", "plane": "offset:XY:15", "curves": [{"line": [[3, 15], [37, 15]], "name": "a"}]}], "thickness": 2, "extentType": "next", "isSymmetric": true}` | `{"curves": [{"curve": "WS.a"}], "target": {"body": "Base"}}` |

## pilot_thread

**External Thread, not modelled.** A cosmetic M20x2.5 6g thread, 10 mm long, on the cylinder. Fusion also changes the radius of the cylinder from 10 to 9.89525 mm.

Base: `cyl`. Files: [design](../files/pilot/pilot_thread.f3d), [readback](../readbacks/pilot/pilot_thread.json).

| Step | Recipe | Settings | References |
| --- | --- | --- | --- |
| F | `thread` | `{"thread_type": "ISO Metric profile", "designation": "M20x2.5", "class": "6g", "internal": false, "full_length": false, "length": 10, "offset": 2, "location": "HighEndThreadLocation"}` | `{"faces": [{"face": {"at": [10, 0, 10]}}]}` |

## pilot_edge_treatments

**Fillet, Chamfer, Draft and rule Fillet.** One Fillet with a constant and a variable set, a Chamfer with two distances, a Draft of 3 degrees on one side face, and a rule Fillet on the edges of the top face.

Base: `block`. Files: [design](../files/pilot/pilot_edge_treatments.f3d), [readback](../readbacks/pilot/pilot_edge_treatments.json).

| Step | Recipe | Settings | References |
| --- | --- | --- | --- |
| F1 | `fillet` | `{"sets": [{"type": "constant", "radius": 2, "entities": [{"edge": {"at": [0, 0, 5]}}]}, {"type": "variable", "start": 1, "end": 3, "mid": [[0.5, 1.5]], "entities": [{"edge": {"at": [40, 0, 5]}}]}]}` |  |
| C1 | `chamfer` | `{"sets": [{"type": "two", "distance_one": 2, "distance_two": 3, "flipped": false, "entities": [{"edge": {"at": [40, 30, 5]}}]}]}` |  |
| D | `draft` | `{"angle": 3}` | `{"faces": [{"face": {"at": [0, 15, 5], "n": [-1, 0, 0]}}], "plane": {"face": {"at": [20, 15, 0], "n": [0, 0, -1]}}}` |
| FR | `fillet_rule` | `{"rule": "AllEdgesRuleFilletRuleType", "radius": 0.5, "topology": "RoundsOnlyRuleFilletTopologyType"}` | `{"faces_one": [{"face": {"at": [20, 15, 10], "n": [0, 0, 1]}}]}` |

## pilot_full_round

**Full round Fillet.** A full round Fillet replaces the face x = 40 between the top and the bottom face.

Base: `block`. Files: [design](../files/pilot/pilot_full_round.f3d), [readback](../readbacks/pilot/pilot_full_round.json).

| Step | Recipe | Settings | References |
| --- | --- | --- | --- |
| F | `fillet_full_round` |  | `{"side_one": {"face": {"at": [20, 15, 10], "n": [0, 0, 1]}}, "center": {"face": {"at": [40, 15, 5], "n": [1, 0, 0]}}, "side_two": {"face": {"at": [20, 15, 0], "n": [0, 0, -1]}}}` |

## pilot_shell_split

**Shell and Split Body.** A Shell with walls of 2 mm, open at the top, then Split Body with the plane z = 5. The result is two bodies.

Base: `block`. Files: [design](../files/pilot/pilot_shell_split.f3d), [readback](../readbacks/pilot/pilot_shell_split.json).

| Step | Recipe | Settings | References |
| --- | --- | --- | --- |
| SH | `shell` | `{"inside": 2}` | `{"faces": [{"face": {"at": [20, 15, 10], "n": [0, 0, 1]}}]}` |
| P1 | `construction_plane` | `{"method": "offset", "offset": 5}` | `{"plane": {"origin": "XY"}}` |
| SB | `split_body` | `{"extended": true}` | `{"bodies": [{"body": "Base"}], "tool": {"step": "P1"}}` |

## pilot_replace_scale_move

**Replace Face, Scale and Move.** The top face of `P1` moves up to z = 14, `P2` becomes twice as large about a corner, and `P1` moves by -30 mm in Y.

Base: `pair`. Files: [design](../files/pilot/pilot_replace_scale_move.f3d), [readback](../readbacks/pilot/pilot_replace_scale_move.json).

| Step | Recipe | Settings | References |
| --- | --- | --- | --- |
| P1 | `construction_plane` | `{"method": "offset", "offset": 14}` | `{"plane": {"origin": "XY"}}` |
| RF | `replace_face` |  | `{"faces": [{"face": {"at": [10, 10, 10], "n": [0, 0, 1]}}], "targets": [{"step": "P1"}]}` |
| SC | `scale` | `{"factor": 2}` | `{"entities": [{"body": "P2"}], "point": {"vertex": {"at": [30, 0, 0]}}}` |
| MV | `move` | `{"how": "xyz", "x": 0, "y": -30, "z": 0}` | `{"entities": [{"body": "P1"}]}` |

## pilot_combine_mirror_remove

**Combine, Mirror and Remove.** `T` and `B` are joined, the result is mirrored on the plane x = 30, and the original body is removed. One body `T (1)` of 20000 mm3 stays.

Base: `boxes2`. Files: [design](../files/pilot/pilot_combine_mirror_remove.f3d), [readback](../readbacks/pilot/pilot_combine_mirror_remove.json).

| Step | Recipe | Settings | References |
| --- | --- | --- | --- |
| CO | `combine` | `{"operation": "JoinFeatureOperation", "keep_tools": false}` | `{"target": {"body": "T"}, "tools": [{"body": "B"}]}` |
| PM | `construction_plane` | `{"method": "offset", "offset": 30}` | `{"plane": {"origin": "YZ"}}` |
| MI | `mirror` | `{"compute": "AdjustPatternCompute"}` | `{"entities": [{"body": "T"}], "plane": {"step": "PM"}}` |
| RM | `remove` |  | `{"entity": {"body": "T"}}` |

## pilot_silhouette

**Silhouette Split, faces only.** Splits the faces of the cylinder along its silhouette. The volume does not change; the face count grows from 3 to 6.

Base: `cyl`. Files: [design](../files/pilot/pilot_silhouette.f3d), [readback](../readbacks/pilot/pilot_silhouette.json).

| Step | Recipe | Settings | References |
| --- | --- | --- | --- |
| SI | `silhouette_split` | `{"operation": "SilhouetteSplitFacesOnlyOperation"}` | `{"body": {"body": "Base"}, "direction": {"origin": "XZ"}}` |

## pilot_patterns

**Rectangular, circular and path Pattern.** Three patterns of cut holes in the plate: 3 x 2 at 10 mm spacing, 4 about an axis, and 3 along an edge. The volume is 31324.5576 mm3.

Base: `plate`. Files: [design](../files/pilot/pilot_patterns.f3d), [readback](../readbacks/pilot/pilot_patterns.json).

| Step | Recipe | Settings | References |
| --- | --- | --- | --- |
| PR | `pattern_rect` | `{"q1": 3, "d1": 10, "distance_type": "SpacingPatternDistanceType", "q2": 2, "d2": 10}` | `{"entities": [{"step": "BF2"}], "dir1": {"origin": "X"}, "dir2": {"origin": "Y"}}` |
| E2 | `extrude` | `{"sketches": [{"name": "S2", "plane": {"face": {"at": [40, 40, 5], "n": [0, 0, 1]}}, "curves": [{"circle": {"c": [60, 40], "r": 2}}]}], "operation": "CutFeatureOperation", "extent": {"type": "through_all", "direction": "NegativeExtentDirection"}}` | `{"profile": [{"profile": {"sketch": "S2", "at": [60, 40]}}]}` |
| SK3 | `sketch` | `{"sketches": [{"name": "S3", "plane": {"face": {"at": [40, 45, 5], "n": [0, 0, 1]}}, "curves": [{"point": [40, 40], "name": "c"}]}]}` |  |
| AX | `construction_axis` | `{"method": "normal_at_point"}` | `{"face": {"face": {"at": [40, 45, 5], "n": [0, 0, 1]}}, "a": {"curve": "S3.c"}}` |
| PC | `pattern_circ` | `{"quantity": 4, "angle": 360}` | `{"entities": [{"step": "E2"}], "axis": {"step": "AX"}}` |
| E3 | `extrude` | `{"sketches": [{"name": "S4", "plane": {"face": {"at": [40, 45, 5], "n": [0, 0, 1]}}, "curves": [{"circle": {"c": [40, 75], "r": 1}}]}], "operation": "CutFeatureOperation", "extent": {"type": "through_all", "direction": "NegativeExtentDirection"}}` | `{"profile": [{"profile": {"sketch": "S4", "at": [40, 75]}}]}` |
| PP | `pattern_path` | `{"quantity": 3, "distance": 10, "distance_type": "SpacingPatternDistanceType"}` | `{"entities": [{"step": "E3"}], "path": [{"edge": {"at": [40, 80, 5]}}]}` |

The case asks for Through All in the negative direction. The file and the readback have `isPositiveDirection` true, because the API ignored the direction in the call that was used (see [vocabulary.md](vocabulary.md#notes-on-the-fusion-api)). The hole is cut all the same.

## pilot_patch_stitch

**Patch, Stitch and Unstitch.** Two Patches close the open box of surfaces, Stitch joins the three surface bodies, and Unstitch takes the top face off again. The result is two surface bodies.

Base: `surfbox`. Files: [design](../files/pilot/pilot_patch_stitch.f3d), [readback](../readbacks/pilot/pilot_patch_stitch.json).

| Step | Recipe | Settings | References |
| --- | --- | --- | --- |
| PA | `patch` | `{"operation": "NewBodyFeatureOperation"}` | `{"boundary": [{"edge": {"at": [20, 0, 0]}}, {"edge": {"at": [40, 15, 0]}}, {"edge": {"at": [20, 30, 0]}}, {"edge": {"at": [0, 15, 0]}}]}` |
| PB | `patch` | `{"operation": "NewBodyFeatureOperation"}` | `{"boundary": [{"edge": {"at": [20, 0, 10]}}, {"edge": {"at": [40, 15, 10]}}, {"edge": {"at": [20, 30, 10]}}, {"edge": {"at": [0, 15, 10]}}]}` |
| ST | `stitch` | `{"tolerance": 0.1, "operation": "NewBodyFeatureOperation"}` | `{"bodies": [{"body": "S1"}, {"body": {"at": [20, 15, 0]}}, {"body": {"at": [20, 15, 10]}}]}` |
| US | `unstitch` | `{"chain": false}` | `{"faces": [{"face": {"at": [20, 15, 10]}}]}` |

## pilot_boundary_fill

**Boundary Fill.** Fills the cell between the four side surfaces and two construction planes. The result is a new solid of 12000 mm3; the surface body stays.

Base: `surfbox`. Files: [design](../files/pilot/pilot_boundary_fill.f3d), [readback](../readbacks/pilot/pilot_boundary_fill.json).

| Step | Recipe | Settings | References |
| --- | --- | --- | --- |
| PL | `construction_plane` | `{"method": "offset", "offset": 0}` | `{"plane": {"origin": "XY"}}` |
| PT | `construction_plane` | `{"method": "offset", "offset": 10}` | `{"plane": {"origin": "XY"}}` |
| BF | `boundary_fill` | `{"operation": "NewBodyFeatureOperation", "cells": [[20, 15, 5]], "remove_tools": false}` | `{"tools": [{"body": "S1"}, {"step": "PL"}, {"step": "PT"}]}` |

## pilot_construction

**Construction geometry.** An axis through the hole, a point at a corner, a plane at 30 degrees through an edge, and a user coordinate system with an offset. The body does not change.

Base: `holed`. Files: [design](../files/pilot/pilot_construction.f3d), [readback](../readbacks/pilot/pilot_construction.json).

| Step | Recipe | Settings | References |
| --- | --- | --- | --- |
| A1 | `construction_axis` | `{"method": "circular_face"}` | `{"face": {"face": {"at": [25, 15, 5]}}}` |
| C1 | `construction_point` | `{"method": "point"}` | `{"entity": {"vertex": {"at": [40, 30, 10]}}}` |
| PA | `construction_plane` | `{"method": "angle", "angle": 30}` | `{"line": {"edge": {"at": [20, 0, 10]}}, "plane": {"face": {"at": [5, 5, 10], "n": [0, 0, 1]}}}` |
| U1 | `ucs` | `{"offset": [1, 2, 3]}` | `{"at": {"vertex": {"at": [0, 0, 10]}}}` |

The case asks for Through All in the negative direction. The file and the readback have `isPositiveDirection` true, because the API ignored the direction in the call that was used (see [vocabulary.md](vocabulary.md#notes-on-the-fusion-api)). The hole is cut all the same.

## pilot_base_feature

**Base Feature with a changed body.** A Base Feature with a box of 10 x 20 x 30 mm, whose body is then replaced by a box of 10 x 20 x 40 mm. The volume is 8000 mm3.

Base: `empty`. Files: [design](../files/pilot/pilot_base_feature.f3d), [readback](../readbacks/pilot/pilot_base_feature.json).

| Step | Recipe | Settings | References |
| --- | --- | --- | --- |
| BA | `base_feature` | `{"boxes": [{"min": [0, 0, 0], "max": [10, 20, 30], "name": "K"}]}` |  |
| UB | `update_base` | `{"min": [0, 0, 0], "max": [10, 20, 40]}` | `{"feature": {"step": "BA"}, "body": {"body": "K"}}` |

## pilot_sheet_hem

**Hem and flat pattern.** A flat Hem of 8 mm on one edge of the sheet-metal plate, then a flat pattern.

Base: `smplate`. Files: [design](../files/pilot/pilot_sheet_hem.f3d), [readback](../readbacks/pilot/pilot_sheet_hem.json).

| Step | Recipe | Settings | References |
| --- | --- | --- | --- |
| HE | `hem` | `{"type": "flat", "length": 8}` | `{"edge": {"edge": {"at": [60, 20, 2]}}}` |
| FP | `flat_pattern` |  | `{"stationary": {"face": {"at": [30, 20, 2], "n": [0, 0, 1]}}}` |

The case left out a value that the API requires; the build used this one: hem: bendPositionType is a required argument of set*Hem; first accepted member = StartEdgeBendPositionType.

## pilot_sheet_fold

**Bend from a sketch line.** Bends the plate by 90 degrees at a line in x = 40.

Base: `smplate`. Files: [design](../files/pilot/pilot_sheet_fold.f3d), [readback](../readbacks/pilot/pilot_sheet_fold.json).

| Step | Recipe | Settings | References |
| --- | --- | --- | --- |
| FO | `fold` | `{"sketches": [{"name": "S1", "plane": {"face": {"at": [30, 20, 2], "n": [0, 0, 1]}}, "curves": [{"line": [[40, 0], [40, 40]], "name": "b"}]}], "angle": 90}` | `{"stationary": {"face": {"at": [10, 20, 2], "n": [0, 0, 1]}}, "lines": [{"curve": "S1.b"}]}` |

The case left out a value that the API requires; the build used this one: fold: linePosition is a required argument of FoldBendLineDefinitions.add; used Center.

## pilot_sheet_flanges

**Base Flange and Contour Flange.** A Base Flange from a rectangle and a Contour Flange from two lines, 25 mm wide. The result is two sheet-metal bodies.

Base: `empty`. Files: [design](../files/pilot/pilot_sheet_flanges.f3d), [readback](../readbacks/pilot/pilot_sheet_flanges.json).

| Step | Recipe | Settings | References |
| --- | --- | --- | --- |
| BF | `base_flange` | `{"sketches": [{"name": "S1", "plane": "XY", "curves": [{"line": [[0, 0], [60, 0]]}, {"line": [[60, 0], [60, 40]]}, {"line": [[60, 40], [0, 40]]}, {"line": [[0, 40], [0, 0]]}]}], "side": "side_one"}` | `{"profile": [{"profile": {"sketch": "S1", "at": [30, 20]}}]}` |
| CF | `contour_flange` | `{"sketches": [{"name": "S2", "plane": "XZ", "curves": [{"line": [[100, 0], [130, 0]], "name": "a"}, {"line": [[130, 0], [130, -20]], "name": "b"}]}], "distance": 25}` | `{"curves": [{"curve": "S2.a"}, {"curve": "S2.b"}]}` |

## pilot_mesh_ops

**Seven mesh tools in a row.** Face groups, Remesh, Reduce, Smooth, Repair, Reverse Normal and Plane Cut (trim at z = 8) on a mesh cube. One mesh body.

Base: `meshcube`. Files: [design](../files/pilot/pilot_mesh_ops.f3d), [readback](../readbacks/pilot/pilot_mesh_ops.json).

| Step | Recipe | Settings | References |
| --- | --- | --- | --- |
| P1 | `construction_plane` | `{"method": "offset", "offset": 8}` | `{"plane": {"origin": "XY"}}` |
| MG | `mesh_groups` | `{"method": "FastGenerateFaceGroupsType"}` | `{"mesh": {"mesh_body": "M"}}` |
| RM | `mesh_remesh` | `{"method": "UniformRemeshType", "density": 0.3}` | `{"mesh": {"mesh_body": "M"}}` |
| RD | `mesh_reduce` | `{"method": "AdaptiveReduceType", "target": "ProportionMeshReduceTargetType", "proportion": 0.5}` | `{"mesh": {"mesh_body": "M"}}` |
| SM | `mesh_smooth` | `{"smoothness": 0.1}` | `{"mesh": {"mesh_body": "M"}}` |
| RP | `mesh_repair` | `{"type": "StitchAndRemoveMeshRepairType"}` | `{"mesh": {"mesh_body": "M"}}` |
| RN | `mesh_reverse_normal` |  | `{"mesh": {"mesh_body": "M"}}` |
| PC | `mesh_plane_cut` | `{"type": "trim", "flip": false, "fill": "minimal"}` | `{"mesh": {"mesh_body": "M"}, "plane": {"step": "P1"}}` |

## pilot_mesh_ops2

**Mesh Combine and Separate.** Merges a closed and an open mesh cube, then separates the result into shells. Two mesh bodies.

Base: `meshcube`. Files: [design](../files/pilot/pilot_mesh_ops2.f3d), [readback](../readbacks/pilot/pilot_mesh_ops2.json).

| Step | Recipe | Settings | References |
| --- | --- | --- | --- |
| M2 | `mesh_insert` | `{"mesh": "cube20_open", "body_names": ["M2"]}` |  |
| MC | `mesh_combine` | `{"operation": "MergeMeshCombineType"}` | `{"target": {"mesh_body": "M"}, "tools": [{"mesh_body": "M2"}]}` |
| SE | `mesh_separate` | `{"type": "ShellMeshSeparateType", "keep_body": false}` | `{"mesh": {"mesh_body": "M"}}` |

## pilot_mesh_ops3

**Tessellate, mesh Shell, Convert and Remove.** Tessellates the block and shells the mesh, converts a second mesh to a faceted solid, and removes a third mesh. One solid of 8000 mm3 with 12 faces and one mesh body.

Base: `block`. Files: [design](../files/pilot/pilot_mesh_ops3.f3d), [readback](../readbacks/pilot/pilot_mesh_ops3.json).

| Step | Recipe | Settings | References |
| --- | --- | --- | --- |
| TE | `tessellate` | `{"refinement": "MediumTessellateRefinementType", "body_names": ["TM"]}` | `{"bodies": [{"body": "Base"}]}` |
| SH | `mesh_shell` | `{"thickness": 1}` | `{"mesh": {"mesh_body": "TM"}}` |
| M3 | `mesh_insert` | `{"mesh": "cube20", "body_names": ["M3"]}` |  |
| CV | `mesh_convert` | `{"method": "FacetedMeshConvertMethodType"}` | `{"mesh": {"mesh_body": "M3"}}` |
| M4 | `mesh_insert` | `{"mesh": "cube20", "body_names": ["M4"]}` |  |
| RX | `mesh_remove` |  | `{"mesh": {"mesh_body": "M4"}}` |

## pilot_form

**Form box.** A T-spline box of 40 x 30 x 20 mm with 2 faces on each side. Fusion's readback contains the T-spline as text (`tspline`).

Base: `empty`. Files: [design](../files/pilot/pilot_form.f3d), [readback](../readbacks/pilot/pilot_form.json).

| Step | Recipe | Settings | References |
| --- | --- | --- | --- |
| F | `form` | `{"shape": "box", "length": 40, "width": 30, "height": 20, "faces": [2, 2, 2]}` |  |

## pilot_copies

**Copies of bodies between components.** Copy-paste of `P1` and cut-paste of `P2` into a new component `K`, then `P1` becomes a component of its own. Four bodies.

Base: `pair`. Files: [design](../files/pilot/pilot_copies.f3d), [readback](../readbacks/pilot/pilot_copies.json).

| Step | Recipe | Settings | References |
| --- | --- | --- | --- |
| C3 | `component` | `{"name": "K", "at": [0, 40, 0], "body": [10, 10, 10]}` |  |
| CP | `copy_paste` |  | `{"bodies": [{"body": "P1"}], "into": {"occ": "K:1"}}` |
| XP | `cut_paste` |  | `{"bodies": [{"body": "P2"}], "into": {"occ": "K:1"}}` |
| B2 | `body_to_component` |  | `{"body": {"body": "P1"}}` |

## pilot_assembly

**Component instances and positions.** Ground, a second instance, an independent copy, a moved occurrence with a captured position, a second move that is reverted, a joint origin, a rigid group and a contact set. `B:1` stays at (60, 0, 0), turned by 30 degrees.

Base: `assy`. Files: [design](../files/pilot/pilot_assembly.f3d), [readback](../readbacks/pilot/pilot_assembly.json).

| Step | Recipe | Settings | References |
| --- | --- | --- | --- |
| G | `ground` | `{"how": "ground", "value": true}` | `{"occ": {"occ": "A:1"}}` |
| I2 | `instance` | `{"at": [50, 40, 0]}` | `{"of": {"occ": "B:1"}}` |
| K2 | `component_copy` | `{"at": [0, 60, 0]}` | `{"of": {"occ": "B:1"}}` |
| M1 | `move_occurrence` | `{"at": [60, 0, 0], "rotate_z": 30}` | `{"occ": {"occ": "B:1"}}` |
| CA1 | `capture_position` |  |  |
| M2 | `move_occurrence` | `{"at": [70, 0, 0]}` | `{"occ": {"occ": "B:1"}}` |
| RV | `revert_position` |  |  |
| JO | `joint_origin` | `{"offset": [1, 0, 0]}` | `{"at": {"face": {"at": [20, 15, 10], "n": [0, 0, 1], "occ": "A:1"}}}` |
| RG | `rigid_group` | `{"include_children": true}` | `{"occs": [{"occ": "B:2"}, {"occ": "B (1):1"}]}` |
| CS | `contact_set` |  | `{"entities": [{"occ": "A:1"}, {"occ": "B:1"}]}` |

## pilot_joints

**Joint, as-built Joint and Motion Link.** Two revolute joints, the first with limits of -30 and 60 degrees, and a motion link between them with the ratio 30 to 60. The case also drives the first joint to 20 degrees, but Fusion reports 0 degrees for both joints in the finished design.

Base: `assy`. Files: [design](../files/pilot/pilot_joints.f3d), [readback](../readbacks/pilot/pilot_joints.json).

| Step | Recipe | Settings | References |
| --- | --- | --- | --- |
| I2 | `instance` | `{"at": [80, 0, 0]}` | `{"of": {"occ": "B:1"}}` |
| J1 | `joint` | `{"motion": "RevoluteJointType", "axis": "ZAxisJointDirection", "limits": {"rotate": {"min": -30, "max": 60, "rest": 0}}, "drive": {"rotate": 20}}` | `{"one": {"face": {"at": [55, 5, 0], "n": [0, 0, -1], "occ": "B:1"}}, "two": {"face": {"at": [20, 15, 10], "n": [0, 0, 1], "occ": "A:1"}}}` |
| J2 | `as_built_joint` | `{"motion": "RevoluteJointType", "axis": "ZAxisJointDirection"}` | `{"one": {"occ": "B:2"}, "two": {"occ": "A:1"}, "at": {"face": {"at": [85, 5, 10], "n": [0, 0, 1], "occ": "B:2"}}}` |
| ML | `motion_link` | `{"motion_one": "RevoluteJointRotateMotionType", "motion_two": "RevoluteJointRotateMotionType", "value_one": 30, "value_two": 60}` | `{"one": {"step": "J1"}, "two": {"step": "J2"}}` |

## pilot_constrain_arrange

**Assembly constraint and Arrange.** One face-to-face constraint, then Arrange on a 100 x 100 mm plane. Arrange adds the component `Arrange1` with new instances and keeps the old ones, so the design has four bodies and 26000 mm3.

Base: `assy`. Files: [design](../files/pilot/pilot_constrain_arrange.f3d), [readback](../readbacks/pilot/pilot_constrain_arrange.json).

| Step | Recipe | Settings | References |
| --- | --- | --- | --- |
| AC | `assembly_constraint` | `{"relationships": [{"one": {"face": {"at": [55, 5, 0], "n": [0, 0, -1], "occ": "B:1"}}, "two": {"face": {"at": [20, 15, 10], "n": [0, 0, 1], "occ": "A:1"}}, "mate": true, "value": 0}]}` |  |
| AR | `arrange` | `{"solver": "Arrange2DRectangularSolverType", "length": 100, "width": 100}` | `{"occs": [{"occ": "A:1"}, {"occ": "B:1"}], "plane": {"origin": "XY"}}` |

## pilot_timeline

**Timeline edits.** A user parameter that changes later, an edited Extrude, a moved item, a renamed feature, a suppressed feature, a group, a deleted feature, and the timeline marker rolled back to before `Extrude4`. The file is saved in that rolled-back state.

Base: `block`. Files: [design](../files/pilot/pilot_timeline.f3d), [readback](../readbacks/pilot/pilot_timeline.json).

| Step | Recipe | Settings | References |
| --- | --- | --- | --- |
| UP | `user_param` | `{"name": "w", "expression": "5 mm", "unit": "mm", "comment": "pilot"}` |  |
| E1 | `extrude` | `{"sketches": [{"name": "S1", "plane": {"face": {"at": [20, 15, 10], "n": [0, 0, 1]}}, "curves": [{"circle": {"c": [10, 10], "r": 3}}]}], "operation": "CutFeatureOperation", "extent": {"type": "distance", "distance": {"expr": "-w"}, "direction": "PositiveExtentDirection"}}` | `{"profile": [{"profile": {"sketch": "S1", "at": [10, 10]}}]}` |
| E2 | `extrude` | `{"sketches": [{"name": "S2", "plane": {"face": {"at": [20, 15, 10], "n": [0, 0, 1]}}, "curves": [{"circle": {"c": [30, 10], "r": 3}}]}], "operation": "JoinFeatureOperation", "extent": {"type": "distance", "distance": 4, "direction": "PositiveExtentDirection"}}` | `{"profile": [{"profile": {"sketch": "S2", "at": [30, 10]}}]}` |
| E3 | `extrude` | `{"sketches": [{"name": "S3", "plane": {"face": {"at": [20, 15, 10], "n": [0, 0, 1]}}, "curves": [{"circle": {"c": [30, 22], "r": 3}}]}], "operation": "JoinFeatureOperation", "extent": {"type": "distance", "distance": 4, "direction": "PositiveExtentDirection"}}` | `{"profile": [{"profile": {"sketch": "S3", "at": [30, 22]}}]}` |
| E4 | `extrude` | `{"sketches": [{"name": "S4", "plane": {"face": {"at": [20, 15, 10], "n": [0, 0, 1]}}, "curves": [{"circle": {"c": [10, 22], "r": 3}}]}], "operation": "JoinFeatureOperation", "extent": {"type": "distance", "distance": 4, "direction": "PositiveExtentDirection"}}` | `{"profile": [{"profile": {"sketch": "S4", "at": [10, 22]}}]}` |
| EP | `edit_param` | `{"name": "w", "expression": "6 mm"}` |  |
| RD | `redefine` | `{"set": {"extent": {"type": "distance", "distance": 5, "direction": "PositiveExtentDirection"}}}` | `{"feature": {"step": "E2"}}` |
| RR | `redefine_refs` |  | `{"feature": {"step": "E3"}, "profile": [{"profile": {"sketch": "S3", "at": [30, 22]}}]}` |
| CP9 | `construction_plane` | `{"method": "offset", "offset": 50}` | `{"plane": {"origin": "XY"}}` |
| RO | `reorder` |  | `{"feature": {"step": "CP9"}, "before": {"step": "E1"}}` |
| NM | `rename` | `{"name": "Hole 1"}` | `{"entity": {"step": "E1"}}` |
| SU | `suppress` | `{"value": true}` | `{"feature": {"step": "E3"}}` |
| GR | `group` | `{"name": "G1", "collapsed": true, "suppressed": false}` | `{"first": {"step": "E1"}, "last": {"step": "E2"}}` |
| DE | `delete_feature` |  | `{"feature": {"step": "E4"}}` |
| RT | `roll_to` | `{"before": true}` | `{"feature": {"step": "E3"}}` |

The case left out a value that the API requires; the build used this one: redefine: ExtrudeFeature.setOneSideExtent needs taperAngle; passed 0 deg.

## pilot_document

**Document properties.** Inch units, a material, an appearance on one face, an opacity, a hidden sketch, an attribute, a named view, a canvas, a decal and a Zebra analysis on the block. The solid does not change.

Base: `block`. Files: [design](../files/pilot/pilot_document.f3d), [readback](../readbacks/pilot/pilot_document.json).

| Step | Recipe | Settings | References |
| --- | --- | --- | --- |
| DS | `doc_settings` | `{"units": "InchDistanceUnits"}` |  |
| MA | `material` | `{"name": "Aluminum 6061"}` | `{"entity": {"body": "Base"}}` |
| AP | `appearance` | `{"name": "Paint - Enamel Glossy (Red)"}` | `{"entity": {"face": {"at": [20, 15, 10], "n": [0, 0, 1]}}}` |
| OP | `opacity` | `{"value": 0.5}` | `{"entity": {"body": "Base"}}` |
| VI | `visibility` | `{"value": false}` | `{"entity": {"sketch": "BS1"}}` |
| AT | `attribute` | `{"group": "suite", "name": "k", "value": "v"}` | `{"entity": {"body": "Base"}}` |
| NV | `named_view` | `{"name": "V1", "eye": [100, 100, 100], "target": [20, 15, 5], "up": [0, 0, 1]}` |  |
| CN | `canvas` | `{"opacity": 50}` | `{"plane": {"origin": "XY"}}` |
| DC | `decal` | `{"at": [20, 15, 10], "opacity": 1}` | `{"faces": [{"face": {"at": [20, 15, 10], "n": [0, 0, 1]}}]}` |
| AN | `analysis` | `{"type": "zebra"}` | `{"bodies": [{"body": "Base"}]}` |

## pilot_direct

**Direct design.** The block becomes a direct design, without a timeline, and then gets a round pocket 5 mm deep.

Base: `block`. Files: [design](../files/pilot/pilot_direct.f3d), [readback](../readbacks/pilot/pilot_direct.json).

| Step | Recipe | Settings | References |
| --- | --- | --- | --- |
| DT | `design_type` | `{"type": "DirectDesignType"}` |  |
| E1 | `extrude` | `{"sketches": [{"name": "S1", "plane": {"face": {"at": [20, 15, 10], "n": [0, 0, 1]}}, "curves": [{"circle": {"c": [20, 15], "r": 5}}]}], "operation": "CutFeatureOperation", "extent": {"type": "distance", "distance": -5, "direction": "PositiveExtentDirection"}}` | `{"profile": [{"profile": {"sketch": "S1", "at": [20, 15]}}]}` |

## pilot_base_lblock

**Fillet of an inner corner.** A 3 mm Fillet on the inner edge of the L-shaped block. The Fillet adds material: 24038.6283 mm3.

Base: `lblock`. Files: [design](../files/pilot/pilot_base_lblock.f3d), [readback](../readbacks/pilot/pilot_base_lblock.json).

| Step | Recipe | Settings | References |
| --- | --- | --- | --- |
| F1 | `fillet` | `{"sets": [{"type": "constant", "radius": 3, "entities": [{"edge": {"at": [20, 20, 10]}}]}]}` |  |

## pilot_base_surf

**Symmetric Thicken.** Thickens one surface with 2 mm and Symmetric. The API stores 4 mm and applies it on each side, so the wall is 8 mm thick and the solid has 6400 mm3.

Base: `surf`. Files: [design](../files/pilot/pilot_base_surf.f3d), [readback](../readbacks/pilot/pilot_base_surf.json).

| Step | Recipe | Settings | References |
| --- | --- | --- | --- |
| F | `thicken` | `{"thickness": 2, "operation": "NewBodyFeatureOperation", "symmetric": true}` | `{"faces": [{"face": {"at": [20, 0, 10]}}]}` |

## pilot_base_surfl

**Stitch of two surfaces.** Stitches two surface bodies that share one edge. One surface body with 2 faces.

Base: `surfl`. Files: [design](../files/pilot/pilot_base_surfl.f3d), [readback](../readbacks/pilot/pilot_base_surfl.json).

| Step | Recipe | Settings | References |
| --- | --- | --- | --- |
| F | `stitch` | `{"tolerance": 0.1, "operation": "NewBodyFeatureOperation"}` | `{"bodies": [{"body": "S1"}, {"body": "S2"}]}` |
