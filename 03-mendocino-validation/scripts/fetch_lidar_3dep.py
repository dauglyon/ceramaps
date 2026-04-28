"""Phase 1.6 — fetch USGS 3DEP 1/3 arc-second DEM (~10 m) over EXTENDED.

This is the cheap-but-sufficient path. The 1m FEMA Mendocino LiDAR (~3.4 GB
across 7 tiles) is overkill for hummocky-serpentinite morphology
detection (target wavelength 50–200 m). The 1/3 arc-second product is a
single 394 MB tile (n40w124) that covers EXTENDED entirely.

We resample the raw 10 m DEM to a 50 m working grid (0.0005°) before
deriving slope and hummock-index. 50 m is fine enough to resolve
~50–200 m hummocky features and 5x coarser than the score grid (250 m)
that consumers downsample to anyway. Native-resolution storage of
40 M-pixel float32 rasters wastes ~100 MB per output for no analytic
benefit.

After fetching we compute slope and a hummock index. The raw DEM
itself is not persisted — it's already in `raw/USGS_13_*.tif`.
"""
from __future__ import annotations

import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.transform import from_bounds
from rasterio.warp import reproject

PROJ = Path("/home/dauglyon/projects/ceramaps/03-mendocino-validation")
RAW = PROJ / "data/raw"
DERIVED = PROJ / "data/derived"

# 2025-05-20 vintage 1/3 arc-second tile, covers 39-40 N, -124 to -123 W
DEM_URL = (
    "https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/13/TIFF/"
    "historical/n40w124/USGS_13_n40w124_20250520.tif"
)
EXTENDED = (-123.85, 39.00, -123.20, 39.50)
PAD_DEG = 0.02
RES_DEG = 0.0005  # ~50 m at this latitude — 5x finer than score grid, 5x coarser than native


def download(url: str, dest: Path):
    if dest.exists() and dest.stat().st_size > 100_000_000:
        print(f"  {dest.name} already exists ({dest.stat().st_size} bytes); skipping")
        return
    print(f"  downloading {url}")
    req = Request(url, headers={"User-Agent": "ceramaps-03/0.1"})
    with urlopen(req, timeout=600) as resp, dest.open("wb") as f:
        shutil.copyfileobj(resp, f)
    print(f"  saved {dest} ({dest.stat().st_size} bytes)")


def resample_dem(src_path: Path, bbox, pad: float, res_deg: float):
    """Read raw DEM, reproject + resample to a WGS84 grid at `res_deg`
    over `bbox + pad`. Returns (arr, transform). The raw DEM is not
    persisted — it's already in `raw/`."""
    w, s, e, n = bbox
    box = (w - pad, s - pad, e + pad, n + pad)
    out_w_cells = int(round((box[2] - box[0]) / res_deg))
    out_h_cells = int(round((box[3] - box[1]) / res_deg))
    out_transform = from_bounds(box[0], box[1], box[2], box[3], out_w_cells, out_h_cells)
    dst = np.full((out_h_cells, out_w_cells), np.nan, dtype="float32")
    with rasterio.open(src_path) as src:
        src_nodata = src.nodata
        reproject(
            source=rasterio.band(src, 1), destination=dst,
            src_transform=src.transform, src_crs=src.crs,
            src_nodata=src_nodata,
            dst_transform=out_transform, dst_crs="EPSG:4326",
            dst_nodata=np.nan, resampling=Resampling.average,
        )
    dst = np.where(dst < -10000, np.nan, dst)
    print(f"  resampled DEM to {dst.shape} @ ~{res_deg*111*1000:.0f} m  "
          f"finite={int(np.isfinite(dst).sum())}  "
          f"range=[{float(np.nanmin(dst)):.1f}, {float(np.nanmax(dst)):.1f}] m")
    return dst, out_transform


