#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Unit tests for scripts/validate_corpus.py."""

from __future__ import annotations

import hashlib
import tempfile
import unittest
from pathlib import Path

import validate_corpus


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class ValidateCorpusTests(unittest.TestCase):
    def _make_valid_dataset(self, root: Path) -> Path:
        ds = root / "datasets" / "f3d" / "fusion-controls"
        (ds / "files" / "coil").mkdir(parents=True)
        (ds / "readbacks" / "coil").mkdir(parents=True)
        (ds / "specs").mkdir(parents=True)

        payload_a = b"fake-f3d-bytes-a"
        payload_b = b"fake-f3d-bytes-b"
        (ds / "files" / "coil" / "cut.f3d").write_bytes(payload_a)
        (ds / "files" / "coil" / "ui_only.f3d").write_bytes(payload_b)
        (ds / "readbacks" / "coil" / "cut.json").write_text('{"bodies": 1}\n', encoding="utf-8")
        (ds / "specs" / "coil.md").write_text("# Coil\n", encoding="utf-8")
        (ds / "README.md").write_text("# Fusion controls\n", encoding="utf-8")

        manifest = f"""
[dataset]
name = "fusion-controls"
format = "f3d"
description = "Test Fusion control set."
author = "Test Author"
authoring_app = "Autodesk Fusion"
authoring_app_version = "2706.1.17"
license = "CC0-1.0"
acquisition_date = "2026-12-22"
generator = "specs/generate.py"

[[file]]
filename = "files/coil/cut.f3d"
sha256 = "{_sha256(payload_a)}"
notes = "Cut coil control."
readback = "readbacks/coil/cut.json"
spec_path = "specs/coil.md#cut"
spec_id = "coil.cut"

[file.expected_topology]
bodies = 1
faces = 6

[[file]]
filename = "files/coil/ui_only.f3d"
generator = ""
sha256 = "{_sha256(payload_b)}"
notes = "UI-only coil control."
"""
        (ds / "manifest.toml").write_text(manifest.strip() + "\n", encoding="utf-8")
        return ds

    def test_empty_datasets_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "datasets").mkdir()
            (root / "datasets" / ".gitkeep").write_text("", encoding="utf-8")
            datasets, files, errors = validate_corpus.validate_repo(root)
            self.assertEqual((datasets, files, errors), (0, 0, []))

    def test_valid_dataset_with_defaults_and_overrides(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._make_valid_dataset(root)
            datasets, files, errors = validate_corpus.validate_repo(root)
            self.assertEqual(errors, [])
            self.assertEqual(datasets, 1)
            self.assertEqual(files, 2)

    def test_sha256_mismatch_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ds = self._make_valid_dataset(root)
            (ds / "files" / "coil" / "cut.f3d").write_bytes(b"tampered")
            _, _, errors = validate_corpus.validate_repo(root)
            self.assertTrue(any("sha256 mismatch" in e for e in errors), errors)

    def test_orphan_file_in_files_dir_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ds = self._make_valid_dataset(root)
            (ds / "files" / "coil" / "unlisted.f3d").write_bytes(b"orphan")
            _, _, errors = validate_corpus.validate_repo(root)
            self.assertTrue(any("not listed in manifest.toml" in e for e in errors), errors)

    def test_invalid_date_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ds = self._make_valid_dataset(root)
            mpath = ds / "manifest.toml"
            mpath.write_text(
                mpath.read_text(encoding="utf-8").replace("2026-12-22", "2026-99-99"),
                encoding="utf-8",
            )
            _, _, errors = validate_corpus.validate_repo(root)
            self.assertTrue(any("valid YYYY-MM-DD" in e for e in errors), errors)

    def test_nist_license_requires_source_url(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ds = self._make_valid_dataset(root)
            mpath = ds / "manifest.toml"
            mpath.write_text(
                mpath.read_text(encoding="utf-8").replace("CC0-1.0", "LicenseRef-NIST-PD"),
                encoding="utf-8",
            )
            _, _, errors = validate_corpus.validate_repo(root)
            self.assertTrue(any("source_url is required" in e for e in errors), errors)

    def test_missing_readback_and_spec_path_fail(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ds = self._make_valid_dataset(root)
            (ds / "readbacks" / "coil" / "cut.json").unlink()
            (ds / "specs" / "coil.md").unlink()
            _, _, errors = validate_corpus.validate_repo(root)
            self.assertTrue(any("(readback)" in e for e in errors), errors)
            self.assertTrue(any("(spec_path)" in e for e in errors), errors)

    def test_symlink_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ds = self._make_valid_dataset(root)
            (ds / "specs" / "link.md").symlink_to(ds / "specs" / "coil.md")
            _, _, errors = validate_corpus.validate_repo(root)
            self.assertTrue(any("symlinks are not allowed" in e for e in errors), errors)

    def test_path_traversal_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ds = self._make_valid_dataset(root)
            mpath = ds / "manifest.toml"
            mpath.write_text(
                mpath.read_text(encoding="utf-8").replace(
                    'readback = "readbacks/coil/cut.json"',
                    'readback = "readbacks/../README.md"',
                ),
                encoding="utf-8",
            )
            _, _, errors = validate_corpus.validate_repo(root)
            self.assertTrue(any("invalid path segment" in e for e in errors), errors)

    def test_case_collision_and_windows_reserved_name_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ds = self._make_valid_dataset(root)
            (ds / "specs" / "COIL.md").write_text("collision\n", encoding="utf-8")
            (ds / "specs" / "CON.txt").write_text("reserved\n", encoding="utf-8")
            _, _, errors = validate_corpus.validate_repo(root)
            self.assertTrue(any("case-insensitive filename collision" in e for e in errors), errors)
            self.assertTrue(any("Windows reserved name" in e for e in errors), errors)

    def test_size_and_dir_entry_caps_enforced(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._make_valid_dataset(root)
            _, _, size_errors = validate_corpus.validate_repo(root, max_file_bytes=4)
            self.assertTrue(any("exceeds limit" in e for e in size_errors), size_errors)
            _, _, dir_errors = validate_corpus.validate_repo(root, max_dir_entries=1)
            self.assertTrue(any("direct entries" in e for e in dir_errors), dir_errors)


if __name__ == "__main__":
    unittest.main()
