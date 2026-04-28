"""Phase 2 — per-cell scoring on a 250 m grid across EXTENDED.

For each ceramic target we define which signals are informative and in which
direction. Scoring is computed twice:
  - PRIMARY-internal: signals are normalised against the PRIMARY-bbox
    distribution so subtle in-PRIMARY hits aren't pushed down by the louder
    out-of-PRIMARY signals (Mn district, Anderson Valley).
  - EXTENDED: same scoring but normalised across EXTENDED. Output
    separately.

Targets considered (ceramic-relevant, non-iron-only):
  * talc       Mg-Si — sheared, *altered* serpentinite. Sig: gravity HIGH,
               residual mag LOW (talc consumes magnetite), near um polygon,
               close to fault.
  * Mn_chert   Mn — ribbon chert in mélange. Sig: gravity LOW (chert is
               light), residual mag LOW, inside KJfm or near mapped chert.
  * limestone  Ca — exotic blocks in mélange. Sig: gravity LOW, residual
               mag LOW, inside KJfm.
  * blueschist Na — high-P blocks in mélange. Sig: gravity HIGH (dense
               schist), residual mag MODERATE (slight magnetic), inside KJfm.
  * Cu         Cu — surficial weathering haloes / sulphide veins. Sig: not
               directly geophysical here, but enriched in fault zones cutting
               Franciscan; we use distance_to_fault as proxy.

Output:
  data/derived/score_<target>_primary.tif
  data/derived/score_<target>_extended.tif
  data/derived/candidates_primary.csv  (top cells per target inside PRIMARY)
  data/derived/candidates_extended.csv (top cells per target across EXTENDED)
"""
from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.transform import from_bounds
from rasterio.warp import Resampling, reproject
from scipy.ndimage import distance_transform_edt
from shapely.geometry import box as shp_box

PROJ = Path("/home/dauglyon/projects/ceramaps/02-elk-big-river")
DERIVED = PROJ / "data/derived"

PRIMARY = (-123.85, 39.13, -123.62, 39.31)
EXTENDED = (-123.85, 39.00, -123.20, 39.50)
RES_DEG = 0.0025  # ~280 m at this latitude


def make_grid(bbox):
    w, s, e, n = bbox
    out_w = int(round((e - w) / RES_DEG))
    out_h = int(round((n - s) / RES_DEG))
    transform = from_bounds(w, s, e, n, out_w, out_h)
    return out_w, out_h, transform


def resample_to(src_path: Path, out_w: int, out_h: int, transform) -> np.ndarray:
    with rasterio.open(src_path) as src:
        dst = np.full((out_h, out_w), np.nan, dtype="float32")
        reproject(
            source=rasterio.band(src, 1),
            destination=dst,
            src_transform=src.transform,
            src_crs=src.crs,
            src_nodata=src.nodata,
            dst_transform=transform,
            dst_crs="EPSG:4326",
            dst_nodata=np.nan,
            resampling=Resampling.bilinear,
        )
    return dst


def rasterize_geom(geom, transform, out_w, out_h, all_touched=True) -> np.ndarray:
    from rasterio.features import rasterize

    if geom.is_empty:
        return np.zeros((out_h, out_w), dtype="uint8")
    return rasterize(
        [(geom, 1)],
        out_shape=(out_h, out_w),
        transform=transform,
        all_touched=all_touched,
        dtype="uint8",
    )


def percentile_norm(a: np.ndarray, mask: np.ndarray, low_pct=10, high_pct=90) -> np.ndarray:
    """Linear-stretch to [0, 1] using percentiles inside `mask`. Outside-mask
    cells are still scored (for cross-bbox comparison) but the stretch is
    pinned to the mask distribution.
    """
    inside = a[mask & np.isfinite(a)]
    if inside.size < 5:
        return np.zeros_like(a, dtype="float32")
    lo, hi = np.percentile(inside, [low_pct, high_pct])
    if hi <= lo:
        return np.zeros_like(a, dtype="float32")
    return np.clip((a - lo) / (hi - lo), 0, 1).astype("float32")