def derive_slope(z: np.ndarray, transform, out_path: Path):
    """Approximate slope (degrees) on a lat/lon grid. Uses local
    cell sizes derived from latitude — adequate for the small EXTENDED area."""
    dy_deg = -transform.e
    dx_deg = transform.a
    h, w = z.shape
    lat0 = transform.f + 0.5 * (-dy_deg)
    lats = lat0 - dy_deg * np.arange(h)
    cos_lat = np.cos(np.deg2rad(lats))
    dx_m_per_row = (dx_deg * 111320.0 * cos_lat)[:, None]  # (h, 1)
    dy_m = dy_deg * 110540.0  # scalar

    z_filled = np.where(np.isfinite(z), z, np.nan)
    dz_dx = np.zeros_like(z, dtype="float32")
    dz_dy = np.zeros_like(z, dtype="float32")
    dz_dx[:, 1:-1] = (z_filled[:, 2:] - z_filled[:, :-2]) / (2 * dx_m_per_row)
    dz_dy[1:-1, :] = (z_filled[2:, :] - z_filled[:-2, :]) / (2 * dy_m)
    slope_rad = np.arctan(np.hypot(dz_dx, dz_dy))
    slope_deg = np.rad2deg(slope_rad).astype("float32")
    slope_deg = np.where(np.isfinite(z), slope_deg, np.nan)
    profile = {
        "driver": "GTiff", "height": h, "width": w, "count": 1,
        "dtype": "float32", "crs": "EPSG:4326", "transform": transform,
        "compress": "deflate", "predictor": 3, "tiled": False, "nodata": np.nan,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(out_path, "w", **profile) as dst:
        dst.write(slope_deg, 1)
    finite = np.isfinite(slope_deg)
    print(f"  -> {out_path.name}  shape={slope_deg.shape}  finite={int(finite.sum())}  "
          f"slope p50/p90/p99 = "
          f"{np.nanpercentile(slope_deg, 50):.2f}/{np.nanpercentile(slope_deg, 90):.2f}/"
          f"{np.nanpercentile(slope_deg, 99):.2f} deg")


def derive_hummock(z: np.ndarray, transform, out_path: Path, smooth_radius_cells: int = 6):
    """Hummocky-surface index: local-window standard deviation of
    detrended elevation. Captures small-scale vertical relief that
    serpentinite expresses as 50–200 m hummocks. At ~50 m cells, a
    6-cell radius gives a ~300 m smoothing window."""
    from scipy.ndimage import uniform_filter

    finite_mask = np.isfinite(z)
    z_filled = np.where(finite_mask, z, float(np.nanmean(z)))
    z_smooth = uniform_filter(z_filled, size=smooth_radius_cells)
    detrended = z_filled - z_smooth
    var = uniform_filter(detrended ** 2, size=smooth_radius_cells)
    hummock = np.sqrt(np.clip(var, 0, None)).astype("float32")
    hummock = np.where(finite_mask, hummock, np.nan)

    h, w = z.shape
    profile = {
        "driver": "GTiff", "height": h, "width": w, "count": 1,
        "dtype": "float32", "crs": "EPSG:4326", "transform": transform,
        "compress": "deflate", "predictor": 3, "tiled": False, "nodata": np.nan,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(out_path, "w", **profile) as dst:
        dst.write(hummock, 1)
    print(f"  -> {out_path.name}  shape={hummock.shape}  finite={int(finite_mask.sum())}  "
          f"hummock p50/p90/p99 = "
          f"{np.nanpercentile(hummock, 50):.3f}/{np.nanpercentile(hummock, 90):.3f}/"
          f"{np.nanpercentile(hummock, 99):.3f} m")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    RAW.mkdir(parents=True, exist_ok=True)
    DERIVED.mkdir(parents=True, exist_ok=True)
    raw_dem = RAW / "USGS_13_n40w124_20250520.tif"
    slope_path = DERIVED / "dem_slope.tif"
    hummock_path = DERIVED / "dem_hummock.tif"

    download(DEM_URL, raw_dem)
    z, transform = resample_dem(raw_dem, EXTENDED, PAD_DEG, RES_DEG)
    derive_slope(z, transform, slope_path)
    derive_hummock(z, transform, hummock_path)

    manifest = {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "source_url": DEM_URL,
        "raw_sha256": sha256(raw_dem),
        "raw_size": raw_dem.stat().st_size,
        "working_grid_res_deg": RES_DEG,
        "slope_tif": str(slope_path),
        "hummock_tif": str(hummock_path),
        "bbox": list(EXTENDED),
    }
    (DERIVED / "lidar_manifest.json").write_text(json.dumps(manifest, indent=2))
    print(f"\nwrote {DERIVED/'lidar_manifest.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
