"""Intensity normalisation and spatial standardisation of DICOM pixel data.

Each image is rescaled to ``[0, 1]`` by min-max normalisation, center-cropped or
zero-padded to a fixed target size, then re-encoded as 16-bit unsigned integers
so every slice leaving the pipeline has identical geometry and bit depth - the
uniform tensor shape downstream ML models expect.
"""

from __future__ import annotations

import numpy as np
import pydicom


def rescale01(arr: np.ndarray) -> np.ndarray:
    """Min-max rescale ``arr`` to ``float32`` in ``[0, 1]``.

    A constant image (``max == min``) maps to all zeros to avoid divide-by-zero.
    """
    arr = arr.astype(np.float32)
    mn, mx = float(np.min(arr)), float(np.max(arr))
    if mx > mn:
        return (arr - mn) / (mx - mn)
    return np.zeros_like(arr, dtype=np.float32)


def center_crop_or_pad(arr: np.ndarray, target: tuple[int, int] = (256, 256)) -> np.ndarray:
    """Center-crop or zero-pad a 2-D array to ``target`` ``(height, width)``.

    Dimensions smaller than the target are symmetrically zero-padded; larger
    dimensions are symmetrically cropped. Off-by-one asymmetry favours the
    leading edge, matching common deep-learning preprocessing conventions.
    """
    if arr.ndim != 2:
        raise ValueError(f"Expected a 2-D image, got shape {arr.shape!r}")

    h, w = arr.shape
    th, tw = target

    # Pad first so the array is at least target-sized in both dimensions.
    ph, pw = max(th - h, 0), max(tw - w, 0)
    arr = np.pad(
        arr,
        ((ph // 2, ph - ph // 2), (pw // 2, pw - pw // 2)),
        mode="constant",
        constant_values=0,
    )

    # Then center-crop down to the target.
    h2, w2 = arr.shape
    ys, xs = (h2 - th) // 2, (w2 - tw) // 2
    return arr[ys : ys + th, xs : xs + tw]


def preprocess(
    ds: pydicom.Dataset,
    target: tuple[int, int] = (256, 256),
) -> pydicom.Dataset:
    """Rescale, resize and re-encode ``ds`` in place; returns the same dataset.

    Raises ``ValueError`` for non-2-D pixel data (e.g. multi-frame), which the
    pipeline records as a per-file failure rather than crashing the run.
    """
    arr = ds.pixel_array
    arr = rescale01(arr)
    arr = center_crop_or_pad(arr, target)
    arr = (arr * 65535.0).astype(np.uint16)

    ds.PixelData = arr.tobytes()
    ds.Rows, ds.Columns = arr.shape
    ds.BitsAllocated = 16
    ds.BitsStored = 16
    ds.HighBit = 15
    ds.SamplesPerPixel = 1
    ds.PixelRepresentation = 0  # unsigned
    return ds