def main() -> int:
    out_w, out_h, transform = make_grid(EXTENDED)

    # Resample raster signals to the working grid
    grav = resample_to(DERIVED / "gravity_isostatic.tif", out_w, out_h, transform)
    mag_res = resample_to(DERIVED / "mag_residual_extended.tif", out_w, out_h, transform)
    mag_mer = resample_to(DERIVED / "mag_merged_extended.tif", out_w, out_h, transform)

    # PRIMARY mask (cells whose centre lies inside PRIMARY)
    primary_geom = shp_box(*PRIMARY)
    primary_mask = rasterize_geom(primary_geom, transform, out_w, out_h).astype(bool)
    extended_mask = np.ones_like(primary_mask, dtype=bool)
    print(
        f"grid {out_h}×{out_w}  PRIMARY cells={primary_mask.sum()}  "
        f"EXTENDED cells={extended_mask.sum()}"
    )

    # Vector layers
    litho = gpd.read_file(PROJ / "data/raw/cgs_lithology_extended.geojson")
    faults_all = gpd.read_file(PROJ / "data/raw/cgs_faults_extended.geojson")
    faults = faults_all[faults_all["LTYPE"].astype(str).str.startswith("fault")]

    fr_geom = litho[litho["PTYPE"].isin(["KJf", "KJfs", "KJfm"])].union_all()
    melange_geom = litho[litho["PTYPE"] == "KJfm"].union_all()
    um_geom = litho[litho["PTYPE"] == "um"].union_all()
    fault_geom = faults.union_all() if len(faults) else None

    fr_mask = rasterize_geom(fr_geom, transform, out_w, out_h).astype(bool)
    melange_mask = rasterize_geom(melange_geom, transform, out_w, out_h).astype(bool)
    um_mask = rasterize_geom(um_geom, transform, out_w, out_h).astype(bool)

    # Distance transforms (in cells; convert to km using cell size in m)
    cell_m = RES_DEG * 111000  # ~280 m
    dist_to_fault = (
        distance_transform_edt(~rasterize_geom(fault_geom, transform, out_w, out_h).astype(bool)) * cell_m
        if fault_geom is not None
        else np.full((out_h, out_w), np.inf, dtype="float32")
    )
    dist_to_um = distance_transform_edt(~um_mask) * cell_m
    dist_to_melange = distance_transform_edt(~melange_mask) * cell_m
    dist_to_franciscan = distance_transform_edt(~fr_mask) * cell_m

    # ----- per-target signature scoring -----
    targets = {
        # name : list of (signal_array, direction, weight)
        # direction: "high" -> use raw-normalised; "low" -> use 1 - normalised
        "talc": [
            ("gravity", grav, "high", 0.30),
            ("mag_residual", mag_res, "low", 0.30),
            ("dist_to_um", dist_to_um, "near", 0.30),
            ("dist_to_fault", dist_to_fault, "near", 0.10),
        ],
        "Mn_chert": [
            ("gravity", grav, "low", 0.30),
            ("mag_residual", mag_res, "low", 0.20),
            ("dist_to_melange", dist_to_melange, "near", 0.30),
            ("dist_to_franciscan", dist_to_franciscan, "near", 0.20),
        ],
        "limestone": [
            ("gravity", grav, "low", 0.30),
            ("mag_residual", mag_res, "low", 0.30),
            ("dist_to_melange", dist_to_melange, "near", 0.40),
        ],
        "blueschist": [
            ("gravity", grav, "high", 0.40),
            ("dist_to_melange", dist_to_melange, "near", 0.40),
            ("dist_to_fault", dist_to_fault, "near", 0.20),
        ],
        "Cu_fault_hosted": [
            ("dist_to_fault", dist_to_fault, "near", 0.50),
            ("dist_to_franciscan", dist_to_franciscan, "near", 0.30),
            ("mag_merged", mag_mer, "high", 0.20),  # Cu often in mafic / serp-associated
        ],
    }

    results_summary = []
    for tname, signals in targets.items():
        for scope, mask in [("primary", primary_mask), ("extended", extended_mask)]:
            score = np.zeros((out_h, out_w), dtype="float32")
            ok = np.ones((out_h, out_w), dtype=bool)
            for label, arr, direction, weight in signals:
                if direction in ("high", "low"):
                    norm = percentile_norm(arr, mask)
                    if direction == "low":
                        # invert; preserve NaN as 0
                        norm = np.where(np.isfinite(arr), 1 - norm, 0)
                    s = norm
                else:
                    # "near" — distance arrays. Normalise by mask-distribution distance.
                    inside = arr[mask & np.isfinite(arr)]
                    if inside.size > 0:
                        far = np.percentile(inside, 90)
                        s = np.clip(1 - arr / max(far, cell_m), 0, 1).astype("float32")
                    else:
                        s = np.zeros_like(arr)
                score += weight * s
                ok &= np.isfinite(arr) | (direction == "near")

            # Mask everything outside the bbox of interest to NaN for output
            out_arr = np.where(mask, score, np.nan).astype("float32")
            tif = DERIVED / f"score_{tname}_{scope}.tif"
            with rasterio.open(
                tif,
                "w",
                driver="GTiff",
                height=out_h,
                width=out_w,
                count=1,
                dtype="float32",
                crs="EPSG:4326",
                transform=transform,
                nodata=np.nan,
                compress="deflate",
                predictor=3,
                tiled=False,
            ) as dst:
                dst.write(out_arr, 1)
            inside_scores = out_arr[mask & np.isfinite(out_arr)]
            if inside_scores.size:
                results_summary.append(
                    {
                        "target": tname,
                        "scope": scope,
                        "n_cells": int(inside_scores.size),
                        "mean": float(inside_scores.mean()),
                        "p90": float(np.percentile(inside_scores, 90)),
                        "p99": float(np.percentile(inside_scores, 99)),
                        "max": float(inside_scores.max()),
                    }
                )

    summary = pd.DataFrame(results_summary)
    summary.to_csv(DERIVED / "score_summary.csv", index=False)
    print("\n=== score summary ===")
    print(summary.to_string(index=False, float_format=lambda v: f"{v:.3f}"))

    # Top-cell candidates per target × scope
    rows = []
    for tname in targets:
        for scope, mask in [("primary", primary_mask), ("extended", extended_mask)]:
            with rasterio.open(DERIVED / f"score_{tname}_{scope}.tif") as r:
                arr = r.read(1)
            flat_idx = np.argsort(np.where(np.isfinite(arr), -arr, np.inf), axis=None)[:20]
            for k, idx in enumerate(flat_idx):
                row, col = np.unravel_index(idx, arr.shape)
                if not np.isfinite(arr[row, col]):
                    continue
                lon = transform.c + (col + 0.5) * transform.a
                lat = transform.f + (row + 0.5) * transform.e
                rows.append(
                    {
                        "target": tname,
                        "scope": scope,
                        "rank": k + 1,
                        "score": float(arr[row, col]),
                        "lon": round(lon, 5),
                        "lat": round(lat, 5),
                    }
                )

    cands = pd.DataFrame(rows)
    cands.to_csv(DERIVED / "candidates.csv", index=False)
    print(f"\nwrote {DERIVED/'candidates.csv'} ({len(cands)} rows)")

    # Print top 5 per target × scope
    for (target, scope), grp in cands.groupby(["target", "scope"]):
        print(f"\n--- top 5: {target} ({scope}) ---")
        print(grp.head(5).to_string(index=False, float_format=lambda v: f"{v:.4f}"))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
