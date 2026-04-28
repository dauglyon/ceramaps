"""Phase 2.1 — Method A: re-implement 02's signature scoring with new data.

Substitutions / additions vs. 02:
  - mag_residual / mag_merged → NAMAG (independent USGS magnetic compilation;
    Spearman 0.25 vs SIM3188 merged over EXTENDED — genuinely different signal).
  - LiDAR-derived `hummock` is added as a positive talc signal (serpentinite
    weathers to characteristic 50–200 m hummocky topography).
  - LiDAR `slope` enters with target-specific direction.
  - The contradiction rule the audit flagged (NAMAG HIGH inside `um` for talc)
    is now wired in, with penalty −0.5.
  - `Cu_fault_hosted` is dropped per audit recommendation 7 (signature too weak).
  - `dist_to_um` is REMOVED for PRIMARY scoring of talc — the audit found
    it's effectively constant in PRIMARY (32–64 km range, uniform). For
    EXTENDED scoring it's retained because it discriminates there.

Output grid is 250 m on EXTENDED, byte-comparable to 02's
`score_<target>_<scope>.tif` so Phase 3 can compute pixel-wise differences.
"""
from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.features import rasterize
from rasterio.transform import from_bounds
from rasterio.warp import Resampling, reproject
from scipy.ndimage import distance_transform_edt
from shapely.geometry import box as shp_box

PROJ02 = Path("/home/dauglyon/projects/ceramaps/02-elk-big-river")
PROJ = Path("/home/dauglyon/projects/ceramaps/03-mendocino-validation")
DERIVED = PROJ / "data/derived"

PRIMARY = (-123.85, 39.13, -123.62, 39.31)
EXTENDED = (-123.85, 39.00, -123.20, 39.50)
RES_DEG = 0.0025  # match 02


def make_grid(bbox):
    w, s, e, n = bbox
    out_w = int(round((e - w) / RES_DEG))
    out_h = int(round((n - s) / RES_DEG))
    return out_w, out_h, from_bounds(w, s, e, n, out_w, out_h)


def resample_to(src_path, out_w, out_h, transform):
    with rasterio.open(src_path) as src:
        dst = np.full((out_h, out_w), np.nan, dtype="float32")
        reproject(
            source=rasterio.band(src, 1), destination=dst,
            src_transform=src.transform, src_crs=src.crs,
            src_nodata=src.nodata,
            dst_transform=transform, dst_crs="EPSG:4326",
            dst_nodata=np.nan, resampling=Resampling.bilinear,
        )
    return dst


def rasterize_geom(geom, transform, out_w, out_h, all_touched=True):
    if geom is None or geom.is_empty:
        return np.zeros((out_h, out_w), dtype="uint8")
    return rasterize([(geom, 1)], out_shape=(out_h, out_w),
                     transform=transform, all_touched=all_touched, dtype="uint8")


def percentile_norm(a, mask, low_pct=10, high_pct=90):
    inside = a[mask & np.isfinite(a)]
    if inside.size < 5:
        return np.zeros_like(a, dtype="float32")
    lo, hi = np.percentile(inside, [low_pct, high_pct])
    if hi <= lo:
        return np.zeros_like(a, dtype="float32")
    return np.clip((a - lo) / (hi - lo), 0, 1).astype("float32")


def near_norm(arr, mask, cell_m, far_pct=90):
    inside = arr[mask & np.isfinite(arr)]
    if inside.size == 0:
        return np.zeros_like(arr, dtype="float32")
    far = np.percentile(inside, far_pct)
    return np.clip(1 - arr / max(far, cell_m), 0, 1).astype("float32")


def score_signals(signals, mask, cell_m, penalty_mask=None, penalty_value=0.0):
    out_h, out_w = mask.shape
    score = np.zeros((out_h, out_w), dtype="float32")
    for _, arr, direction, weight in signals:
        if direction in ("high", "low"):
            norm = percentile_norm(arr, mask)
            if direction == "low":
                norm = np.where(np.isfinite(arr), 1 - norm, 0).astype("float32")
            s = norm
        else:
            s = near_norm(arr, mask, cell_m)
        score += weight * s
    if penalty_mask is not None and penalty_value:
        score = score - penalty_value * penalty_mask.astype("float32")
    return score


