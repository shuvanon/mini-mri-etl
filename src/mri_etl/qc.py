"""Quality control for preprocessed DICOM datasets.

Unlike a bare pass/fail check, :func:`basic_qc` also returns per-image metrics
(intensity statistics, foreground coverage) that are loaded into DuckDB so the
dashboard can surface dataset-level quality trends. Failures are recorded as
explicit issue codes rather than being silently swallowed.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pydicom

# Pixels above this fraction of the dynamic range count as "foreground".
_FOREGROUND_THRESHOLD = 0.10


@dataclass
class QCResult:
    """Result of quality-controlling one dataset."""

    ok: bool
    issues: list[str] = field(default_factory=list)
    metrics: dict[str, float] = field(default_factory=dict)


def basic_qc(ds: pydicom.Dataset) -> QCResult:
    """Validate ``ds`` and compute per-image metrics.

    Issue codes:
        * ``no_pixel_array`` - pixel data missing or undecodable
        * ``empty_pixels`` - zero-size pixel array
        * ``all_zero_pixels`` - image is entirely zero
        * ``missing_dims`` - ``Rows``/``Columns`` not set
    """
    issues: list[str] = []
    metrics: dict[str, float] = {}

    try:
        arr = ds.pixel_array
    except (AttributeError, ValueError, TypeError) as exc:  # undecodable pixel data
        issues.append("no_pixel_array")
        return QCResult(ok=False, issues=issues, metrics={"error": 1.0, "detail_len": float(len(str(exc)))})

    if arr.size == 0:
        issues.append("empty_pixels")
    else:
        arr_f = arr.astype(np.float64)
        rng = float(arr_f.max() - arr_f.min())
        threshold = arr_f.min() + _FOREGROUND_THRESHOLD * rng if rng > 0 else 0.0
        metrics = {
            "min": float(arr_f.min()),
            "max": float(arr_f.max()),
            "mean": float(arr_f.mean()),
            "std": float(arr_f.std()),
            "frac_nonzero": float(np.count_nonzero(arr) / arr.size),
            "foreground_frac": float(np.mean(arr_f > threshold)) if rng > 0 else 0.0,
            "n_pixels": float(arr.size),
        }
        if np.all(arr == 0):
            issues.append("all_zero_pixels")

    if not hasattr(ds, "Rows") or not hasattr(ds, "Columns"):
        issues.append("missing_dims")

    return QCResult(ok=len(issues) == 0, issues=issues, metrics=metrics)
