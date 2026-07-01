"""CSV export of the manifest and crosswalk (standard-library only).

Kept dependency-free so the core pipeline can emit a portable audit trail
without pulling in pandas/duckdb. The richer queryable layer lives in
:mod:`mri_etl.db`.
"""

from __future__ import annotations

import csv
from collections.abc import Iterable
from pathlib import Path

from .pipeline import CrosswalkRow, ManifestRow
from .schemas import MANIFEST_COLUMNS


def write_manifest_csv(rows: Iterable[ManifestRow], path: Path) -> Path:
    """Write manifest ``rows`` to ``path`` as CSV; returns ``path``."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(MANIFEST_COLUMNS))
        writer.writeheader()
        for row in rows:
            writer.writerow(row.as_dict())
    return path


def write_crosswalk_csv(crosswalk: Iterable[CrosswalkRow], path: Path) -> Path:
    """Write the UID crosswalk to ``path`` as CSV; returns ``path``."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = ["source_file", "patient_pseudonym", "original_uid", "new_uid"]
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for cw in crosswalk:
            writer.writerow(
                {
                    "source_file": cw.source_file,
                    "patient_pseudonym": cw.patient_pseudonym,
                    "original_uid": cw.original_uid,
                    "new_uid": cw.new_uid,
                }
            )
    return path
