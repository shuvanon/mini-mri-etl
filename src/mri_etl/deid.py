"""De-identification of DICOM datasets.

This goes beyond a plain header wipe so the result is defensible as real
de-identification work:

* A broadened set of direct-identifier elements (aligned toward the DICOM
  PS3.15 Basic Confidentiality Profile) is removed.
* All private tags are dropped.
* ``PatientID`` / ``PatientName`` are *pseudonymised* (replaced with a salted
  hash) rather than blanked, so images can still be grouped per patient for
  downstream ML without exposing identity.
* Study / Series / SOP / Frame-of-Reference UIDs are replaced with
  **deterministic** pseudonymous UIDs derived from a salted hash, breaking
  linkage to the source while remaining idempotent (same input -> same output).
* Dates are shifted by a deterministic per-patient offset so temporal structure
  is preserved but absolute dates are obscured.

:func:`deidentify` returns a :class:`DeidResult` carrying the cleaned dataset
plus a crosswalk of what changed, which the pipeline records for auditability.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import date, timedelta

import pydicom
from pydicom.uid import generate_uid

# Direct identifiers removed outright (group, element).
# PatientID / PatientName are handled separately (pseudonymised, not removed).
REMOVE_TAGS: tuple[tuple[int, int], ...] = (
    (0x0010, 0x0030),  # PatientBirthDate
    (0x0010, 0x0032),  # PatientBirthTime
    (0x0010, 0x1000),  # OtherPatientIDs
    (0x0010, 0x1001),  # OtherPatientNames
    (0x0010, 0x1040),  # PatientAddress
    (0x0010, 0x1060),  # PatientMotherBirthName
    (0x0010, 0x2154),  # PatientTelephoneNumbers
    (0x0008, 0x0050),  # AccessionNumber
    (0x0008, 0x0080),  # InstitutionName
    (0x0008, 0x0081),  # InstitutionAddress
    (0x0008, 0x0090),  # ReferringPhysicianName
    (0x0008, 0x0092),  # ReferringPhysicianAddress
    (0x0008, 0x0094),  # ReferringPhysicianTelephoneNumbers
    (0x0008, 0x1010),  # StationName
    (0x0008, 0x1040),  # InstitutionalDepartmentName
    (0x0008, 0x1048),  # PhysiciansOfRecord
    (0x0008, 0x1050),  # PerformingPhysicianName
    (0x0008, 0x1060),  # NameOfPhysiciansReadingStudy
    (0x0008, 0x1070),  # OperatorsName
    (0x0018, 0x1000),  # DeviceSerialNumber
    (0x0020, 0x0010),  # StudyID
)

# UID elements remapped deterministically (keyword used for attribute access).
UID_KEYWORDS: tuple[str, ...] = (
    "StudyInstanceUID",
    "SeriesInstanceUID",
    "SOPInstanceUID",
    "FrameOfReferenceUID",
)

# Date elements shifted by the per-patient offset.
DATE_KEYWORDS: tuple[str, ...] = (
    "StudyDate",
    "SeriesDate",
    "AcquisitionDate",
    "ContentDate",
)

# DeidentificationMethod (0012,0063) has VR LO (max 64 chars).
DEID_METHOD = "mini-mri-etl: PHI removal, UID remap, date shift"


@dataclass
class DeidResult:
    """Outcome of de-identifying one dataset."""

    dataset: pydicom.Dataset
    patient_pseudonym: str
    date_shift_days: int
    uid_map: dict[str, str] = field(default_factory=dict)


def _pseudonym(value: str, salt: str, length: int = 16) -> str:
    """Return a stable, non-reversible token for ``value``."""
    digest = hashlib.sha256(f"{salt}|{value}".encode()).hexdigest()
    return digest[:length]


def _deterministic_uid(original: str, salt: str) -> str:
    """Return a valid DICOM UID derived deterministically from ``original``."""
    # pydicom hashes the entropy sources, so the same inputs always yield the
    # same UID while remaining unlinkable to the original value.
    return generate_uid(entropy_srcs=[salt, "uid", original])


def _date_shift_days(seed: str, salt: str, max_days: int) -> int:
    """Deterministic shift in the inclusive range [-max_days, +max_days]."""
    if max_days <= 0:
        return 0
    digest = hashlib.sha256(f"{salt}|date|{seed}".encode()).hexdigest()
    span = 2 * max_days + 1
    return (int(digest, 16) % span) - max_days


def _shift_date(yyyymmdd: str, days: int) -> str:
    """Shift a DICOM ``YYYYMMDD`` date string by ``days``; pass through on parse failure."""
    s = (yyyymmdd or "").strip()
    if len(s) != 8 or not s.isdigit():
        return yyyymmdd
    try:
        d = date(int(s[0:4]), int(s[4:6]), int(s[6:8]))
    except ValueError:
        return yyyymmdd
    return (d + timedelta(days=days)).strftime("%Y%m%d")


def deidentify(
    ds: pydicom.Dataset,
    *,
    salt: str = "mini-mri-etl",
    date_shift_max_days: int = 365,
) -> DeidResult:
    """De-identify ``ds`` in place and return a :class:`DeidResult`.

    The dataset is mutated and also returned via the result for convenience.
    """
    original_patient_id = str(getattr(ds, "PatientID", "") or getattr(ds, "PatientName", "") or "UNKNOWN")
    pseudonym = _pseudonym(original_patient_id, salt)
    shift = _date_shift_days(original_patient_id, salt, date_shift_max_days)

    # Audit flags (DICOM standard attributes).
    ds.PatientIdentityRemoved = "YES"
    ds.DeidentificationMethod = DEID_METHOD

    # Remove direct identifiers, then drop all private tags.
    for group, element in REMOVE_TAGS:
        tag = (group, element)
        if tag in ds:
            del ds[tag]
    ds.remove_private_tags()

    # Pseudonymise patient identity (kept for per-patient grouping).
    ds.PatientID = pseudonym
    ds.PatientName = pseudonym

    # Deterministically remap UIDs and record the crosswalk.
    uid_map: dict[str, str] = {}
    for keyword in UID_KEYWORDS:
        original = getattr(ds, keyword, None)
        if not original:
            continue
        new_uid = _deterministic_uid(str(original), salt)
        uid_map[str(original)] = new_uid
        setattr(ds, keyword, new_uid)

    # Keep the file-meta SOP Instance UID consistent with the dataset.
    file_meta = getattr(ds, "file_meta", None)
    if file_meta is not None and getattr(ds, "SOPInstanceUID", None):
        file_meta.MediaStorageSOPInstanceUID = ds.SOPInstanceUID

    # Shift dates by the per-patient offset.
    for keyword in DATE_KEYWORDS:
        value = getattr(ds, keyword, None)
        if value:
            setattr(ds, keyword, _shift_date(str(value), shift))

    return DeidResult(
        dataset=ds,
        patient_pseudonym=pseudonym,
        date_shift_days=shift,
        uid_map=uid_map,
    )


def assert_deidentified(ds: pydicom.Dataset) -> None:
    """Raise ``AssertionError`` if any removed-identifier tag is still present.

    Used by tests and the Dagster asset check as a defensive guarantee.
    """
    leaked = [f"({g:04X},{e:04X})" for (g, e) in REMOVE_TAGS if (g, e) in ds]
    assert not leaked, f"PHI tags still present after de-identification: {leaked}"
    assert getattr(ds, "PatientIdentityRemoved", "") == "YES", "PatientIdentityRemoved flag not set"
