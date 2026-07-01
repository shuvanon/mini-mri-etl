"""Typed, environment-overridable configuration for the pipeline.

Settings can be provided (in order of precedence) by explicit keyword arguments,
environment variables prefixed with ``MRI_ETL_``, a local ``.env`` file, or the
defaults below. Centralising configuration keeps the core stages free of magic
constants and makes runs reproducible.
"""

from __future__ import annotations

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration for an ETL run."""

    model_config = SettingsConfigDict(
        env_prefix="MRI_ETL_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Filesystem locations -------------------------------------------------
    raw_dir: Path = Field(default=Path("data_raw"), description="Input folder of .dcm files.")
    out_dir: Path = Field(default=Path("data_cleaned"), description="Output folder for cleaned DICOM.")
    manifest_csv: Path = Field(default=Path("metadata/manifest.csv"), description="CSV manifest export.")
    crosswalk_csv: Path = Field(
        default=Path("metadata/crosswalk.csv"),
        description="Original->pseudonymous UID/patient crosswalk export.",
    )
    duckdb_path: Path = Field(default=Path("metadata/etl.duckdb"), description="DuckDB analytics database.")
    log_file: Path = Field(default=Path("logs/pipeline.log"), description="Pipeline log file.")

    # Preprocessing --------------------------------------------------------
    target_rows: int = Field(default=256, ge=1, description="Output image height in pixels.")
    target_cols: int = Field(default=256, ge=1, description="Output image width in pixels.")

    # De-identification ----------------------------------------------------
    deid_salt: str = Field(
        default="mini-mri-etl",
        description="Secret salt for deterministic UID/date pseudonymisation. Override in production.",
    )
    date_shift_max_days: int = Field(
        default=365,
        ge=0,
        description="Maximum +/- per-patient date shift (days). 0 disables date shifting.",
    )

    # Misc -----------------------------------------------------------------
    log_level: str = Field(default="INFO", description="Logging level name.")
    fail_fast: bool = Field(
        default=False, description="Raise on the first file error instead of logging and continuing."
    )


def get_settings(**overrides: object) -> Settings:
    """Build a :class:`Settings` instance, applying explicit overrides last."""
    return Settings(**overrides)  # type: ignore[arg-type]
