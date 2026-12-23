<!-- SPDX-License-Identifier: CC0-1.0 -->
# Case format and vocabulary

`cases.jsonl` has one design per line, `bases.json` the base models. Both use the steps and recipes that this file defines. Together they are enough to build every design again, by script or by hand.

## A case

| Key | Content |
| --- | --- |
| `id` | Name of the design and of its files |
| `mode` | `api`: built through Fusion's public Python API |
| `recipe` | The tool that the case uses, or `sequence` for a list of steps |
| `base` | The base model |
| `tool`, `factor`, `tests` | Labels for people |
| `params` | Settings of the recipe. `params.steps` is a list of `{"id", "recipe", "params", "refs"}` |
| `refs` | Faces, edges, bodies and so on that the recipe uses, found by position |
| `readback` | Groups of values to read back; see [readbacks.md](readbacks.md) |
| `expect` | Our estimate of volume and body count from before the build. A different result is kept as a result. |

## Rules

1. Each case starts from a new empty design. Nothing is opened, copied or imported from an existing design. The design is exported with `FusionArchiveExportOptions` and closed without saving.
2. The design is parametric unless a `design_type` step changes it. Document units are mm unless a `doc_settings` step changes them. Z is up.
3. Order: base steps, `params.setup`, `params.sketches`, the feature, `params.after`. A step does the same with its own `sketches`.
4. Lengths are mm and angles are degrees. They go to Fusion as `"<n> mm"` and `"<n> deg"` expressions, counts and fractions as expressions without a unit. `{"expr": "w*2"}` in place of a number is a literal expression.
5. An absent key means that the property is not set. If the API requires a value there, the builder records its choice in the readback under `api_required_defaults`.
6. Enums are the Fusion API names, except the short words in the recipe table.
7. If a step fails, the case is not exported. A feature with a warning in the timeline is exported; the readback records its health state.
8. The timeline marker stays at the end, unless the case has a `roll_to` step. No Compute All.
9. Features, sketches and components keep their default names, except where a `name` or `body_names` key gives one. `body_names` names the new bodies of the step in the order of `feature.bodies`.

Step ids: the main feature of a case is `F`. Base steps have the ids in `bases.json`.

## References

| Form | Meaning |
| --- | --- |
| `{"face": {"at": [x,y,z], "n": [i,j,k]}}` | The face with the smallest distance to `at`. `at` lies in the interior of the face when the reference is resolved, in root space. With `n`, only planar faces whose outward normal is within 1 degree of `n` count. |
| `{"edge": {"at": [x,y,z]}}` | The edge with the smallest distance to `at`, an interior point of the edge |
| `{"vertex": {"at": [x,y,z]}}` | The nearest vertex |
| `{"body": "Base"}`, `{"body": {"at": [x,y,z]}}` | A solid or surface body by name, or the nearest body |
| `{"mesh_body": "M"}` | A mesh body by name |
| `{"origin": "XY"}` | Origin geometry of the root: `XY`, `XZ`, `YZ`, `X`, `Y`, `Z`, `O` |
| `{"step": "id"}` | The feature or construction object that the step made |
| `{"sketch": "S"}`, `{"curve": "S.a"}` | A sketch, or a named curve, point or text of it |
| `{"profile": {"sketch": "S", "at": [u,v]}}` | The smallest sketch profile that contains the point, in sketch coordinates. With `"space": "model"`, `at` is a root-space point. |
| `{"open_profile": ["S.a", "S.b"]}` | `createOpenProfile` of these curves, no chaining |
| `{"occ": "A:1"}` | An occurrence by name |

`face`, `edge` and `vertex` take `"occ": "A:1"`: look only at the proxies of that occurrence; `at` stays in root space. Resolve a reference at the moment its step runs, on visible and hidden bodies alike. If two candidates are within 0.001 mm, stop and report.

