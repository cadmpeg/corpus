# Security and takedown policy

## Private reports

Use [GitHub private vulnerability reporting](https://github.com/cadmpeg/corpus/security/advisories/new) for:

- Takedown requests containing sensitive personal, legal, ownership, or EULA details.
- Suspected clean-room, licensing, or provenance violations whose public disclosure would expose confidential or non-public information.
- Concerns about sensitive embedded metadata (such as unintended personal information) in a donated CAD file.

Include the affected file path(s), commit or release tag, the basis for the concern, and the requested remedy. Do not attach CAD files or third-party material you are not entitled to share.

## Public issues

Use a public GitHub issue for ordinary manifest bugs, validator issues, and non-sensitive provenance or licensing questions.

## Scope of binary removal

Where a takedown or provenance concern is substantiated, maintainers will remove the affected files from `main`, work with GitHub Support to purge affected Git history where feasible, delete any affected immutable release, and publish a clean dataset under a new version tag. Because public Git repositories and release archives may already have been forked, cloned, or cached by third parties, complete erasure across all external copies is necessarily best-effort.
