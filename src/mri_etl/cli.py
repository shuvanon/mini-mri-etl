"""Command-line interface (``mri-etl``).

Thin wrapper over :mod:`mri_etl.pipeline` so the same core logic backs the CLI,
the Dagster assets and the tests.
"""

from __future__ import annotations

from pathlib import Path

import typer

from . import compare as compare_mod
from . import db as db_mod
from . import manifest as manifest_mod
from .config import get_settings
from .logging_utils import configure_logging
from .pipeline import run_pipeline

app = typer.Typer(
    add_completion=False,
    help="Mini MRI ETL: extract -> de-identify -> preprocess -> QC -> load.",
)


@app.command()
def run(
    raw: Path = typer.Option(Path("data_raw"), "--raw", help="Input folder of .dcm files."),
    out: Path = typer.Option(Path("data_cleaned"), "--out", help="Output folder for cleaned DICOM."),
    manifest: Path = typer.Option(Path("metadata/manifest.csv"), help="Manifest CSV path."),
    duckdb_path: Path = typer.Option(Path("metadata/etl.duckdb"), "--duckdb", help="DuckDB path."),
    load_db: bool = typer.Option(True, "--load-db/--no-load-db", help="Load results into DuckDB."),
    fail_fast: bool = typer.Option(False, "--fail-fast", help="Abort on the first file error."),
) -> None:
    """Run the full pipeline over a folder of DICOM studies."""
    settings = get_settings(
        raw_dir=raw,
        out_dir=out,
        manifest_csv=manifest,
        duckdb_path=duckdb_path,
        fail_fast=fail_fast,
    )
    configure_logging(settings.log_file, settings.log_level)

    result = run_pipeline(settings)
    manifest_mod.write_manifest_csv(result.rows, settings.manifest_csv)
    manifest_mod.write_crosswalk_csv(result.crosswalk, settings.crosswalk_csv)

    if load_db:
        try:
            db_mod.load_duckdb(result.rows, result.crosswalk, settings.duckdb_path)
        except ImportError:
            typer.echo("duckdb/pandera not installed; skipping DB load (pip install '.[data]').")

    typer.echo(
        f"Processed {result.n_total} files "
        f"({result.n_total - result.n_failed} clean, {result.n_failed} with issues)."
    )
    typer.echo(f"Manifest: {settings.manifest_csv}")


@app.command()
def compare(
    original: Path = typer.Argument(..., help="Original DICOM file."),
    cleaned: Path = typer.Argument(..., help="Cleaned DICOM file."),
) -> None:
    """Show which tags changed between an original and a cleaned DICOM file."""
    typer.echo(compare_mod.compare_files(original, cleaned))


@app.command()
def query(
    name: str | None = typer.Argument(None, help="Named example query to run."),
    duckdb_path: Path = typer.Option(Path("metadata/etl.duckdb"), "--duckdb", help="DuckDB path."),
    sql: str | None = typer.Option(None, "--sql", help="Raw SQL to run instead of a named query."),
) -> None:
    """Run a named example query (or raw --sql) against the DuckDB metadata."""
    if sql is None:
        if name is None:
            typer.echo("Available queries: " + ", ".join(db_mod.EXAMPLE_QUERIES))
            raise typer.Exit()
        if name not in db_mod.EXAMPLE_QUERIES:
            typer.echo(f"Unknown query {name!r}. Available: {', '.join(db_mod.EXAMPLE_QUERIES)}")
            raise typer.Exit(code=1)
        sql = db_mod.EXAMPLE_QUERIES[name]
    typer.echo(db_mod.query(duckdb_path, sql).to_string(index=False))


def main() -> None:
    """Console-script entry point."""
    app()


if __name__ == "__main__":
    main()
