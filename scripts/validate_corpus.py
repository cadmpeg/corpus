#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Validate datasets under `datasets/<format>/<dataset-name>/`.

Checks manifest syntax and effective required fields (after `[dataset]`
defaults), SHA-256 digests, orphan files under `files/`, referenced `readback`
and `spec_path` targets, path/symlink/cross-platform filename safety, file size
caps, and per-directory entry caps.

Requires Python 3.11+ (stdlib only). Exits 0 when `datasets/` has no datasets.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import os
import re
import sys
from pathlib import Path
from typing import Any

if sys.version_info < (3, 11):
    sys.exit("validate_corpus.py requires Python 3.11 or newer (stdlib tomllib).")

import tomllib

SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
WINDOWS_ILLEGAL_CHARS = set('<>:"|?*')
WINDOWS_RESERVED_NAMES = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}

INHERITABLE_DEFAULTS = (
    "format",
    "author",
    "authoring_app",
    "authoring_app_version",
    "license",
    "acquisition_date",
    "generator",
    "source_url",
)

REQUIRED_EFFECTIVE_FIELDS = (
    "filename",
    "format",
    "author",
    "authoring_app",
    "authoring_app_version",
    "acquisition_date",
    "license",
    "sha256",
    "notes",
)

ALLOWED_LICENSES = ("CC0-1.0", "LicenseRef-NIST-PD")
DEFAULT_MAX_FILE_BYTES = 25 * 1024 * 1024  # 25 MiB
DEFAULT_MAX_DIR_ENTRIES = 500


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _validate_portable_segment(segment: str, context: str, errors: list[str]) -> bool:
    ok = True
    if not segment or segment in (".", ".."):
        errors.append(f"{context}: invalid path segment {segment!r}")
        return False
    if segment != segment.strip(" .") or segment.endswith(".") or segment.endswith(" "):
        errors.append(f"{context}: segment has leading/trailing space or trailing dot: {segment!r}")
        ok = False
    if any(ch in WINDOWS_ILLEGAL_CHARS or ord(ch) < 32 for ch in segment):
        errors.append(f"{context}: segment contains control or Windows-illegal characters: {segment!r}")
        ok = False
    stem = segment.split(".", 1)[0].upper()
    if stem in WINDOWS_RESERVED_NAMES:
        errors.append(f"{context}: segment uses Windows reserved name: {segment!r}")
        ok = False
    return ok


def _resolve_relative_path(
    dataset_dir: Path,
    raw_path: str,
    context: str,
    errors: list[str],
    required_prefix: str | None = None,
) -> Path | None:
    if not isinstance(raw_path, str) or not raw_path:
        errors.append(f"{context}: must be a non-empty string")
        return None
    if "\\" in raw_path:
        errors.append(f"{context}: use forward slashes, not backslashes: {raw_path!r}")
        return None
    if raw_path.startswith("/"):
        errors.append(f"{context}: path must be relative, not absolute: {raw_path!r}")
        return None

    parts = raw_path.split("/")
    for part in parts:
        if not _validate_portable_segment(part, context, errors):
            return None

    if required_prefix is not None and parts[0] != required_prefix:
        errors.append(f"{context}: path must live under {required_prefix}/: {raw_path!r}")
        return None

    candidate = dataset_dir.joinpath(*parts)
    if candidate.is_symlink():
        errors.append(f"{context}: symlink not allowed: {raw_path!r}")
        return None

    try:
        resolved_root = dataset_dir.resolve(strict=True)
        resolved = candidate.resolve(strict=True)
    except FileNotFoundError:
        errors.append(f"{context}: referenced file does not exist: {raw_path!r}")
        return None

    if not resolved.is_relative_to(resolved_root):
        errors.append(f"{context}: path escapes dataset directory: {raw_path!r}")
        return None
    if not resolved.is_file():
        errors.append(f"{context}: path is not a regular file: {raw_path!r}")
        return None
    return candidate