Joint geometry: a planar face gives `createByPlanarFace(face, null, CenterKeyPoint)`, a cylindrical face `createByNonPlanarFace(face, MiddleKeyPoint)`, an edge `createByCurve(edge, MiddleKeyPoint)` or `CenterKeyPoint` for a circle, a vertex or sketch point `createByPoint`, a joint-origin step its joint origin.

## Extents

| Form | Meaning |
| --- | --- |
| `{"type": "distance", "distance": d, "direction": "PositiveExtentDirection", "taper": a}` | `DistanceExtentDefinition`. Keep the sign of `d` in the expression. `taper` absent = no taper argument. |
| `{"type": "through_all", "direction", "taper"}` | `ThroughAllExtentDefinition` |
| `{"type": "to_entity", "entity": ref, "offset": d, "chained": false, "direction_hint": [..]}` | `ToEntityExtentDefinition`. Set a nonzero offset after the feature is added. |
| `{"type": "symmetric", "distance": d, "full_length": true}` | `setSymmetricExtent` |
| `{"type": "two_sides", "one": e, "two": e}` | `setTwoSidesExtent`. Each side is one of the first three forms. |

Extrude `start`: `{"type": "offset", "offset": d}` or `{"type": "from_entity", "entity": ref, "offset": d}`.

## Sketches

`{"name", "plane", "curves", "space", "project_edges"}`. `plane` is `"XY"`, `"XZ"`, `"YZ"`, `"offset:XY:7"` (make that construction plane first, one timeline item), a face, or a construction-plane step. Name the sketch `name`.

- Coordinates are sketch coordinates. With `"space": "model"` they are root-space points; convert each with `modelToSketchSpace`. On XZ, sketch y is model -Z.
- Use `addWithoutEdges` on a face, and `add` when `project_edges` is true.
- Curves with an identical end point share one `SketchPoint`. Add no constraint and no dimension that the case does not list.
- Draw the curves in list order and each line from its first point to its second.

Curves: `line [[a],[b]]`; `circle {c, r}`; `arc3 [start, on, end]`; `point [u,v]`; `spline [fit points]` (`closed`: true sets isClosed); `cp_spline {points, degree}`; `ellipse {c, major: end point of the major axis, minor_r}`; `ellipse_arc {c, major, minor: axis vectors with their radii as lengths, start, sweep}`; `conic {start, end, apex, rho}`; `text {expression, height, font, corner, diagonal, h_align, v_align, spacing}` with `setAsMultiLine`. Flags: `name`, `construction`, `centerline`.

The `sketch` recipe also takes lists, applied in the order `ops`, `constraints`, `dimensions`:

- `ops`: `{op, sketch, name, ...}`; `name` names the first new curve. `project` (entities linked); `include` (entities); `intersect` (entities); `project_cut_edges` (body); `project_to_surface` (faces curves type direction); `fillet` (one two radius); `chamfer` (one two distance distance_two angle); `polygon` (center edges angle radius inscribed); `slot` (kind start end width); `copy` (curves x y); `move` (curves x y); `redefine` (plane). `sketch` is the target; `project_to_surface` takes its curves from another sketch.
- `constraints`: `{type, sketch, ...}`. `coincident` (a b); `collinear` (a b); `concentric` (a b); `midpoint` (a b); `parallel` (a b); `perpendicular` (a b); `horizontal` (a); `horizontal_points` (a b); `vertical` (a); `vertical_points` (a b); `tangent` (a b); `smooth` (a b); `equal` (a b); `symmetry` (a b axis); `polygon` (curves); `offset` (curves offset); `offset_two` (curves offset); `rect_pattern` (entities dir1 dir2 q1 d1 q2 d2 distance_type); `circ_pattern` (entities center quantity angle); `line_on_surface` (a face); `line_parallel_surface` (a face); `coincident_surface` (a face).
- `dimensions`: `{type, sketch, value, driving, name, ...}`; set `value` after creation, put the text 10 mm to the right of and above the first entity. `distance` (a b orientation); `offset` (a b); `angle` (a b); `diameter` (a); `radius` (a); `major` (a); `minor` (a); `concentric` (a b); `tangent_distance` (a b); `linear_diameter` (a b). `distance` with one line `a` measures between its end points; with `a` and `b` both are sketch points.

