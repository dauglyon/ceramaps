"""Phase 1.4 — clip SIM 3188 aeromagnetic grids to EXTENDED bbox + reproject
to WGS84 lon/lat for downstream alignment.

Inputs (from Project 01):
  ../01-franciscan-coastal-belt/data/derived/sheet1b_utm.tif (merged anomaly)
  ../01-franciscan-coastal-belt/data/derived/sheet2_utm.tif  (residual anomaly)

Per the Project 02 plan, mag is *supporting* only — it's used downstream
for structural lineaments and for magnetic-low detection inside ultramafic
polygons. Not a primary signal.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import rasterio
from rasterio.warp import Resampling, calculate_default_transform, reproject

PROJ01 = Path("/home/dauglyon/projects/ceramaps/01-franciscan-coastal-belt")
PROJ = Path("/home/dauglyon/projects/ceramaps/02-elk-big-river")
DERIVED = PROJ / "data/derived"

EXTENDED = (-123.85, 39.00, -123.20, 39.50)
PAD_DEG = 0.05
RES_DEG = 0.0025  # ~280 m at this latitude — close to the source 200 m


def reproject_clip(src_path: Path, dst_path: Path, bbox, pad: float, res: float):
    w, s, e, n = bbox
    box = (w - pad, s - pad, e + pad, n + pad)
    with rasterio.open(src_path) as src:
        out_w = int((box[2] - box[0]) / res)
        out_h = int((box[3] - box[1]) / res)
        out_transform = rasterio.transform.from_bounds(
            box[0], box[1], box[2], box[3], out_w, out_h
        )
        dst_arr = np.full((out_h, out_w), np.nan, dtype="float32")
        reproject(
            source=rasterio.band(src, 1),
            destination=dst_arr,
            src_transform=src.transform,
            src_crs=src.crs,
            src_nodata=src.nodata,
            dst_transform=out_transform,
            dst_crs="EPSG:4326",
            dst_nodata=np.nan,
            resampling=Resampling.bilinear,
        )

    profile = {
        "driver": "GTiff",
        "height": out_h,
        "width": out_w,
        "count": 1,
        "dtype": "float32",
        "crs": "EPSG:4326",
        "transform": out_transform,
        "nodata": np.nan,
        "compress": "deflate",
        "predictor": 3,
        "tiled": False,
    }
    dst_path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(dst_path, "w", **profile) as dst:
        dst.write(dst_arr, 1)
    finite = np.isfinite(dst_arr)
    print(
        f"  {src_path.name} -> {dst_path.name}  shape={dst_arr.shape}  "
        f"finite={finite.sum()}/{dst_arr.size}  "
        f"range=[{np.nanmin(dst_arr):.2f}, {np.nanmax(dst_arr):.2f}] nT"
    )


def main() -> int:
    DERIVED.mkdir(parents=True, exist_ok=True)
    reproject_clip(
        PROJ01 / "data/derived/sheet1b_utm.tif",
        DERIVED / "mag_merged_extended.tif",
        EXTENDED,
        PAD_DEG,
        RES_DEG,
    )
    reproject_clip(
        PROJ01 / "data/derived/sheet2_utm.tif",
        DERIVED / "mag_residual_extended.tif",
        EXTENDED,
        PAD_DEG,
        RES_DEG,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
