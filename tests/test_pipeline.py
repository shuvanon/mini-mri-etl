"""End-to-end integration tests for the pipeline orchestration."""

from __future__ import annotations

from pathlib import Path

import pydicom

from mri_etl.config import get_settings
from mri_etl.deid import assert_deidentified
from mri_etl.manifest import write_manifest_csv
from mri_etl.pipeline import run_pipeline


def _settings(raw: Path, tmp_path: Path):
    return get_settings(
        raw_dir=raw,
        out_dir=tmp_path / "cleaned",
        manifest_csv=tmp_path / "manifest.csv",
        crosswalk_csv=tmp_path / "crosswalk.csv",
        duckdb_path=tmp_path / "etl.duckdb",
        log_file=tmp_path / "pipeline.log",
    )


def test_run_pipeline_processes_all_files(raw_tree: Path, tmp_path: Path) -> None:
    settings = _settings(raw_tree, tmp_path)
    result = run_pipeline(settings)

    assert result.n_total == 3
    assert result.n_failed == 0
    # Every output file exists and is 256x256.
    for row in result.rows:
        out = Path(row.output_path)
        assert out.exists()
        assert row.rows == 256 and row.cols == 256
    assert result.crosswalk  # UID crosswalk recorded


def test_outputs_are_deidentified(raw_tree: Path, tmp_path: Path) -> None:
    settings = _settings(raw_tree, tmp_path)
    result = run_pipeline(settings)
    for row in result.rows:
        ds = pydicom.dcmread(row.output_path, force=True)
        assert_deidentified(ds)


def test_manifest_csv_written(raw_tree: Path, tmp_path: Path) -> None:
    settings = _settings(raw_tree, tmp_path)
    result = run_pipeline(settings)
    path = write_manifest_csv(result.rows, settings.manifest_csv)
    assert path.exists()
    text = path.read_text(encoding="utf-8")
    assert "input_path" in text  # header
    assert text.count("\n") >= 4  # header + 3 rows
