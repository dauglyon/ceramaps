"""Phase 1.1 — fetch USGS NAMAG / national magnetic anomaly compilation.

Independence claim (modest): NAMAG is a separate USGS compilation from
SIM 3188. While NAMAG over Northern California likely incorporates the
same flightline data SIM 3188 used, it applies different
processing/filter parameters. The "magnetic.gxf.gz" file is the
continental US merged anomaly; the "USmag_hp500" version applies a
500 m high-pass filter (analogous to SIM 3188 sheet 2 "residual" but
with a different filter cutoff).

Comparing 02's mag_residual to NAMAG over PRIMARY tells us: do the
talc-candidate's mag-low and the east-edge mag patterns survive a
different filter choice? If yes, mag signal is robust; if no, the
signal is filter-specific.

URL pattern (per https://mrdata.usgs.gov/magnetic/):
  - magnetic.gxf.gz       — original merged anomaly, NAD27 Albers DDS-9
  - magnetic.xyz.gz       — same data as XYZ text
  - USmag_hp500.zip       — high-pass-500m filtered ArcGIS Grid (large)

We pull the GXF (it's the same format Project 02 used for gravity) and
reproject + clip to EXTENDED.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

import numpy as np
import rasterio
from rasterio.warp import Resampling, reproject

PROJ = Path("/home/dauglyon/projects/ceramaps/03-mendocino-validation")
RAW = PROJ / "data/raw"
DERIVED = PROJ / "data/derived"

EXTENDED = (-123.85, 39.00, -123.20, 39.50)
PAD_DEG = 0.10

GXF_URL = "https://mrdata.usgs.gov/magnetic/magnetic.gxf.gz"
DDS9_ALBERS = (
    "+proj=aea +lat_1=29.5 +lat_2=45.5 +lat_0=0 +lon_0=-96 "
    "+x_0=0 +y_0=0 +ellps=clrk66 +datum=NAD27 +units=m +no_defs"
)


def parse_gxf_header(path: Path) -> dict:
    keys = {
        "POINTS": int, "ROWS": int,
        "XORIGIN": float, "YORIGIN": float,
        "PTSEPARATION": float, "RWSEPARATION": float,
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


def download(url: str, dest: Path):
    if dest.exists() and dest.stat().st_size > 1024:
        print(f"  {dest.name} already exists ({dest.stat().st_size} bytes); skipping download")
        return
    print(f"  downloading {url}")
    req = Request(url, headers={"User-Agent": "ceramaps-03/0.1"})
    with urlopen(req, timeout=120) as resp, dest.open("wb") as f:
        shutil.copyfileobj(resp, f)
    print(f"  saved {dest} ({dest.stat().st_size} bytes)")


def gunzip(src: Path, dst: Path):
    if dst.exists() and dst.stat().st_size > 1024:
        print(f"  {dst.name} already exists ({dst.stat().st_size} bytes); skipping unzip")
        return
    with gzip.open(src, "rb") as fin, dst.open("wb") as fout:
        shutil.copyfileobj(fin, fout)
    print(f"  unzipped {dst} ({dst.stat().st_size} bytes)")


def reproject_clip_gxf(gxf_path: Path, dst_path: Path, bbox, pad: float):
    w, s, e, n = bbox
    box = (w - pad, s - pad, e + pad, n + pad)

    h = parse_gxf_header(gxf_path)
    ncols, nrows = h["POINTS"], h["ROWS"]
    dx, dy = h["PTSEPARATION"], h["RWSEPARATION"]
    print(f"  GXF header: {ncols}x{nrows}  cell={dx}m  origin=({h['XORIGIN']}, {h['YORIGIN']})  SENSE={h['SENSE']}")

    # Trust rasterio's read-orientation (row 0 at top, y decreasing) but
    # override the auto-detected CRS — for a DDS-9 grid rasterio reports
    # `GEOGCS["NAD27"]` which is wrong (the values are in metres).
    with rasterio.open(gxf_path) as src:
        arr = src.read(1).astype("float32")
        src_transform = src.transform
    arr = np.where(np.abs(arr) > 1e30, np.nan, arr)
    print(f"  source array shape={arr.shape}  finite={np.isfinite(arr).sum()}/{arr.size}  "
          f"range=[{np.nanmin(arr):.2f}, {np.nanmax(arr):.2f}]")

    out_w_cells = int((box[2] - box[0]) / 0.005)  # ~500 m
    out_h_cells = int((box[3] - box[1]) / 0.005)
    out_transform = rasterio.transform.from_bounds(
        box[0], box[1], box[2], box[3], out_w_cells, out_h_cells
    )
    dst_arr = np.full((out_h_cells, out_w_cells), np.nan, dtype="float32")
    reproject(
        source=arr,
        destination=dst_arr,
        src_transform=src_transform,
        src_crs=DDS9_ALBERS,
        src_nodata=np.nan,
        dst_transform=out_transform,
        dst_crs="EPSG:4326",
        dst_nodata=np.nan,
        resampling=Resampling.bilinear,
    )

    profile = {
        "driver": "GTiff", "height": out_h_cells, "width": out_w_cells,
        "count": 1, "dtype": "float32", "crs": "EPSG:4326",
        "transform": out_transform, "nodata": np.nan,
        "compress": "deflate", "predictor": 3, "tiled": False,
    }
    dst_path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(dst_path, "w", **profile) as dst:
        dst.write(dst_arr, 1)
    finite = int(np.isfinite(dst_arr).sum())
    print(
        f"  -> {dst_path.name}  shape={dst_arr.shape}  finite={finite}/{dst_arr.size}  "
        f"range=[{np.nanmin(dst_arr):.2f}, {np.nanmax(dst_arr):.2f}] nT"
    )


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    RAW.mkdir(parents=True, exist_ok=True)
    DERIVED.mkdir(parents=True, exist_ok=True)
    gz_path = RAW / "magnetic.gxf.gz"
    gxf_path = RAW / "magnetic.gxf"
    out_tif = DERIVED / "namag_extended.tif"

    download(GXF_URL, gz_path)
    gunzip(gz_path, gxf_path)
    reproject_clip_gxf(gxf_path, out_tif, EXTENDED, PAD_DEG)

    manifest = {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "source_url": GXF_URL,
        "raw_gz_sha256": sha256(gz_path),
        "raw_gxf_sha256": sha256(gxf_path),
        "out_tif": str(out_tif),
        "out_tif_sha256": sha256(out_tif),
        "out_tif_size": out_tif.stat().st_size,
    }
    (DERIVED / "namag_manifest.json").write_text(json.dumps(manifest, indent=2))
    print(f"\nwrote {DERIVED/'namag_manifest.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
