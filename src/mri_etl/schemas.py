"""Pandera schema for the manifest table.

Validating the manifest turns "a CSV we hope is well-formed" into an enforced
data contract: the pipeline fails loudly if a row is missing required fields or
has out-of-range values, and the same schema gates loads into DuckDB.
"""

from __future__ import annotations

import pandera.pandas as pa
from pandera.pandas import Column, DataFrameSchema

# Column order used for the manifest CSV / DataFrame / DuckDB table.
MANIFEST_COLUMNS: tuple[str, ...] = (
    "input_path",
    "output_path",
    "modality",
    "study_date",
    "rows",
    "cols",
    "qc_ok",
    "qc_issues",
    "patient_pseudonym",
    "date_shift_days",
    "study_uid",
    "series_uid",
    "sop_uid",
    "qc_min",
    "qc_max",
    "qc_mean",
    "qc_std",
    "qc_frac_nonzero",
    "qc_foreground_frac",
    "error",
)

manifest_schema = DataFrameSchema(
    {
        "input_path": Column(str, nullable=False),
        "output_path": Column(str, nullable=True),
        "modality": Column(str, nullable=True),
        "study_date": Column(str, nullable=True),
        "rows": Column(pa.Int, nullable=True, checks=pa.Check.ge(0)),
        "cols": Column(pa.Int, nullable=True, checks=pa.Check.ge(0)),
        "qc_ok": Column(bool, nullable=False),
        "qc_issues": Column(str, nullable=True),
        "patient_pseudonym": Column(str, nullable=True),
        "date_shift_days": Column(pa.Int, nullable=True),
        "study_uid": Column(str, nullable=True),
        "series_uid": Column(str, nullable=True),
        "sop_uid": Column(str, nullable=True),
        "qc_min": Column(float, nullable=True),
        "qc_max": Column(float, nullable=True),
        "qc_mean": Column(float, nullable=True),
        "qc_std": Column(float, nullable=True),
        "qc_frac_nonzero": Column(float, nullable=True, checks=pa.Check.in_range(0.0, 1.0)),
        "qc_foreground_frac": Column(float, nullable=True, checks=pa.Check.in_range(0.0, 1.0)),
        "error": Column(str, nullable=True),
    },
    strict=False,
    coerce=True,
)
