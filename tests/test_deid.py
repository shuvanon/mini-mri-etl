"""Tests for de-identification: PHI removal, pseudonymisation, UID remap, dates."""

from __future__ import annotations

import pydicom

from mri_etl.deid import REMOVE_TAGS, assert_deidentified, deidentify


def test_removes_phi_tags(sample_dataset: pydicom.Dataset) -> None:
    result = deidentify(sample_dataset, salt="s")
    for group, element in REMOVE_TAGS:
        assert (group, element) not in result.dataset
    assert_deidentified(result.dataset)  # should not raise


def test_sets_deid_flags(sample_dataset: pydicom.Dataset) -> None:
    result = deidentify(sample_dataset, salt="s")
    assert result.dataset.PatientIdentityRemoved == "YES"
    assert result.dataset.DeidentificationMethod


def test_pseudonymises_patient_identity(sample_dataset: pydicom.Dataset) -> None:
    original_id = str(sample_dataset.PatientID)
    result = deidentify(sample_dataset, salt="s")
    assert result.dataset.PatientID != original_id
    assert str(result.dataset.PatientID) == result.patient_pseudonym
    assert str(result.dataset.PatientName) == result.patient_pseudonym


def test_uid_remap_is_deterministic(dicom_factory) -> None:
    # Two reads of the same file with the same salt must yield identical new UIDs.
    path = dicom_factory()
    ds1 = pydicom.dcmread(str(path), force=True)
    ds2 = pydicom.dcmread(str(path), force=True)
    r1 = deidentify(ds1, salt="s")
    r2 = deidentify(ds2, salt="s")
    assert r1.dataset.StudyInstanceUID == r2.dataset.StudyInstanceUID
    assert r1.dataset.SOPInstanceUID == r2.dataset.SOPInstanceUID
    assert r1.uid_map  # non-empty crosswalk


def test_uid_changes_from_original(sample_dataset: pydicom.Dataset) -> None:
    original_study = str(sample_dataset.StudyInstanceUID)
    result = deidentify(sample_dataset, salt="s")
    assert str(result.dataset.StudyInstanceUID) != original_study
    assert original_study in result.uid_map


def test_salt_changes_pseudonym(dicom_factory) -> None:
    p = dicom_factory()
    r_a = deidentify(pydicom.dcmread(str(p), force=True), salt="a")
    r_b = deidentify(pydicom.dcmread(str(p), force=True), salt="b")
    assert r_a.patient_pseudonym != r_b.patient_pseudonym


def test_date_shift_within_range(sample_dataset: pydicom.Dataset) -> None:
    result = deidentify(sample_dataset, salt="s", date_shift_max_days=30)
    assert -30 <= result.date_shift_days <= 30
    assert str(result.dataset.StudyDate).isdigit()


def test_date_shift_disabled(sample_dataset: pydicom.Dataset) -> None:
    original = str(sample_dataset.StudyDate)
    result = deidentify(sample_dataset, salt="s", date_shift_max_days=0)
    assert result.date_shift_days == 0
    assert str(result.dataset.StudyDate) == original