## Base models

| Name | Model | Solid volume (mm3) |
| --- | --- | ---: |
| `empty` | New empty design | 0.0000 |
| `block` | Body `Base`: x 0..40, y 0..30, z 0..10 | 12000.0000 |
| `holed` | `block` with a hole of diameter 10 through at (20, 15) | 11214.6018 |
| `cyl` | Body `Base`: cylinder of radius 10 about Z, z 0..20 | 6283.1853 |
| `lblock` | Body `Base`: L outline (0,0) (40,0) (40,20) (20,20) (20,40) (0,40), z 0..20 | 24000.0000 |
| `boxes2` | Overlapping bodies `T`: x, y -20..20, z 0..10, and `B`: x, y -10..10, z 0..20 | 24000.0000 |
| `pair` | Separate bodies `P1`: x 0..20, and `P2`: x 30..50; both y 0..20, z 0..10 | 8000.0000 |
| `plate` | Body `Base`: x, y 0..80, z 0..5, with a hole of diameter 4 through at (10, 10) (step `BF2`, the pattern seed) | 31937.1681 |
| `tray` | Body `Base`: x 0..40, y 0..30, z 0..20, with a pocket x 3..37, y 3..27, z 3..20 | 10128.0000 |
| `bracket` | Body `Base`: floor x 0..40, z 0..5 and wall x 0..5, z 5..30, both y 0..30 | 9750.0000 |
| `surf` | Surface body `S1`: plane y = 0, x 0..40, z 0..20 | 0.0000 |
| `surfx` | Surface bodies `S1`: plane y = 0, x 0..40, z 0..20, and `S2`: plane x = 20, y -10..10, z 0..20 | 0.0000 |
| `surfl` | Surface bodies `S1`: plane y = 0, x 0..40, z 0..20, and `S2`: plane x = 40, y 0..30, z 0..20; they share the edge x = 40, y = 0 | 0.0000 |
| `surfbox` | Surface body `S1`: the four side faces of x 0..40, y 0..30, z 0..10, open at top and bottom | 0.0000 |
| `assy` | Component `A` (`A:1` at the origin, body `ABody` 40 x 30 x 10) and component `B` (`B:1` at (50, 0, 0), body `BBody` 10 x 10 x 10) | 13000.0000 |
| `smplate` | Body `Base`: x 0..60, y 0..40, z 0..2, converted to sheet metal at its top face | 4800.0000 |
| `meshcube` | Mesh body `M`: x, y, z 0..20 | 0.0000 |

## Recipes

The recipes that the base models and the cases use. Every recipe also takes `setup`, `sketches`, `after` and `body_names`. Bold keys are required.

