"""mini-mri-etl: a small, orchestrated DICOM de-identification & preprocessing pipeline.

The package turns raw MRI DICOM studies into de-identified, preprocessed, quality-
controlled imaging data plus queryable metadata. Core stages live in dedicated
modules so they can be reused from the CLI (:mod:`mri_etl.cli`) and from the
Dagster asset graph (:mod:`mri_etl.dagster_defs`):

* :mod:`mri_etl.deid` - PHI removal, UID remapping, date shifting
* :mod:`mri_etl.preprocess` - intensity rescaling and resizing
* :mod:`mri_etl.qc` - quality-control checks and per-image metrics
* :mod:`mri_etl.pipeline` - orchestration over a folder of DICOM files
"""

from __future__ import annotations

__version__ = "0.2.0"

__all__ = ["__version__"]