def write_score(score, mask, out_w, out_h, transform, dst_path):
    out_arr = np.where(mask, score, np.nan).astype("float32")
    profile = {
        "driver": "GTiff", "height": out_h, "width": out_w,
        "count": 1, "dtype": "float32", "crs": "EPSG:4326",
        "transform": transform, "nodata": np.nan,
        "compress": "deflate", "predictor": 3, "tiled": False,
    }
    with rasterio.open(dst_path, "w", **profile) as dst:
        dst.write(out_arr, 1)


def top_n(score, mask, transform, n=20):
    arr = np.where(mask & np.isfinite(score), score, -np.inf)
    flat_idx = np.argsort(-arr, axis=None)[:n]
    out = []
    for k, idx in enumerate(flat_idx):
        row, col = np.unravel_index(idx, arr.shape)
        if not np.isfinite(arr[row, col]):
            continue
        lon = transform.c + (col + 0.5) * transform.a
        lat = transform.f + (row + 0.5) * transform.e
        out.append({"rank": k + 1, "score": float(arr[row, col]),
                    "lon": round(lon, 5), "lat": round(lat, 5)})
    return out


def main() -> int:
    DERIVED.mkdir(parents=True, exist_ok=True)
    out_w, out_h, transform = make_grid(EXTENDED)
    cell_m = RES_DEG * 111000

    print("Resampling raster signals to working grid (250 m)…")
    grav = resample_to(PROJ02 / "data/derived/gravity_isostatic.tif", out_w, out_h, transform)
    namag = resample_to(DERIVED / "namag_extended.tif", out_w, out_h, transform)
    slope = resample_to(DERIVED / "dem_slope.tif", out_w, out_h, transform)
    hummock = resample_to(DERIVED / "dem_hummock.tif", out_w, out_h, transform)

    primary_mask = rasterize_geom(shp_box(*PRIMARY), transform, out_w, out_h).astype(bool)
    extended_mask = np.ones_like(primary_mask, dtype=bool)

    litho = gpd.read_file(PROJ02 / "data/raw/cgs_lithology_extended.geojson")
    faults_all = gpd.read_file(PROJ02 / "data/raw/cgs_faults_extended.geojson")
    faults = faults_all[faults_all["LTYPE"].astype(str).str.startswith("fault")]

    fr_geom = litho[litho["PTYPE"].isin(["KJf", "KJfs", "KJfm"])].union_all()
    melange_geom = litho[litho["PTYPE"] == "KJfm"].union_all()
    um_geom = litho[litho["PTYPE"] == "um"].union_all()
    fault_geom = faults.union_all() if len(faults) else None

    fr_mask = rasterize_geom(fr_geom, transform, out_w, out_h).astype(bool)
    melange_mask = rasterize_geom(melange_geom, transform, out_w, out_h).astype(bool)
    um_mask = rasterize_geom(um_geom, transform, out_w, out_h).astype(bool)

    if fault_geom is not None:
        fault_mask = rasterize_geom(fault_geom, transform, out_w, out_h).astype(bool)
        dist_to_fault = distance_transform_edt(~fault_mask) * cell_m
    else:
        dist_to_fault = np.full((out_h, out_w), np.inf, dtype="float32")
    dist_to_um = distance_transform_edt(~um_mask) * cell_m
    dist_to_melange = distance_transform_edt(~melange_mask) * cell_m
    dist_to_franciscan = distance_transform_edt(~fr_mask) * cell_m

    print(f"grid {out_h}x{out_w}, PRIMARY cells={int(primary_mask.sum())}, "
          f"finite NAMAG={int(np.isfinite(namag).sum())}, finite hummock={int(np.isfinite(hummock).sum())}")

    # Talc contradiction term: NAMAG HIGH inside um polygons
    finite_namag = namag[np.isfinite(namag)]
    if finite_namag.size > 0:
        namag_p75 = float(np.percentile(finite_namag, 75))
        talc_penalty_mask = um_mask & np.isfinite(namag) & (namag > namag_p75)
    else:
        talc_penalty_mask = np.zeros_like(um_mask, dtype=bool)
    print(f"talc penalty cells (um & NAMAG>p75): {int(talc_penalty_mask.sum())}")

    # Per-target signatures using the new data
    targets_primary = {
        "talc": [
            ("gravity", grav, "high", 0.30),
            ("namag", namag, "low", 0.30),
            ("hummock", hummock, "high", 0.25),
            ("dist_to_fault", dist_to_fault, "near", 0.15),
        ],
        "Mn_chert": [
            ("gravity", grav, "low", 0.30),
            ("namag", namag, "low", 0.20),
            ("dist_to_melange", dist_to_melange, "near", 0.30),
            ("dist_to_franciscan", dist_to_franciscan, "near", 0.20),
        ],
        "limestone": [
            ("gravity", grav, "low", 0.30),
            ("namag", namag, "low", 0.30),
            ("dist_to_melange", dist_to_melange, "near", 0.40),
        ],
        "blueschist": [
            ("gravity", grav, "high", 0.40),
            ("dist_to_melange", dist_to_melange, "near", 0.30),
            ("dist_to_fault", dist_to_fault, "near", 0.15),
            ("slope", slope, "high", 0.15),  # blueschist tends to crop out as resistant knockers
        ],
    }
    # Same definitions for EXTENDED, but talc gets dist_to_um back since it
    # actually discriminates outside PRIMARY
    targets_extended = {
        "talc": [
            ("gravity", grav, "high", 0.25),
            ("namag", namag, "low", 0.25),
            ("dist_to_um", dist_to_um, "near", 0.25),
            ("hummock", hummock, "high", 0.15),
            ("dist_to_fault", dist_to_fault, "near", 0.10),
        ],
        "Mn_chert": targets_primary["Mn_chert"],
        "limestone": targets_primary["limestone"],
        "blueschist": targets_primary["blueschist"],
    }

    rows = []
    summary_rows = []
    for scope, mask, target_set in [
        ("primary", primary_mask, targets_primary),
        ("extended", extended_mask, targets_extended),
    ]:
        for tname, signals in target_set.items():
            penalty = talc_penalty_mask if tname == "talc" else None
            score = score_signals(signals, mask, cell_m,
                                   penalty_mask=penalty, penalty_value=0.5)
            tif = DERIVED / f"score03_{tname}_{scope}.tif"
            write_score(score, mask, out_w, out_h, transform, tif)
            tops = top_n(score, mask, transform, n=20)
            for t in tops:
                rows.append({"target": tname, "scope": scope,
                             "rank": t["rank"], "score": t["score"],
                             "lon": t["lon"], "lat": t["lat"]})
            inside = np.where(mask, score, np.nan)
            inside_finite = inside[np.isfinite(inside)]
            summary_rows.append({
                "target": tname, "scope": scope,
                "n_cells": int(inside_finite.size),
                "mean": float(inside_finite.mean()) if inside_finite.size else np.nan,
                "p90": float(np.percentile(inside_finite, 90)) if inside_finite.size else np.nan,
                "p99": float(np.percentile(inside_finite, 99)) if inside_finite.size else np.nan,
                "max": float(inside_finite.max()) if inside_finite.size else np.nan,
            })
            print(f"  {tname:12s} {scope:8s}  top1={tops[0]['score']:.4f} @ "
                  f"({tops[0]['lon']:.4f}, {tops[0]['lat']:.4f})")

    cands = pd.DataFrame(rows)
    cands.to_csv(DERIVED / "candidates03.csv", index=False)
    pd.DataFrame(summary_rows).to_csv(DERIVED / "score03_summary.csv", index=False)
    print(f"\nwrote {DERIVED/'candidates03.csv'} ({len(cands)} rows)")
    print(f"wrote {DERIVED/'score03_summary.csv'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
