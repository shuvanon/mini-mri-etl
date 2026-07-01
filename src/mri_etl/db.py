"""Validated, queryable metadata layer backed by DuckDB.

The manifest produced by the pipeline is validated against
:data:`mri_etl.schemas.manifest_schema` (Pandera) and loaded into an embedded
DuckDB database, turning the audit trail into something you can run SQL and
build a dashboard on. Heavy optional dependencies (pandas, pandera, duckdb) are
imported lazily so the core pipeline stays light.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import TYPE_CHECKING

from .pipeline import CrosswalkRow, ManifestRow
from .schemas import MANIFEST_COLUMNS, manifest_schema

if TYPE_CHECKING:  # pragma: no cover - typing only
    import pandas as pd


def rows_to_frame(rows: Iterable[ManifestRow]) -> pd.DataFrame:
    """Build a DataFrame from manifest rows with the canonical column order."""
    import pandas as pd

    df = pd.DataFrame([r.as_dict() for r in rows])
    if df.empty:
        df = pd.DataFrame(columns=list(MANIFEST_COLUMNS))
    return df[list(MANIFEST_COLUMNS)]


def validate_manifest(frame: pd.DataFrame) -> pd.DataFrame:
    """Validate a manifest DataFrame against the Pandera schema."""
    return manifest_schema.validate(frame)


def load_duckdb(
    rows: Sequence[ManifestRow],
    crosswalk: Sequence[CrosswalkRow],
    duckdb_path: Path,
    *,
    validate: bool = True,
) -> Path:
    """Validate the manifest and (re)create the DuckDB tables; returns the path.

    Creates two tables: ``manifest`` (one row per processed file) and
    ``crosswalk`` (original -> pseudonymous UID mapping).
    """
    import duckdb
    import pandas as pd

    manifest_df = rows_to_frame(rows)
    if validate:
        manifest_df = validate_manifest(manifest_df)

    crosswalk_df = pd.DataFrame(
        [
            {
                "source_file": cw.source_file,
                "patient_pseudonym": cw.patient_pseudonym,
                "original_uid": cw.original_uid,
                "new_uid": cw.new_uid,
            }
            for cw in crosswalk
        ],
        columns=["source_file", "patient_pseudonym", "original_uid", "new_uid"],
    )

    duckdb_path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(duckdb_path))
    try:
        con.register("manifest_df", manifest_df)
        con.register("crosswalk_df", crosswalk_df)
        con.execute("CREATE OR REPLACE TABLE manifest AS SELECT * FROM manifest_df")
        con.execute("CREATE OR REPLACE TABLE crosswalk AS SELECT * FROM crosswalk_df")
    finally:
        con.close()
    return duckdb_path


def query(duckdb_path: Path, sql: str) -> pd.DataFrame:
    """Run ``sql`` against the DuckDB database and return a DataFrame."""
    import duckdb

    con = duckdb.connect(str(duckdb_path), read_only=True)
    try:
        return con.execute(sql).df()
    finally:
        con.close()


# A few illustrative analytical queries surfaced in the dashboard / docs.
EXAMPLE_QUERIES: dict[str, str] = {
    "counts_by_modality": "SELECT modality, COUNT(*) AS n FROM manifest GROUP BY modality ORDER BY n DESC",
    "qc_failure_rate": (
        "SELECT 100.0 * SUM(CASE WHEN NOT qc_ok THEN 1 ELSE 0 END) / COUNT(*) AS qc_fail_pct FROM manifest"
    ),
    "intensity_distribution": (
        "SELECT round(qc_mean, 1) AS mean_intensity, COUNT(*) AS n "
        "FROM manifest WHERE qc_ok GROUP BY 1 ORDER BY 1"
    ),
    "files_per_series": (
        "SELECT series_uid, COUNT(*) AS n_slices FROM manifest "
        "WHERE qc_ok GROUP BY series_uid ORDER BY n_slices DESC LIMIT 20"
    ),
}
