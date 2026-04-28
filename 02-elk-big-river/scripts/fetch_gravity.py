"""Phase 1.1 — clip USGS isostatic gravity grid to EXTENDED bbox.

The downloadable GeoTIFFs at mrdata.usgs.gov/gravity/ are 8-bit RGB
renderings, not data. The actual numerical grid is shipped as Geosoft
GXF (`isograv.gxf.gz`) in NAD27 / Albers Equal-Area Conic (USGS DDS-9
projection: standard parallels 29.5 and 45.5, central meridian -96°,
clarke 1866 ellipsoid). The GXF auto-detected CRS in rasterio is
malformed; we override it with the documented PROJ4 string before
reprojecting to WGS84 and clipping to EXTENDED.

Bouguer (`bouguer_sdd.e00.gz`) is also available but the .e00.gz URL
returns 404 from the public web; we proceed with isostatic only.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import rasterio
from rasterio.warp import Resampling, calculate_default_transform, reproject

PROJ = Path("/home/dauglyon/projects/ceramaps/02-elk-big-river")
RAW = PROJ / "data/raw"
DERIVED = PROJ / "data/derived"

EXTENDED = (-123.85, 39.00, -123.20, 39.50)
PAD_DEG = 0.10

DDS9_ALBERS = (
    "+proj=aea +lat_1=29.5 +lat_2=45.5 +lat_0=0 +lon_0=-96 "
    "+x_0=0 +y_0=0 +ellps=clrk66 +datum=NAD27 +units=m +no_defs"
)


def parse_gxf_header(path: Path) -> dict:
    """Extract the key positional fields from a Geosoft GXF header."""
    keys = {
        "POINTS": int,
        "ROWS": int,
        "XORIGIN": float,
        "YORIGIN": float,
        "PTSEPARATION": float,
        "RWSEPARATION": float,
        "SENSE": int,
    }
    out: dict[str, float] = {}
    with path.open() as f:
        cur = None
        for line in f:
            stripped = line.strip()
            if stripped.startswith("#"):
                cur = stripped[1:]
                continue
            if cur in keys and stripped:
                out[cur] = keys[cur](stripped)
                cur = None
            if len(out) == len(keys):
                break
    return out


def reproject_clip(src_path: Path, dst_path: Path, bbox, pad: float):
    w, s, e, n = bbox
    box = (w - pad, s - pad, e + pad, n + pad)

    h = parse_gxf_header(src_path)
    ncols, nrows = h["POINTS"], h["ROWS"]
    dx, dy = h["PTSEPARATION"], h["RWSEPARATION"]
    xmin = h["XORIGIN"]
    ymin = h["YORIGIN"]
    # GXF SENSE=1 means rows ordered south-to-north (origin at bottom-left).
    # Build the source transform with the array's row 0 mapped to YMAX so
    # rasterio's standard top-left convention works correctly.
    ymax = ymin + nrows * dy
    src_transform = rasterio.transform.from_origin(xmin, ymax, dx, dy)

    with rasterio.open(src_path) as src:
        arr = src.read(1).astype("float32")
        src_nodata = src.nodata
    if h["SENSE"] == 1:
        arr = np.flipud(arr)
    arr = np.where((np.abs(arr - src_nodata) < 1) | (arr < -1e30), np.nan, arr)

    src_crs = DDS9_ALBERS
    dst_crs = "EPSG:4326"
    out_w = int((box[2] - box[0]) / 0.01)
    out_h = int((box[3] - box[1]) / 0.01)
    out_transform = rasterio.transform.from_bounds(
        box[0], box[1], box[2], box[3], out_w, out_h
    )
    dst_arr = np.full((out_h, out_w), np.nan, dtype="float32")
    reproject(
        source=arr,
        destination=dst_arr,
        src_transform=src_transform,
        src_crs=src_crs,
        src_nodata=np.nan,
        dst_transform=out_transform,
        dst_crs=dst_crs,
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
        f"range=[{np.nanmin(dst_arr):.2f}, {np.nanmax(dst_arr):.2f}] mGal"
    )


def main() -> int:
    DERIVED.mkdir(parents=True, exist_ok=True)
    reproject_clip(RAW / "isograv.gxf", DERIVED / "gravity_isostatic.tif", EXTENDED, PAD_DEG)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
