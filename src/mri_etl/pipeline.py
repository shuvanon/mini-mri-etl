"""Orchestration over a folder of DICOM files.

The pipeline is intentionally thin: it wires together the pure-ish stage
functions (:mod:`mri_etl.deid`, :mod:`mri_etl.preprocess`, :mod:`mri_etl.qc`)
and records what happened. Both the Typer CLI and the Dagster assets call
:func:`process_one` / :func:`run_pipeline`, so there is a single source of truth
for the transform logic.
"""

from __future__ import annotations

import logging
from dataclasses import asdict, dataclass, field
from pathlib import Path

from . import io
from .config import Settings
from .deid import deidentify
from .preprocess import preprocess
from .qc import basic_qc

logger = logging.getLogger("mri_etl")


@dataclass
class ManifestRow:
    """One row of the manifest: the audit record for a single input file."""

    input_path: str
    output_path: str = ""
    modality: str = "UNK"
    study_date: str = "NA"
    rows: int = 0
    cols: int = 0
    qc_ok: bool = False
    qc_issues: str = ""
    patient_pseudonym: str = ""
    date_shift_days: int = 0
    study_uid: str = ""
    series_uid: str = ""
    sop_uid: str = ""
    qc_min: float = 0.0
    qc_max: float = 0.0
    qc_mean: float = 0.0
    qc_std: float = 0.0
    qc_frac_nonzero: float = 0.0
    qc_foreground_frac: float = 0.0
    error: str = ""

    def as_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass
class CrosswalkRow:
    """Audit record mapping an original identifier to its pseudonymous form."""

    source_file: str
    patient_pseudonym: str
    original_uid: str
    new_uid: str


@dataclass
class PipelineResult:
    """Aggregate result of a pipeline run."""

    rows: list[ManifestRow] = field(default_factory=list)
    crosswalk: list[CrosswalkRow] = field(default_factory=list)

    @property
    def n_total(self) -> int:
        return len(self.rows)

    @property
    def n_failed(self) -> int:
        return sum(1 for r in self.rows if r.error or not r.qc_ok)


def process_one(
    path: Path,
    settings: Settings,
    fallback_stem: str,
) -> tuple[ManifestRow, list[CrosswalkRow]]:
    """De-identify, preprocess, QC and write a single DICOM file.

    Errors are captured into the returned :class:`ManifestRow` (``error`` set,
    ``qc_ok`` False) so one bad file never aborts the run, unless
    ``settings.fail_fast`` is set in which case the exception propagates.
    """
    row = ManifestRow(input_path=str(path))
    try:
        ds = io.read_dicom(path)

        deid = deidentify(
            ds,
            salt=settings.deid_salt,
            date_shift_max_days=settings.date_shift_max_days,
        )
        ds = deid.dataset
        ds = preprocess(ds, target=(settings.target_rows, settings.target_cols))
        qc = basic_qc(ds)

        out_path = io.cleaned_output_path(settings.out_dir, ds, fallback_stem)
        io.write_dicom(ds, out_path)

        row.output_path = str(out_path)
        row.modality = str(getattr(ds, "Modality", "UNK") or "UNK")
        row.study_date = str(getattr(ds, "StudyDate", "NA") or "NA")
        row.rows = int(getattr(ds, "Rows", 0) or 0)
        row.cols = int(getattr(ds, "Columns", 0) or 0)
        row.qc_ok = qc.ok
        row.qc_issues = "|".join(qc.issues)
        row.patient_pseudonym = deid.patient_pseudonym
        row.date_shift_days = deid.date_shift_days
        row.study_uid = str(getattr(ds, "StudyInstanceUID", "") or "")
        row.series_uid = str(getattr(ds, "SeriesInstanceUID", "") or "")
        row.sop_uid = str(getattr(ds, "SOPInstanceUID", "") or "")
        for key in ("min", "max", "mean", "std", "frac_nonzero", "foreground_frac"):
            setattr(row, f"qc_{key}", float(qc.metrics.get(key, 0.0)))

        crosswalk = [
            CrosswalkRow(str(path), deid.patient_pseudonym, original, new)
            for original, new in deid.uid_map.items()
        ]
        return row, crosswalk

    except Exception as exc:  # noqa: BLE001 - recorded per-file unless fail_fast
        if settings.fail_fast:
            raise
        logger.exception("Failed on %s", path)
        row.error = f"{type(exc).__name__}: {exc}"
        row.qc_issues = "processing_error"
        return row, []


def run_pipeline(settings: Settings) -> PipelineResult:
    """Process every DICOM file under ``settings.raw_dir`` and return results."""
    files = io.find_dicom_files(settings.raw_dir)
    logger.info("Found %d DICOM files under %s", len(files), settings.raw_dir)

    result = PipelineResult()
    for i, path in enumerate(files, 1):
        row, crosswalk = process_one(path, settings, fallback_stem=f"{i:06d}")
        result.rows.append(row)
        result.crosswalk.extend(crosswalk)
        if i % 25 == 0:
            logger.info("Processed %d/%d files", i, len(files))

    logger.info("Done: %d processed, %d with issues", result.n_total, result.n_failed)
    return result
