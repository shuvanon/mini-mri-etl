"""Tests for quality control checks and per-image metrics."""

from __future__ import annotations

import pydicom

from mri_etl.qc import basic_qc


def test_qc_passes_for_good_image(sample_dataset) -> None:
    result = basic_qc(sample_dataset)
    assert result.ok
    assert result.issues == []
    assert 0.0 <= result.metrics["frac_nonzero"] <= 1.0
    assert 0.0 <= result.metrics["foreground_frac"] <= 1.0
    assert "mean" in result.metrics


def test_qc_flags_all_zero(dicom_factory) -> None:
    path = dicom_factory(all_zero=True)
    ds = pydicom.dcmread(str(path), force=True)
    result = basic_qc(ds)
    assert not result.ok
    assert "all_zero_pixels" in result.issues
