"""Tests for intensity rescaling and spatial standardisation."""

from __future__ import annotations

import numpy as np
import pytest

from mri_etl.preprocess import center_crop_or_pad, preprocess, rescale01


def test_rescale01_bounds() -> None:
    arr = np.array([[0, 5], [10, 20]], dtype=np.int16)
    out = rescale01(arr)
    assert out.dtype == np.float32
    assert out.min() == 0.0
    assert out.max() == 1.0


def test_rescale01_constant_is_zero() -> None:
    arr = np.full((4, 4), 7, dtype=np.int16)
    out = rescale01(arr)
    assert np.all(out == 0.0)


def test_pad_small_image() -> None:
    arr = np.ones((10, 8), dtype=np.float32)
    out = center_crop_or_pad(arr, (16, 16))
    assert out.shape == (16, 16)
    assert out.sum() == 80  # original ones preserved, rest zero-padded


def test_crop_large_image() -> None:
    arr = np.ones((40, 40), dtype=np.float32)
    out = center_crop_or_pad(arr, (16, 16))
    assert out.shape == (16, 16)


def test_non_2d_raises() -> None:
    with pytest.raises(ValueError):
        center_crop_or_pad(np.ones((4, 4, 3), dtype=np.float32), (8, 8))


def test_preprocess_standardises(sample_dataset) -> None:
    out = preprocess(sample_dataset, target=(256, 256))
    assert (out.Rows, out.Columns) == (256, 256)
    assert out.BitsAllocated == 16
    assert out.pixel_array.dtype == np.uint16
    assert out.pixel_array.shape == (256, 256)
