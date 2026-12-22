# cadmpeg corpus

Public CC0-1.0 CAD test specimens and systematic control sets for [cadmpeg](https://github.com/cadmpeg/cadmpeg).

This repository hosts bulk CAD datasets, written design specifications, and authoring-application readbacks that would bloat `cadmpeg/cadmpeg` if committed there directly. Fast offline fixtures actively read by `cadmpeg/cadmpeg` unit and integration tests continue to live in `cadmpeg/cadmpeg/corpus/`.

## Repository layout

```text
datasets/
  <format>/               # Lowercase format key (e.g., f3d, sldprt, inventor, step)
    <dataset-name>/       # Named dataset (e.g., fusion-controls)
      README.md           # Authoring app/version, methodology, readback format, spec notes
      manifest.toml       # Per-dataset manifest with [dataset] defaults and [[file]] entries
      specs/              # Design specifications and optional contributor-authored generator scripts
      readbacks/          # Ground-truth readbacks mirrored in <group>/ subdirs (<=500 entries/dir)
      files/              # Raw CAD specimens only, grouped in <group>/ subdirs (<=500 entries/dir)
```

See [schema/manifest.example.toml](schema/manifest.example.toml) for the manifest format and [CONTRIBUTING.md](CONTRIBUTING.md) for donation guidelines.

## Consuming datasets

### 1. Checksum-verified release archives (recommended for CI and tooling)

Published datasets are distributed as versioned, immutable GitHub Release archives (`<format>-<dataset>-v<N>.tar.gz` plus `SHA256SUMS`) under tags of the form `<format>/<dataset>/v<N>` (for example, `f3d/fusion-controls/v1`).

Pin datasets by their archive **SHA-256** and treat download URLs as replaceable mirrors. Because releases are immutable, a published tag and its archive bytes never change.

### 2. Sparse, blobless Git clone (for contributors)

To inspect metadata or work on one dataset without downloading all binaries across every format:

```sh
git clone --filter=blob:none --sparse https://github.com/cadmpeg/corpus.git cadmpeg-corpus
cd cadmpeg-corpus
git sparse-checkout set scripts schema datasets/f3d/fusion-controls
```

## Licensing

- **Corpus data (`datasets/`):** Contributor-donated CAD files, specifications, readbacks, dataset documentation, and contributor-authored generator scripts under `datasets/` are dedicated to the public domain under **CC0-1.0** ([LICENSE](LICENSE)), unless an individual script carries an explicit `SPDX-License-Identifier: Apache-2.0` header.
- **Repository tooling (`scripts/`, `.github/`):** Licensed under **Apache-2.0** ([LICENSE-CODE](LICENSE-CODE)).
- **Third-party public-domain tracks:** Any maintainer-curated third-party public-domain dataset (for example, `LicenseRef-NIST-PD`) is governed by the `license` field in its `manifest.toml`, preserves its publisher disclaimer, and is not stamped CC0.

## Provenance and takedowns

Clean-room and provenance rules follow [cadmpeg/cadmpeg LEGAL.md](https://github.com/cadmpeg/cadmpeg/blob/main/LEGAL.md).

If you believe any file in this repository infringes a right, violates a CAD EULA, or originates from a forbidden source, please report it via [SECURITY.md](SECURITY.md) (for sensitive matters) or open a GitHub issue. Because binary files in a public Git repository and published release archives cannot be undone by `git revert` alone, substantiated binary takedowns require org-admin intervention plus GitHub Support assistance and deleting the affected immutable release (re-issuing a clean dataset under a new version tag). Such removal is necessarily best-effort, as third-party forks, clones, cached views, or pull request references may retain prior copies.
