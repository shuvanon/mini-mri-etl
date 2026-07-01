"""Diff two DICOM datasets to verify de-identification.

Reports which tags were removed, added or changed between an original and a
cleaned file - the human-readable counterpart to :func:`mri_etl.deid.assert_deidentified`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pydicom

IGNORE_TAGS = {(0x7FE0, 0x0010)}  # PixelData - too large / not informative to diff


@dataclass
class DicomDiff:
    """Structured difference between two datasets (tags as ``(group, element)``)."""

    removed: dict[tuple[int, int], str] = field(default_factory=dict)
    added: dict[tuple[int, int], str] = field(default_factory=dict)
    changed: dict[tuple[int, int], tuple[str, str]] = field(default_factory=dict)


def _tag_map(ds: pydicom.Dataset, max_len: int = 100) -> dict[tuple[int, int], str]:
    """Map ``(group, element)`` -> truncated string value for every element."""
    mapping: dict[tuple[int, int], str] = {}
    for elem in ds.iterall():
        key = (elem.tag.group, elem.tag.element)
        if key in IGNORE_TAGS:
            continue
        value = str(elem.value)
        if len(value) > max_len:
            value = value[: max_len - 3] + "..."
        mapping[key] = value
    return mapping


def diff_datasets(original: pydicom.Dataset, cleaned: pydicom.Dataset) -> DicomDiff:
    """Compute the tag-level difference between two datasets."""
    before, after = _tag_map(original), _tag_map(cleaned)
    diff = DicomDiff()
    diff.removed = {t: before[t] for t in before if t not in after}
    diff.added = {t: after[t] for t in after if t not in before}
    diff.changed = {t: (before[t], after[t]) for t in before if t in after and before[t] != after[t]}
    return diff


def format_diff(original: pydicom.Dataset, cleaned: pydicom.Dataset) -> str:
    """Render a human-readable de-identification report."""
    diff = diff_datasets(original, cleaned)

    def fmt(t: tuple[int, int]) -> str:
        return f"({t[0]:04X},{t[1]:04X})"

    lines: list[str] = ["=== Removed Tags ==="]
    lines += [f" - {fmt(t)} : {v}" for t, v in diff.removed.items()] or [" (none)"]
    lines += ["", "=== Added Tags ==="]
    lines += [f" + {fmt(t)} : {v}" for t, v in diff.added.items()] or [" (none)"]
    lines += ["", "=== Changed Tags ==="]
    for t, (before, after) in diff.changed.items():
        lines += [f" * {fmt(t)}", f"    before: {before}", f"    after : {after}"]
    if not diff.changed:
        lines += [" (none)"]
    lines += [
        "",
        "=== De-ID Flags ===",
        f" PatientIdentityRemoved : {getattr(cleaned, 'PatientIdentityRemoved', '(missing)')}",
        f" DeidentificationMethod : {getattr(cleaned, 'DeidentificationMethod', '(missing)')}",
    ]
    return "\n".join(lines)


def compare_files(original_path: Path, cleaned_path: Path) -> str:
    """Read two DICOM files and return the formatted diff report."""
    original = pydicom.dcmread(str(original_path), force=True)
    cleaned = pydicom.dcmread(str(cleaned_path), force=True)
    return format_diff(original, cleaned)