def _check_tree_hygiene(
    dataset_dir: Path,
    label: str,
    errors: list[str],
    max_file_bytes: int,
    max_dir_entries: int,
) -> set[str]:
    """Check symlinks, cross-platform names, size limits, dir caps, and collect `files/` paths."""
    files_on_disk: set[str] = set()
    dataset_root = dataset_dir.resolve()

    for current_root, dirnames, filenames in os.walk(dataset_dir, followlinks=False):
        current_path = Path(current_root)
        rel_dir = current_path.relative_to(dataset_dir)
        rel_dir_label = f"{label}/{rel_dir.as_posix()}" if rel_dir != Path(".") else label

        direct_entries = sorted(dirnames) + sorted(filenames)
        if len(direct_entries) > max_dir_entries:
            errors.append(
                f"{rel_dir_label}: has {len(direct_entries)} direct entries "
                f"(max {max_dir_entries}); group into subdirectories"
            )

        seen_lower: dict[str, str] = {}
        for name in direct_entries:
            _validate_portable_segment(name, f"{rel_dir_label}/{name}", errors)
            lower = name.lower()
            if lower in seen_lower:
                errors.append(
                    f"{rel_dir_label}: case-insensitive filename collision between "
                    f"{seen_lower[lower]!r} and {name!r}"
                )
            else:
                seen_lower[lower] = name

        kept_dirs: list[str] = []
        for dirname in dirnames:
            dpath = current_path / dirname
            if dpath.is_symlink():
                errors.append(f"{rel_dir_label}/{dirname}: symlinks are not allowed")
            else:
                kept_dirs.append(dirname)
        dirnames[:] = kept_dirs

        for filename in filenames:
            fpath = current_path / filename
            rel_file = fpath.relative_to(dataset_dir).as_posix()
            if fpath.is_symlink():
                errors.append(f"{label}/{rel_file}: symlinks are not allowed")
                continue
            if not fpath.resolve().is_relative_to(dataset_root):
                errors.append(f"{label}/{rel_file}: escapes dataset directory")
                continue

            size = fpath.stat().st_size
            if size > max_file_bytes:
                errors.append(
                    f"{label}/{rel_file}: file size {size} bytes exceeds limit "
                    f"{max_file_bytes} bytes ({max_file_bytes // (1024 * 1024)} MiB)"
                )

            if rel_file.startswith("files/"):
                files_on_disk.add(rel_file)

    return files_on_disk


def validate_dataset(
    dataset_dir: Path,
    format_slug: str,
    dataset_slug: str,
    max_file_bytes: int = DEFAULT_MAX_FILE_BYTES,
    max_dir_entries: int = DEFAULT_MAX_DIR_ENTRIES,
) -> tuple[int, list[str]]:
    errors: list[str] = []
    label = f"datasets/{format_slug}/{dataset_slug}"

    if not SLUG_RE.match(format_slug):
        errors.append(f"{label}: invalid format directory name {format_slug!r}")
    if not SLUG_RE.match(dataset_slug):
        errors.append(f"{label}: invalid dataset directory name {dataset_slug!r}")

    if not (dataset_dir / "README.md").is_file():
        errors.append(f"{label}: missing required README.md")

    manifest_path = dataset_dir / "manifest.toml"
    if not manifest_path.is_file():
        errors.append(f"{label}: missing required manifest.toml")
        return 0, errors

    files_on_disk = _check_tree_hygiene(
        dataset_dir, label, errors, max_file_bytes=max_file_bytes, max_dir_entries=max_dir_entries
    )

    try:
        with manifest_path.open("rb") as handle:
            manifest: dict[str, Any] = tomllib.load(handle)
    except tomllib.TOMLDecodeError as exc:
        errors.append(f"{label}/manifest.toml: invalid TOML: {exc}")
        return 0, errors

    dataset_table = manifest.get("dataset")
    if not isinstance(dataset_table, dict):
        errors.append(f"{label}/manifest.toml: missing required [dataset] table")
        dataset_table = {}
    else:
        for req in ("name", "format", "description"):
            val = dataset_table.get(req)
            if not isinstance(val, str) or not val.strip():
                errors.append(f"{label}/manifest.toml: [dataset].{req} must be a non-empty string")
        ds_fmt = dataset_table.get("format")
        if isinstance(ds_fmt, str) and ds_fmt != format_slug:
            errors.append(
                f"{label}/manifest.toml: [dataset].format {ds_fmt!r} does not match directory {format_slug!r}"
            )
        ds_name = dataset_table.get("name")
        if isinstance(ds_name, str) and ds_name != dataset_slug:
            errors.append(
                f"{label}/manifest.toml: [dataset].name {ds_name!r} does not match directory {dataset_slug!r}"
            )

    entries = manifest.get("file")
    if not isinstance(entries, list) or not entries:
        errors.append(f"{label}/manifest.toml: must contain at least one [[file]] entry")
        return 0, errors

    listed_files: set[str] = set()
    for idx, raw_entry in enumerate(entries, start=1):
        ctx = f"{label}/manifest.toml [[file]] #{idx}"
        if not isinstance(raw_entry, dict):
            errors.append(f"{ctx}: entry must be a table")
            continue

        effective: dict[str, Any] = {}
        for key in INHERITABLE_DEFAULTS:
            if key in dataset_table:
                effective[key] = dataset_table[key]
        effective.update(raw_entry)

        for field in REQUIRED_EFFECTIVE_FIELDS:
            val = effective.get(field)
            if not isinstance(val, str) or not val.strip():
                errors.append(f"{ctx}: missing or empty required field {field!r}")

        entry_fmt = effective.get("format")
        if isinstance(entry_fmt, str) and entry_fmt and entry_fmt != format_slug:
            errors.append(
                f"{ctx}: format {entry_fmt!r} does not match dataset format {format_slug!r}"
            )

        acq_date = effective.get("acquisition_date")
        if isinstance(acq_date, str) and acq_date.strip():
            try:
                datetime.date.fromisoformat(acq_date)
            except ValueError:
                errors.append(
                    f"{ctx}: acquisition_date must be a valid YYYY-MM-DD date, got {acq_date!r}"
                )

        lic = effective.get("license")
        if isinstance(lic, str) and lic.strip():
            if lic not in ALLOWED_LICENSES:
                errors.append(
                    f"{ctx}: unsupported license {lic!r} (allowed: {', '.join(ALLOWED_LICENSES)})"
                )
            elif lic != "CC0-1.0":
                src = effective.get("source_url")
                if not isinstance(src, str) or not src.strip():
                    errors.append(f"{ctx}: source_url is required when license is {lic!r}")

        for opt_str in ("generator", "source_url", "spec_id"):
            if opt_str in effective and not isinstance(effective[opt_str], str):
                errors.append(f"{ctx}: {opt_str} must be a string")

        sha = effective.get("sha256")
        sha_valid = isinstance(sha, str) and bool(SHA256_RE.match(sha))
        if isinstance(sha, str) and sha.strip() and not sha_valid:
            errors.append(f"{ctx}: sha256 must be 64 lowercase hex characters, got {sha!r}")

        filename = effective.get("filename")
        if isinstance(filename, str) and filename:
            if filename in listed_files:
                errors.append(f"{ctx}: duplicate filename {filename!r}")
            else:
                listed_files.add(filename)
                resolved = _resolve_relative_path(
                    dataset_dir, filename, f"{ctx} (filename)", errors, required_prefix="files"
                )
                if resolved is not None and sha_valid:
                    actual_sha = _sha256_file(resolved)
                    if actual_sha != sha:
                        errors.append(
                            f"{ctx}: sha256 mismatch for {filename!r}: "
                            f"manifest={sha}, actual={actual_sha}"
                        )

        readback = effective.get("readback")
        if readback is not None and readback != "":
            _resolve_relative_path(
                dataset_dir, readback, f"{ctx} (readback)", errors, required_prefix="readbacks"
            )

        spec_path = effective.get("spec_path")
        if spec_path is not None and spec_path != "":
            if not isinstance(spec_path, str):
                errors.append(f"{ctx} (spec_path): must be a string")
            else:
                path_only = spec_path.split("#", 1)[0]
                _resolve_relative_path(
                    dataset_dir, path_only, f"{ctx} (spec_path)", errors, required_prefix="specs"
                )

        expected_topo = effective.get("expected_topology")
        if expected_topo is not None:
            if not isinstance(expected_topo, dict):
                errors.append(f"{ctx}: expected_topology must be a table")
            else:
                for topo_key, topo_val in expected_topo.items():
                    if topo_key not in ("bodies", "faces", "edges", "vertices"):
                        errors.append(f"{ctx}: unexpected expected_topology key {topo_key!r}")
                    elif not isinstance(topo_val, int) or isinstance(topo_val, bool) or topo_val < 0:
                        errors.append(
                            f"{ctx}: expected_topology.{topo_key} must be a non-negative integer"
                        )

    orphans = sorted(files_on_disk - listed_files)
    for orphan in orphans:
        errors.append(f"{label}/{orphan}: file under files/ is not listed in manifest.toml")

    return len(entries), errors


