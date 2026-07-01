"""Tests for the Pandera-validated DuckDB metadata layer."""

from __future__ import annotations

from pathlib import Path

import pytest

from mri_etl.config import get_settings
from mri_etl.pipeline import run_pipeline

duckdb = pytest.importorskip("duckdb")
pandera = pytest.importorskip("pandera")


def _run(raw: Path, tmp_path: Path):
    settings = get_settings(
        raw_dir=raw,
        out_dir=tmp_path / "cleaned",
        manifest_csv=tmp_path / "manifest.csv",
        duckdb_path=tmp_path / "etl.duckdb",
        log_file=tmp_path / "pipeline.log",
    )
    return settings, run_pipeline(settings)


def test_validate_and_load(raw_tree: Path, tmp_path: Path) -> None:
    from mri_etl import db

    settings, result = _run(raw_tree, tmp_path)
    frame = db.rows_to_frame(result.rows)
    validated = db.validate_manifest(frame)  # should not raise
    assert len(validated) == 3

    path = db.load_duckdb(result.rows, result.crosswalk, settings.duckdb_path)
    assert path.exists()
    counts = db.query(settings.duckdb_path, "SELECT COUNT(*) AS n FROM manifest")
    assert int(counts["n"].iloc[0]) == 3


def test_corrupt_row_fails_validation(raw_tree: Path, tmp_path: Path) -> None:
    from mri_etl import db

    _, result = _run(raw_tree, tmp_path)
    frame = db.rows_to_frame(result.rows)
    frame.loc[0, "qc_frac_nonzero"] = 5.0  # out of the [0, 1] range
    with pytest.raises(pandera.errors.SchemaError):
        db.validate_manifest(frame)


def test_example_queries_run(raw_tree: Path, tmp_path: Path) -> None:
    from mri_etl import db

    settings, result = _run(raw_tree, tmp_path)
    db.load_duckdb(result.rows, result.crosswalk, settings.duckdb_path)
    for sql in db.EXAMPLE_QUERIES.values():
        out = db.query(settings.duckdb_path, sql)
        assert out is not None