| Recipe | API | Params | References | Notes |
| --- | --- | --- | --- | --- |
| `sequence` | - | **steps** |  | `steps` is a list of steps, built in order. No main feature. |
| `sketch` | Sketches | constraints, dimensions, ops |  | Creates `sketches`, then `ops`, `constraints`, `dimensions` in list order. See Sketches. |
| `extrude` | ExtrudeFeatures | **operation**, **extent**, start, solid, thin | profile, participants | `solid` default true. `start` default the profile plane. `thin`: {location_one, thickness_one, location_two, thickness_two} for setThinExtrude; side two only for two_sides. |
| `revolve` | RevolveFeatures | **operation**, **extent**, solid, project_axis | profile, axis, participants | extent: {type:"angle", angle, symmetric} (symmetric: `angle` on each side), {type:"two_angles", one, two}, {type:"to_entity", entity, direction_hint}, {type:"two_to_entities", one, two}. |
| `sweep` | SweepFeatures | **operation**, solid, distance_one, distance_two, orientation, taper, twist, extent, scaling, flipped, solid_orientation | profile, path, guide_rail, guide_surfaces, solid_body, aligned_axis, twist_axis, participants | `path` and `guide_rail`: list of curves or edges, made into one Path without chaining. Distances are path fractions 0..1. With `solid_body` use createInputForSolid. |
| `loft` | LoftFeatures | **operation**, **sections**, solid, closed, merge_tangent, start_alignment, end_alignment, rails, centerline | participants | `sections`: ordered [{entity: ref, end: {type: free\|direction\|tangent\|smooth\|point_sharp\|point_tangent, angle, weight}}]. `rails`: [ref or list of refs]. `centerline`: list of refs, one Path. A tangent or smooth end needs an edge as the section; the API refuses it for a face. |
| `pipe` | PipeFeatures | **operation**, **section**, **size**, hollow, thickness, distance_one, distance_two | path, participants | `section`: PipeSectionTypes name. |
| `rib` | RibFeatures | **thickness**, **extentType**, depth, draftAngle, filletRadius, isExtended, isFlipped, isSymmetric, isThicknessFromTop | curves, target | Property names of RibFeatureInput and WebFeatureInput. `extentType`: "next" (setToNextExtent) or "distance" (setDistanceExtent with `depth`). An absent key is not set. By default the rib of base `bracket` grows from the line away from the corner and gets a warning; `isFlipped` true fills the corner. |
| `web` | WebFeatures | **thickness**, **extentType**, depth, draftAngle, filletRadius, isExtended, isFlipped, isSymmetric, isThicknessFromTop | curves, target | As rib. |
| `thread` | ThreadFeatures | **thread_type**, **designation**, **class**, **internal**, right_handed, modeled, full_length, length, offset, location | faces | A cosmetic external thread also changes the diameter of the whole cylinder. `right_handed` default true, `modeled` false, `full_length` true. `location`: ThreadLocations name. |
| `fillet` | FilletFeatures | **sets**, rolling_ball |  | `sets`: ordered. {type:"constant", radius}, {type:"chord", chord}, {type:"asymmetric", offset_one, offset_two, flipped}, {type:"variable", start, end, mid:[[position, radius]]}. Every set has `entities` (edges and faces) and may have `tangent_chain` (default true), `continuity` (SurfaceContinuityTypes name, default tangent), `weight` (default 1). |
| `fillet_rule` | FilletFeatures (rule) | **rule**, **radius**, topology | faces_one, faces_two | `rule`: RuleFilletRuleTypes name. `topology`: RuleFilletTopologyTypes name. |
| `fillet_full_round` | FilletFeatures (full round) |  | side_one, center, side_two |  |
| `chamfer` | ChamferFeatures | **sets**, corner |  | `sets`: ordered. {type:"equal", distance}, {type:"two", distance_one, distance_two, flipped}, {type:"angle", distance, angle, flipped}. Every set has `entities` and may have `tangent_chain` (default true). `corner`: ChamferCornerTypes name. |
| `shell` | ShellFeatures | inside, outside, tangent_chain, shell_type | faces, bodies | `faces` to remove, or `bodies` for a closed shell. |
| `draft` | DraftFeatures | angle, angle_two, symmetric, flipped, tangent_chain, parting, parting_type, moving_direction | faces, plane, curves | `angle_two`: setTwoAngles. `parting`: fixed\|moving (setFixedPartingLineDraftFeatureType, setMovingPartingLineDraftFeatureType); `curves` go to partingLineCurves, `parting_type` to partingLineType. `parting` = moving always gives `moving_direction`, a MovingPartingLineDirections name. |
| `move` | MoveFeatures | **how**, x, y, z, design_space, angle, distance, matrix | entities, line, from, to | `how`: free (`matrix` row-major 16, mm), xyz, along (`line`, `distance`), rotate (`line`, `angle`), point_to_point (`from`, `to`), point_to_position (`from`, x, y, z). `design_space` default true. |
| `scale` | ScaleFeatures | factor, x, y, z | entities, point |  |
| `replace_face` | ReplaceFaceFeatures | tangent_chain | faces, targets |  |
| `split_body` | SplitBodyFeatures | extended | bodies, tool |  |
| `silhouette_split` | SilhouetteSplitFeatures | **operation** | body, direction | `operation`: SilhouetteSplitOperations name. |
| `combine` | CombineFeatures | **operation**, keep_tools, new_component | target, tools |  |
| `mirror` | MirrorFeatures | compute, combine | entities, plane |  |
| `pattern_rect` | RectangularPatternFeatures | **q1**, **d1**, **distance_type**, q2, d2, sym1, sym2, compute, suppress | entities, dir1, dir2 | Always give `q2`, `d2` and `dir2`: without them the API adds a second direction with 3 instances at distance 0, that is coincident copies. `compute`: PatternComputeOptions name, default adjust. `suppress`: element ids (integers) for suppressedElementsIds, set on the created feature. |
| `pattern_circ` | CircularPatternFeatures | **quantity**, **angle**, symmetric, compute, suppress | entities, axis |  |
| `pattern_path` | PathPatternFeatures | **quantity**, **distance**, **distance_type**, start, flip, symmetric, along_path, compute | entities, path |  |
| `boundary_fill` | BoundaryFillFeatures | **operation**, **cells**, remove_tools | tools | `cells`: points; select the bRepCells whose cellBody contains one of them. |
| `remove` | RemoveFeatures |  | entity |  |
| `copy_paste` | CopyPasteBodies |  | bodies, into | `into`: component that owns the pasted body; absent = the same component. |
| `cut_paste` | CutPasteBodies |  | bodies, into |  |
| `thicken` | ThickenFeatures | **thickness**, **operation**, symmetric, chain, thicken_type | faces | Faces of surface bodies only. Pass `thickness` as given. With `symmetric` the API stores twice the value and applies the stored value to each side: 2 is stored as 4 mm and gives a wall of 8 mm. |
| `patch` | PatchFeatures | **operation**, continuity, weight, group_edges, flip | boundary, interior | `boundary`: a profile, or a list of curves and edges. |
| `stitch` | StitchFeatures | **tolerance**, **operation** | bodies |  |
| `unstitch` | UnstitchFeatures | chain | faces |  |
| `construction_plane` | ConstructionPlanes | **method**, offset, angle, distance | plane, plane2, line, line2, a, b, c, face, path | `method`: offset, angle, tangent, two_planes, two_edges, three_points, tangent_at_point, on_path (`distance` = path fraction), offset_through_point. |
| `construction_axis` | ConstructionAxes | **method** | face, plane, plane2, a, b, edge | `method`: circular_face, perpendicular_at_point, two_planes, two_points, edge, normal_at_point. |
| `construction_point` | ConstructionPoints | **method** | edge, edge2, plane, plane2, plane3, entity, a | `method`: two_edges, three_planes, edge_plane, center, point. |
| `ucs` | UserCoordinateSystems | offset, angles | at | `offset`, `angles`: [x, y, z]. |
| `base_feature` | BaseFeatures | **boxes** |  | Between startEdit and finishEdit, add one body per box from a TemporaryBRepManager box. `boxes`: [{min, max, name}]. |
| `update_base` | BaseFeature.updateBody | **min**, **max** | feature, body | Replaces the named source body by a new box. |
| `to_sheet_metal` | BRepBody.convertToSheetMetal |  | face | Rule: librarySheetMetalRules.item(0), "Steel (mm)". |
| `base_flange` | FlangeFeatures | **side** | profile | `side`: side_one, side_two, symmetric. New body. |
| `contour_flange` | createContourFlangeInput | **distance**, distance_two, symmetric, side, radius | curves |  |
| `fold` | FoldFeatures | **angle**, line_position, radius | stationary, lines | Bend from sketch lines. `line_position`: center, start, end (FoldBendLinePositionTypes). `angle` keeps its sign; there is no flip. |
| `flat_pattern` | Component.createFlatPattern |  | stationary |  |
| `hem` | HemFeatures | **type**, length, gap, radius, angle, setback, flipped, bend_position | edge | `type`: flat, open, rolled, rope, teardrop, double. The API requires a bend position; the build accepts `StartEdgeBendPositionType`. |
| `mesh_insert` | MeshBodies.addByTriangleMeshData | **mesh** |  | In a base feature. `mesh`: "cube20" (0..20 on each axis, 8 nodes, 12 outward triangles) or "cube20_open" (the same without the two z = 20 triangles). |
| `tessellate` | TessellateFeatures | **refinement**, surface_deviation, normal_deviation, max_edge, aspect, quads | bodies | `normal_deviation` is a plain number of degrees, 1 to 41. |
| `mesh_combine` | MeshCombineFeatures | **operation**, keep_tools, new_component, algorithm | target, tools |  |
| `mesh_convert` | MeshConvertFeatures | **method**, resolution, accuracy, faces, operation, preprocess_holes | mesh |  |
| `mesh_groups` | MeshGenerateFaceGroupsFeatures | **method**, angle, min_size, tolerance | mesh |  |
| `mesh_plane_cut` | MeshPlaneCutFeatures | type, flip, fill | mesh, plane | `type`: trim, split_body, split_faces. `fill`: none, minimal, uniform. An absent key keeps the default. |
| `mesh_reduce` | MeshReduceFeatures | **method**, **target**, deviation, proportion, count | mesh |  |
| `mesh_remesh` | MeshRemeshFeatures | **method**, density, shape, sharp_edges, boundaries | mesh |  |
| `mesh_remove` | MeshRemoveFeatures |  | mesh |  |
| `mesh_repair` | MeshRepairFeatures | **type**, rebuild, density, offset | mesh |  |
| `mesh_reverse_normal` | MeshReverseNormalFeatures |  | mesh |  |
| `mesh_separate` | MeshSeparateFeatures | **type**, keep_body, multiple_bodies | mesh |  |
| `mesh_shell` | MeshShellFeatures | **thickness** | mesh |  |
| `mesh_smooth` | MeshSmoothFeatures | **smoothness** | mesh |  |
| `form` | FormFeatures T-spline inputs | **shape**, length, width, height, diameter, diameter_two, faces, direction |  | `shape`: box, plane, cylinder, sphere, torus, quadball; on XY, centred at the origin. `faces`: face counts in dialog order. |
| `component` | Occurrences.addNewComponent | **name**, at, rotate_z, body | in | New component at translation `at`, turned `rotate_z` about Z. `body`: [dx, dy, dz], a New Body Extrude of the rectangle 0..dx, 0..dy, built inside the component; body name `<name>Body`. `in`: parent occurrence, default root. |
| `instance` | Occurrences.addExistingComponent | **at**, rotate_z | of, in | `of`: an occurrence whose component is placed again. |
| `component_copy` | Occurrences.addNewComponentCopy | **at**, rotate_z | of |  |
| `body_to_component` | BRepBody.createComponent |  | body |  |
| `move_occurrence` | Occurrence.transform2 | **at**, rotate_z | occ | Absolute pose. |
| `capture_position` | Snapshots.add |  |  |  |
| `revert_position` | Snapshots.revertPendingSnapshot |  |  |  |
| `ground` | Occurrence.isGrounded, isGroundToParent | **how**, **value** | occ | `how`: ground, to_parent. |
| `joint` | Joints | **motion**, axis, slide_axis, yaw_axis, angle, offset, flipped, limits, drive | one, two | `motion`: JointTypes name. Axes: JointDirections names. `limits`: {rotate\|slide\|slide_two\|pitch\|yaw\|roll: {min, max, rest}}; for a planar joint `slide` is primarySlideLimits and `slide_two` secondarySlideLimits. `drive`: same keys, a value set after creation. |
| `as_built_joint` | AsBuiltJoints | **motion**, axis, slide_axis, limits, drive | one, two, at | `one`, `two`: occurrences. `at`: joint geometry, absent for rigid. |
| `joint_origin` | JointOrigins | angle, offset, flipped | at | `offset`: [x, y, z]. |
| `rigid_group` | RigidGroups | include_children | occs |  |
| `motion_link` | MotionLinks | **motion_one**, **motion_two**, **value_one**, **value_two**, reversed | one, two | `motion_one`, `motion_two`: JointMotionTypes names. |
| `contact_set` | ContactSets |  | entities |  |
| `assembly_constraint` | AssemblyConstraints | **relationships** |  | `relationships`: [{one, two, mate, value}] for GeometricRelationships.add, no bias points; `value` absent = pass null. |
| `arrange` | ArrangeFeatures | **solver**, **length**, **width** | occs, plane | The feature adds component `Arrange1` with an `Envelope1` that holds new instances; the given occurrences stay. |
| `roll_to` | TimelineObject.rollTo | **before** | feature | The marker stays there at export. |
| `suppress` | TimelineObject.isSuppressed | **value** | feature |  |
| `reorder` | TimelineObject.reorder |  | feature, before | `before` absent: to the end. |
| `group` | TimelineGroups.add | **name**, collapsed, suppressed | first, last |  |
| `delete_feature` | deleteMe |  | feature |  |
| `rename` | name | **name** | entity | For an occurrence, set the name of its component. |
| `user_param` | UserParameters.add | **name**, **expression**, **unit**, comment, favorite |  |  |
| `edit_param` | Parameter.expression | name, expression, role, value | feature | Either `name` (user parameter) with `expression`, or `role` of the step's feature with `value`. |
| `redefine` | feature property edit | **set** | feature | A distance extent without `taper` passes 0 deg. Rolls before the feature, sets `set` (keys of that recipe) on it, rolls to the end. |
| `redefine_refs` | feature input edit |  | feature, profile, faces, plane | As `redefine`, for the named inputs. |
| `doc_settings` | UnitsManager, preferences | units, orientation |  | `units`: DistanceUnits name. `orientation`: "z_up" or "y_up", the default modelling orientation; set it before the design is created and restore it afterwards. |
| `design_type` | Design.designType | **type** |  | `type`: DirectDesignType. |
| `material` | physical material | **name** | entity | From the Fusion Material Library. |
| `appearance` | appearance | **name** | entity | From the Fusion Appearance Library. |
| `visibility` | isLightBulbOn | **value** | entity |  |
| `opacity` | opacity | **value** | entity |  |
| `attribute` | Attributes.add | **group**, **name**, **value** | entity |  |
| `named_view` | NamedViews.add | **name**, **eye**, **target**, **up** |  |  |
| `canvas` | Canvases | opacity, flip_h, flip_v, through | plane | Image: a generated 64 x 32 PNG, left half red, right half blue. |
| `decal` | Decals | **at**, opacity, chain | faces | Image as canvas. |
| `analysis` | design.analyses | **type**, distance | bodies, direction | `type`: zebra, draft, curvature_map, section (`direction` = the section plane). |
| `import_svg` | Sketch.importSVG | **x**, **y**, **scale** | sketch | SVG: one closed path, the triangle (0,0) (20,0) (0,10). |

## Notes on the Fusion API

Seen in Fusion 2706.1.17 while we built these cases:

- `setOneSideExtent` ignores its direction argument for a `ThroughAllExtentDefinition`. The direction is the property `isPositiveDirection` of the extent definition.
- A symmetric Thicken stores twice the value that it gets and applies the stored value on each side.
- A cosmetic external thread changes the diameter of the whole cylinder.
- `RectangularPatternFeatures` without a second direction adds one with 3 instances at distance 0, that is coincident copies. The cases always give the second direction.
- A component's first occurrence is created with `isGroundToParent` true, and it does not move until that is false.