def validate_repo(
    repo_root: Path,
    max_file_bytes: int = DEFAULT_MAX_FILE_BYTES,
    max_dir_entries: int = DEFAULT_MAX_DIR_ENTRIES,
) -> tuple[int, int, list[str]]:
    datasets_root = repo_root / "datasets"
    if not datasets_root.exists():
        return 0, 0, []

    errors: list[str] = []
    if datasets_root.is_symlink():
        return 0, 0, ["datasets: symlink is not allowed"]

    dataset_count = 0
    file_count = 0

    for fmt_entry in sorted(datasets_root.iterdir()):
        if fmt_entry.name.startswith("."):
            continue
        if fmt_entry.is_symlink():
            errors.append(f"datasets/{fmt_entry.name}: symlink is not allowed")
            continue
        if not fmt_entry.is_dir():
            errors.append(f"datasets/{fmt_entry.name}: expected a format directory under datasets/")
            continue

        for ds_entry in sorted(fmt_entry.iterdir()):
            if ds_entry.name.startswith("."):
                continue
            if ds_entry.is_symlink():
                errors.append(f"datasets/{fmt_entry.name}/{ds_entry.name}: symlink is not allowed")
                continue
            if not ds_entry.is_dir():
                errors.append(
                    f"datasets/{fmt_entry.name}/{ds_entry.name}: "
                    "expected a dataset directory under datasets/<format>/"
                )
                continue

            dataset_count += 1
            count, ds_errors = validate_dataset(
                ds_entry,
                fmt_entry.name,
                ds_entry.name,
                max_file_bytes=max_file_bytes,
                max_dir_entries=max_dir_entries,
            )
            file_count += count
            errors.extend(ds_errors)

    return dataset_count, file_count, errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate cadmpeg/corpus datasets.")
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="Repository root directory (defaults to parent of scripts/).",
    )
    args = parser.parse_args(argv)

    dataset_count, file_count, errors = validate_repo(args.root)
    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        print(
            f"Validation failed with {len(errors)} error(s) across "
            f"{dataset_count} dataset(s) and {file_count} file(s).",
            file=sys.stderr,
        )
        return 1

    print(f"OK: validated {dataset_count} dataset(s) and {file_count} file(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
