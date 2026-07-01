"""Filesystem helpers for discovering, reading and writing DICOM files."""

from __future__ import annotations

from pathlib import Path

import pydicom


def find_dicom_files(raw_dir: Path) -> list[Path]:
    """Return a sorted list of ``*.dcm`` files under ``raw_dir`` (recursive).

    Sorting makes runs deterministic, which keeps the manifest stable across
    machines and matters for the index-based SOP UID fallback.
    """
    return sorted(raw_dir.rglob("*.dcm"))


def read_dicom(path: Path) -> pydicom.Dataset:
    """Read a DICOM file, tolerating missing preamble/header (``force=True``)."""
    return pydicom.dcmread(str(path), force=True)


def cleaned_output_path(out_dir: Path, ds: pydicom.Dataset, fallback_stem: str) -> Path:
    """Build the ``out_dir/<StudyUID>/<SeriesUID>/<SOPUID>.dcm`` destination.

    Falls back to ``fallback_stem`` for the SOP component when the dataset lacks
    a SOP Instance UID, keeping output deterministic for a given input ordering.
    """
    study = str(getattr(ds, "StudyInstanceUID", "UNKNOWN_STUDY") or "UNKNOWN_STUDY")
    series = str(getattr(ds, "SeriesInstanceUID", "UNKNOWN_SERIES") or "UNKNOWN_SERIES")
    sop = str(getattr(ds, "SOPInstanceUID", "") or fallback_stem)
    return out_dir / study / series / f"{sop}.dcm"


def write_dicom(ds: pydicom.Dataset, path: Path) -> None:
    """Write ``ds`` to ``path``, creating parent directories as needed."""
    path.parent.mkdir(parents=True, exist_ok=True)
    ds.save_as(str(path))
