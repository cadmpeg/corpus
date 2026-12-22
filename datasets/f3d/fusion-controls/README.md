<!-- SPDX-License-Identifier: CC0-1.0 -->
# Fusion controls

Synthetic Autodesk Fusion designs with known settings. Every design has a description of how it was built and a readback: what Fusion itself reported about the finished design. A decoder can be compared with the readback without a copy of Fusion.

This is the pilot group: 37 designs that together use most of the modelling tools. Most of them combine several steps. The main set, in which each design differs from a base model in one setting, follows in the same layout.

Some of these designs may not decode in cadmpeg yet. They are included on purpose.

## Layout

| Path | Content |
| --- | --- |
| `files/pilot/<id>.f3d` | The design, exactly as Fusion exported it |
| `readbacks/pilot/<id>.json` | Fusion's readback of that design |
| `specs/pilot.md` | One section per design: base model, steps, result |
| `specs/vocabulary.md` | What the keys, references, base models and recipes mean |
| `specs/readbacks.md` | What the readback fields mean, and their units |
| `specs/cases.jsonl`, `specs/bases.json` | The same cases and base models as data |
| `specs/generate_cases.py` | Writes those two data files |
| `specs/fusion/` | The scripts that run inside Fusion: they build the designs from the data files and write the readbacks |
| `manifest.toml` | Checksum, notes and links for each design |

A design, its readback, its section in `specs/pilot.md` and its line in `specs/cases.jsonl` all have the same id.

## How the designs were made

- Fusion 2706.1.17, on 2026-12-21.
- A script built every design through Fusion's public Python API. Each one starts from a new empty design; no existing model was opened or imported.
- The script read the values back in the same session, exported the design with `FusionArchiveExportOptions`, and closed it without saving. The exported file was not opened again for the readback.
- In `readbacks/pilot/pilot_document.json` the folder of the canvas and decal image is replaced by `<local>`. Nothing else in the readbacks was changed.

If the description and the readback disagree, the readback is right. `specs/pilot.md` names the cases where Fusion did something else than we asked for.

## The scripts

The scripts in `specs/fusion/` are the versions of 2026-12-22. The 37 pilot designs were built one day earlier with earlier versions, which were not kept. The changes since then are in the distance helpers, the enum names, fixes to recipes, the readback of meshes, and the cleaning step. `generator` in the manifest names the entry point of these later versions. [specs/fusion/README.md](specs/fusion/README.md) says what a new run would do differently.

## Not included

- Eight pilot cases that Fusion refused to build, so there is no file: `boss`, `configuration`, `faces`, `holes`, `sheet_corner`, `sheet_edges`, `surfaces` and `untrim`.
- Node and triangle counts of the mesh bodies in `pilot_mesh_ops`, `pilot_mesh_ops2` and `pilot_mesh_ops3`. The API call failed, and the readback has the error message in that place.

## Licence

CC0-1.0, for the designs, readbacks, descriptions and scripts.
