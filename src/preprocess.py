import numpy as np
import pydicom

def _rescale01(arr):
    arr = arr.astype(np.float32)
    mn, mx = float(np.min(arr)), float(np.max(arr))
    return (arr - mn) / (mx - mn) if mx > mn else np.zeros_like(arr, dtype=np.float32)

def _center_crop_or_pad(arr, target=(256, 256)):
    h, w = arr.shape[:2]
    th, tw = target
    ph, pw = max(th - h, 0), max(tw - w, 0)
    arr = np.pad(arr,
                 ((ph//2, ph - ph//2), (pw//2, pw - pw//2)),
                 mode="constant", constant_values=0)
    h2, w2 = arr.shape[:2]
    ys, xs = (h2 - th)//2, (w2 - tw)//2
    return arr[ys:ys+th, xs:xs+tw]

def preprocess(ds: pydicom.Dataset) -> pydicom.Dataset:
    arr = ds.pixel_array
    arr = _rescale01(arr)
    arr = _center_crop_or_pad(arr, (256, 256))
    arr = (arr * 65535.0).astype(np.uint16)
    ds.PixelData = arr.tobytes()
    ds.Rows, ds.Columns = arr.shape
    ds.BitsAllocated = 16
    ds.BitsStored = 16
    ds.HighBit = 15
    ds.SamplesPerPixel = 1
    return ds
