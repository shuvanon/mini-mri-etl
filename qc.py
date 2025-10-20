import numpy as np
import pydicom

def basic_qc(ds: pydicom.Dataset) -> dict:
    issues = []
    try:
        arr = ds.pixel_array
        if arr.size == 0: issues.append("empty_pixels")
        if np.all(arr == 0): issues.append("all_zero_pixels")
    except Exception:
        issues.append("no_pixel_array")
    if not hasattr(ds, "Rows") or not hasattr(ds, "Columns"):
        issues.append("missing_dims")
    return {"ok": len(issues) == 0, "issues": issues}
