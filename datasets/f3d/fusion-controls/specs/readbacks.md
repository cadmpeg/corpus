<!-- SPDX-License-Identifier: CC0-1.0 -->
# Readback format

One JSON file per design, in `readbacks/`, with the id of the design as its name.

## Top level

| Key | Content |
| --- | --- |
| `id`, `file` | Id of the case and name of the design file |
| `license`, `app_version`, `units` | Licence, Fusion version, units of the readback |
| `case` | The case as it was built. It equals the line in `cases.jsonl`, except for the key `_names_done`, a mark that the build script left in two mesh cases |
| `cloud` | How the design was exported |
| `readback` | What Fusion reported, see below |
| `api_required_defaults` | Values that the case left out, that the API requires, and that the build script chose |
| `expect`, `expect_mismatch` | Our estimate from before the build, and where Fusion's result differs from it |
| `notes`, `status`, `export_ok`, `secs` | Remarks, result and duration of the build |

## `readback`

Keys that end in `_mm`, `_mm2` and `_mm3` are in mm, mm2 and mm3. A `value` of a parameter is in Fusion's internal units, that is cm and radians; its `expression` is the text with the unit. Angles of joints (`rotationValue`, limits) are in radians too.

| Key | Content |
| --- | --- |
| `bodies` | Per body: name, component, solid or surface, volume, area, counts of faces, edges, vertices and shells, bounding box, visibility, occurrence |
| `volume_mm3`, `area_mm2`, `bbox_mm` | Totals over all bodies in root space, each occurrence counted. Volume counts solids only |
| `body_count`, `mesh_body_count` | Number of solid and surface bodies, and of mesh bodies |
| `timeline` | Per item: index, name, type, `isSuppressed`, `isRolledBack`, `healthState`, message, group. Also the marker position, the count and the groups. A direct design has no timeline and gives an error here |
| `faces` | Per body, each face: geometry type, area, centroid, normal at the centroid |
| `edges` | Per body, each edge: geometry type, length, end points |
| `params` | User and model parameters: name, expression, value, unit, role, feature |
| `feature_props` | Per step of the case and of its base model that made an object: step id, recipe, name, health state, and every property that the API could read |
| `sketches` | Per sketch: origin, axes, curves with their flags, number of points, texts, constraints, dimensions, profile areas |
| `occurrences` | Per occurrence: path, component, `transform2` as a 4 x 4 matrix by rows with the translation in mm, grounded flags, visibility |
| `joints` | Joints, as-built joints, joint origins, motion links, rigid groups and contact sets |
| `cyl_faces` | Per cylindrical face: axis origin, axis, radius |
| `mesh`, `tspline`, `sheet_metal` | Mesh bodies, the T-spline of a Form as text, the sheet-metal rule |
| `appearance`, `views`, `attributes` | Materials and appearances, named views, attributes |
| `canvases`, `decals`, `analyses` | Names of these objects |

A group is present if the case lists it in its own `readback` key; `bodies`, the totals of volume and count, `timeline`, `canvases`, `decals` and `analyses` are always present.

A text that starts with `API_ERR`, or an `error` key, stands where the API refused to give a value. A common one is "Didn't roll editing feature back": Fusion gives some inputs of a feature only while the timeline stands before that feature. Such a value is unknown, not empty.

`healthState`: 0 healthy, 1 warning, 2 error, 3 suppressed, 4 rolled back, 5 unknown.
