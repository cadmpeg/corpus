<!-- SPDX-License-Identifier: CC0-1.0 -->
# Scripts that run inside Fusion

These scripts build designs from `cases.jsonl` and `bases.json` through Fusion's public Python API, read the values back and export the `.f3d` files.

| File | Task |
| --- | --- |
| `dm_suite.py` | Entry point: reads the job, builds each case in a new empty design, exports it, writes the readback |
| `suite_core.py` | Units, enum names, references by position, sketches |
| `suite_recipes.py` | One function per recipe of [vocabulary.md](../vocabulary.md#recipes) |
| `suite_readback.py` | The readback |
| `dm_scrub.py` | Replaces local folders and account names in the readback |

## Version

These are the versions of 2026-12-22. The 37 pilot designs were built on 2026-12-21 with earlier versions, which were not kept. The changes since then are in the distance helpers, the enum names, fixes to recipes, the readback of meshes, and the cleaning step.

So these scripts show how the pilot designs were built, but a new run does not repeat them exactly. Two known differences:

- A Through All extent now stores the direction that the case asks for. In `pilot_extrude_forms`, `pilot_patterns` and `pilot_construction` it did not.
- The readback of a mesh body now has one entry per value (`nodes`, `triangles`, `face_groups` and so on). In the pilot readbacks it has only the name and an error.

## Use

1. Replace `<FIXTURES_DIR>` in `dm_suite.py` with a folder of your own that has a subfolder `queue`.
2. Write `queue/suite_job.json` with full paths: `{"cases": ".../cases.jsonl", "bases": ".../bases.json", "out": "...", "ids": ["pilot_extrude"]}`. Without `ids`, all cases are built.
3. Run `dm_suite.py` as a script in Fusion. It stops after 240 seconds (`time_limit_s` in the job changes that). If `queue/suite_result.json` has `"more": true`, run it again; finished cases are skipped.
