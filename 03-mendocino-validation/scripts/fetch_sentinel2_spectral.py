"""Phase 1.7 — fetch Sentinel-2 L2A bands and compute spectral indices.

Targets the 2024-10-03 cloud-free Sentinel-2A scene over MGRS tile 10SDJ
(found via Element84 STAC search, eo:cloud_cover=0.0%).

Workflow:
  1. Stream B11 (SWIR1, 1610 nm), B12 (SWIR2, 2190 nm), B04 (red),
     B8A (narrow NIR), B02 (blue) from public S3 COGs over a window
     covering EXTENDED.
  2. Reproject to WGS84 / 0.0001° (~10 m) over EXTENDED.
  3. Compute:
     - NDVI = (B8A - B04) / (B8A + B04)
     - clay_index (Mg-OH proxy) = B11 / B12 (high → clay/mica/serpentine)
     - exposure_mask = NDVI < 0.40 (sparse vegetation / bare rock)
  4. Sample indices at confirmed candidate footprints.

Heavily-vegetated coastal Mendocino means most pixels mask out; this is
target-of-opportunity over sea cliffs, road cuts, landslide scarps.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.transform import from_bounds
from rasterio.warp import reproject

PROJ = Path("/home/dauglyon/projects/ceramaps/03-mendocino-validation")
RAW = PROJ / "data/raw"
DERIVED = PROJ / "data/derived"

EXTENDED = (-123.85, 39.00, -123.20, 39.50)
PAD_DEG = 0.02
RES_DEG = 0.0005  # ~50 m at 39° N. Native S2 SWIR is 20 m; we don't need
                  # finer than 50 m for analysis at the 250 m score grid.

# 2024-10-03 cloud-free scene; tile 10SDJ
SCENE = "S2A_10SDJ_20241003_0_L2A"
S3_BASE = f"https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/10/S/DJ/2024/10/{SCENE}"
BANDS = {
    "B02": f"{S3_BASE}/B02.tif",  # 10 m blue 490 nm
    "B04": f"{S3_BASE}/B04.tif",  # 10 m red 665 nm
    "B8A": f"{S3_BASE}/B8A.tif",  # 20 m narrow NIR 865 nm
    "B11": f"{S3_BASE}/B11.tif",  # 20 m SWIR1 1610 nm
    "B12": f"{S3_BASE}/B12.tif",  # 20 m SWIR2 2190 nm
}


def reproject_band(src_url: str, out_w: int, out_h: int, dst_transform):
    """Stream a Sentinel-2 COG band and reproject to the target grid."""
    print(f"  reprojecting {src_url.rsplit('/', 1)[-1]}")
    with rasterio.open(src_url) as src:
        dst = np.full((out_h, out_w), np.nan, dtype="float32")
        reproject(
            source=rasterio.band(src, 1), destination=dst,
            src_transform=src.transform, src_crs=src.crs,
            src_nodata=src.nodata,
            dst_transform=dst_transform, dst_crs="EPSG:4326",
            dst_nodata=np.nan, resampling=Resampling.bilinear,
        )
    return dst


def write_band(arr, profile_template, dst_path):
    profile = dict(profile_template)
    profile.update({"dtype": "float32", "count": 1, "compress": "deflate",
                    "predictor": 3, "tiled": False, "nodata": np.nan})
    profile.pop("blockxsize", None)
    profile.pop("blockysize", None)
    dst_path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(dst_path, "w", **profile) as dst:
        dst.write(arr.astype("float32"), 1)


def sample_at(arr, transform, lon, lat):
    col = int((lon - transform.c) / transform.a)
    row = int((lat - transform.f) / transform.e)
    if 0 <= row < arr.shape[0] and 0 <= col < arr.shape[1]:
        v = float(arr[row, col])
        return v if np.isfinite(v) else None
    return None


def main() -> int:
    DERIVED.mkdir(parents=True, exist_ok=True)
    w, s, e, n = EXTENDED
    box = (w - PAD_DEG, s - PAD_DEG, e + PAD_DEG, n + PAD_DEG)
    out_w = int((box[2] - box[0]) / RES_DEG)
    out_h = int((box[3] - box[1]) / RES_DEG)
    transform = from_bounds(box[0], box[1], box[2], box[3], out_w, out_h)
    print(f"target grid {out_h}×{out_w}, ~{RES_DEG*111:.1f} km × {RES_DEG*111:.1f} km cells")

    bands = {}
    for name, url in BANDS.items():
        try:
            bands[name] = reproject_band(url, out_w, out_h, transform)
        except Exception as exc:
            print(f"    failed: {exc}")
            return 2

    # Sentinel-2 L2A reflectance is scaled to 0..10000; convert to 0..1
    for name in bands:
        bands[name] = bands[name] / 10000.0

    # NDVI
    b04 = bands["B04"]
    b8a = bands["B8A"]
    denom = b8a + b04
    ndvi = np.where(denom > 0, (b8a - b04) / denom, np.nan).astype("float32")

    # Clay / Mg-OH proxy: B11 / B12 (Sentinel-2 broad-band approximation)
    b11 = bands["B11"]
    b12 = bands["B12"]
    clay = np.where((b11 > 0) & (b12 > 0), b11 / b12, np.nan).astype("float32")

    # Exposure mask: low NDVI = bare/sparse vegetation
    exposure = (ndvi < 0.4) & np.isfinite(ndvi)
    print(f"NDVI: finite={int(np.isfinite(ndvi).sum())}/{ndvi.size}  "
          f"p50={np.nanpercentile(ndvi, 50):.2f}  exposure_pixels={int(exposure.sum())}")
    print(f"clay (B11/B12): finite={int(np.isfinite(clay).sum())}/{clay.size}  "
          f"p50={np.nanpercentile(clay, 50):.3f}  p90={np.nanpercentile(clay, 90):.3f}")

    profile_template = {
        "driver": "GTiff",
        "height": out_h, "width": out_w,
        "count": 1, "dtype": "float32",
        "crs": "EPSG:4326", "transform": transform,
        "nodata": np.nan,
    }

    write_band(ndvi, profile_template, DERIVED / "s2_ndvi.tif")
    write_band(clay, profile_template, DERIVED / "s2_clay_index.tif")
    write_band(exposure.astype("uint8"), {**profile_template, "dtype": "uint8", "nodata": None},
               DERIVED / "s2_exposure_mask.tif")

    # Sample at candidate cells
    candidates = {
        "talc_primary_02": (-123.7238, 39.1663),
        "talc_primary_03_new": (-123.7438, 39.2037),
        "Mn_chert_primary": (-123.6263, 39.1963),
        "blueschist_primary": (-123.6213, 39.3088),
        "limestone_primary_03_new": (-123.7988, 39.2788),
        "Mn_district_02": (-123.3863, 39.4438),
        "Mn_district_03_north_extension": (-123.3863, 39.4913),
        "bell_valley": (-123.354, 39.006),
    }
    samples = {}
    for name, (lon, lat) in candidates.items():
        samples[name] = {
            "lon": lon, "lat": lat,
            "ndvi": sample_at(ndvi, transform, lon, lat),
            "clay": sample_at(clay, transform, lon, lat),
            "exposure": bool(sample_at(exposure.astype("float32"), transform, lon, lat) or 0),
        }
        s = samples[name]
        print(f"  {name:34s}  NDVI={s['ndvi']!s:>10}  clay={s['clay']!s:>10}  "
              f"bare={s['exposure']}")

    manifest = {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "scene_id": SCENE,
        "scene_date": "2024-10-03",
        "cloud_cover_percent": 0.0,
        "bbox": list(EXTENDED),
        "outputs": {
            "ndvi": str(DERIVED / "s2_ndvi.tif"),
            "clay_index": str(DERIVED / "s2_clay_index.tif"),
            "exposure_mask": str(DERIVED / "s2_exposure_mask.tif"),
        },
        "candidate_samples": samples,
        "notes": (
            "Sentinel-2 has only two SWIR bands (B11 1610 nm, B12 2190 nm), "
            "too broad to specifically isolate Mg-OH (2200 nm) vs Al-OH "
            "(2160 nm) or carbonate (2330 nm). The B11/B12 ratio is a clay "
            "PROXY only. Use ASTER (bands 6/7/8) for true Mg-OH separation."
        ),
    }
    (DERIVED / "spectral_manifest.json").write_text(json.dumps(manifest, indent=2))
    print(f"\nwrote {DERIVED/'spectral_manifest.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
