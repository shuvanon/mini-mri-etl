"""Shared test fixtures.

The real PROSTATEx data is gitignored and large, so tests synthesise tiny valid
DICOM files on the fly. This keeps the suite fast, hermetic and runnable in CI
with no data download.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pydicom
import pytest
from pydicom.dataset import FileDataset, FileMetaDataset
from pydicom.uid import ExplicitVRLittleEndian, MRImageStorage, generate_uid


def make_synthetic_dicom(
    path: Path,
    *,
    rows: int = 128,
    cols: int = 110,
    patient_id: str = "REAL-PATIENT-123",
    patient_name: str = "Doe^John",
    study_date: str = "20110707",
    all_zero: bool = False,
    seed: int = 0,
) -> Path:
    """Write a minimal but valid MR DICOM file containing PHI; return ``path``."""
    file_meta = FileMetaDataset()
    file_meta.MediaStorageSOPClassUID = MRImageStorage
    file_meta.MediaStorageSOPInstanceUID = generate_uid()
    file_meta.TransferSyntaxUID = ExplicitVRLittleEndian
    file_meta.ImplementationClassUID = generate_uid()

    path.parent.mkdir(parents=True, exist_ok=True)
    ds = FileDataset(str(path), {}, file_meta=file_meta, preamble=b"\x00" * 128)

    # PHI / identifiers that de-identification must handle.
    ds.PatientName = patient_name
    ds.PatientID = patient_id
    ds.PatientBirthDate = "19800101"
    ds.AccessionNumber = "ACC-0001"
    ds.InstitutionName = "Test Hospital"
    ds.ReferringPhysicianName = "Referrer^Dr"
    ds.StudyID = "STUDY-1"

    # Imaging metadata.
    ds.Modality = "MR"
    ds.StudyDate = study_date
    ds.SeriesDate = study_date
    ds.StudyInstanceUID = generate_uid()
    ds.SeriesInstanceUID = generate_uid()
    ds.SOPInstanceUID = file_meta.MediaStorageSOPInstanceUID
    ds.SOPClassUID = MRImageStorage
    ds.FrameOfReferenceUID = generate_uid()

    # Pixel data.
    if all_zero:
        arr = np.zeros((rows, cols), dtype=np.uint16)
    else:
        rng = np.random.default_rng(seed)
        arr = (rng.random((rows, cols)) * 1000).astype(np.uint16)
    ds.Rows, ds.Columns = rows, cols
    ds.BitsAllocated = 16
    ds.BitsStored = 16
    ds.HighBit = 15
    ds.SamplesPerPixel = 1
    ds.PixelRepresentation = 0
    ds.PhotometricInterpretation = "MONOCHROME2"
    ds.PixelData = arr.tobytes()

    ds.save_as(str(path), enforce_file_format=True)
    return path


@pytest.fixture
def dicom_factory(tmp_path: Path):
    """Return a factory that writes synthetic DICOM files under a temp dir."""

    def _factory(name: str = "img.dcm", **kwargs) -> Path:
        return make_synthetic_dicom(tmp_path / name, **kwargs)

    return _factory


@pytest.fixture
def sample_dataset(dicom_factory) -> pydicom.Dataset:
    """A freshly-read synthetic dataset with PHI present."""
    return pydicom.dcmread(str(dicom_factory()), force=True)


@pytest.fixture
def raw_tree(tmp_path: Path) -> Path:
    """A small ``data_raw``-style tree with a few synthetic DICOM files."""
    raw = tmp_path / "raw"
    make_synthetic_dicom(raw / "p0" / "a.dcm", patient_id="P0", seed=1)
    make_synthetic_dicom(raw / "p0" / "b.dcm", patient_id="P0", seed=2)
    make_synthetic_dicom(raw / "p1" / "c.dcm", patient_id="P1", rows=300, cols=300, seed=3)
    return raw
