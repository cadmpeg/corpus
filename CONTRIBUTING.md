# Contributing to cadmpeg/corpus

All donations follow the clean-room and provenance rules in [cadmpeg/cadmpeg LEGAL.md](https://github.com/cadmpeg/cadmpeg/blob/main/LEGAL.md). Read that document before submitting files.

## Donation requirements (CC0-1.0)

Every contributor-donated specimen, specification, and readback must satisfy all of the following:

1. **Authored by you from a blank or default template.** Do not submit customer, third-party, or downloaded parts unless they belong to a maintainer-curated public-domain track.
2. **Permissive CAD license.** Your CAD license terms must permit public redistribution of exported files. Educational, student, and trial EULAs often prohibit sharing outputs—check before donating.
3. **CC0-1.0 dedication.** You dedicate the donated files, specs, and readbacks under [CC0-1.0](LICENSE).
4. **Clean-room automation boundary.** Using a CAD application's public user scripting or automation API (for example, Autodesk Fusion's Python API) solely to author synthetic geometry and read back measurements is permitted. Do **not** commit vendor SDK headers, type stubs, binaries, or vendor-copyrighted sample scripts.
5. **Embedded metadata / PII notice.** Raw CAD exports (`.f3d`, `.f3z`, `.sldprt`, `.ipt`, and similar formats) can embed local usernames, file paths, machine names, or CAD account display names. Because this repository is public and CC0-1.0, check whether you are comfortable sharing that metadata before uploading.

## Repository hygiene

- **Append-only binaries:** Most CAD container formats (`.f3d`, `.f3z`, `.FCStd`, etc.) are compressed archives that do not delta-compress in Git. Treat committed files as append-only; do not bulk re-export unchanged fixtures in place on minor CAD version updates.
- **Directory caps:** Keep `files/` strictly for CAD specimens and mirror subdirectories by tool or category in `files/` and `readbacks/`. Keep every directory under `datasets/` at **500 or fewer direct entries** so GitHub's web UI never truncates directory listings.
- **File size caps:** Individual files in Git must be **25 MB or smaller**. For datasets over ~500 MB or individual files over 25 MB, open a [dataset proposal issue](.github/ISSUE_TEMPLATE/dataset-proposal.md) first to discuss release-asset hosting.
- **Batching large uploads:** GitHub's pull request diff viewer caps at 300 files. When each design includes one CAD file plus one readback (~2 files per design), **start with a small pilot PR** (e.g., 20–50 designs) to align on layout and manifest fields, then submit remaining designs in batches of roughly **140 designs per PR** (~280 files).
- **Windows line endings:** `.gitattributes` marks `datasets/*/*/files/**` as `binary` so CAD files (including ASCII formats such as `.step`, `.igs`, and `.sat`) keep exact bytes on checkout.

## Manifest format and local validation

Each dataset lives under `datasets/<format>/<dataset-name>/` with a `README.md` and `manifest.toml`.

Use `[dataset]` defaults in `manifest.toml` for fields shared across the dataset (`format`, `author`, `authoring_app`, `authoring_app_version`, `license`, `acquisition_date`, optional `generator` and `source_url`), and override only per-file differences in `[[file]]` entries. See [schema/manifest.example.toml](schema/manifest.example.toml).

Before opening a pull request, run the stdlib-only Python 3.11+ validator locally:

```sh
python3 scripts/validate_corpus.py
python3 -m unittest discover -q -s scripts -p 'test_*.py'
```

On Windows, invoke `py -3` instead of `python3`.

## Pull request checklist

- Complete the checkboxes in [`.github/PULL_REQUEST_TEMPLATE.md`](.github/PULL_REQUEST_TEMPLATE.md), including DCO sign-off and the CC0-1.0 / authorship / EULA donation certification.
- PRs are squash-merged once `DCO sign-off` and `Validate corpus` pass and a maintainer approves.
