"""Probe whether NAMAG (national magnetic compilation, fetched in Phase 1.1)
provides actually-independent magnetic information vs. 02's SIM 3188 derived
mag_residual / mag_merged grids.

Both grids are USGS-derived. NAMAG over Northern California likely
incorporates the same flightline data as SIM 3188 sheet 1 ("merged anomaly"),
but the comparison we want to make is:
  - SIM 3188 sheet 2 ("residual anomaly") = high-pass filter of sheet 1
  - NAMAG default = arithmetic-merged unfiltered anomaly
So NAMAG should resemble SIM 3188 sheet 1 (merged), and disagree with
SIM 3188 sheet 2 (residual) at the wavelengths the residual filter removes.

If NAMAG is correlated >0.95 with mag_merged, the data is "the same data
processed differently" — we use NAMAG as a robustness check on filter
choice, not as an independent dataset.

If NAMAG is correlated <0.7 with mag_merged, NAMAG is meaningfully
independent over Mendocino — likely because the local NAMAG cell pulls
from a different flightline than SIM 3188 used.

We also sample at the specific talc-candidate cell (39.166, -123.724) and
the east-edge cluster (39.196, -123.626) to see whether the per-cell
agreement matches the regional correlation.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import rasterio
from rasterio.transform import from_bounds
from rasterio.warp import Resampling, reproject
from scipy.stats import spearmanr

PROJ02 = Path("/home/dauglyon/projects/ceramaps/02-elk-big-river")
PROJ = Path("/home/dauglyon/projects/ceramaps/03-mendocino-validation")
DERIVED = PROJ / "data/derived"

EXTENDED = (-123.85, 39.00, -123.20, 39.50)
RES_DEG = 0.0025  # match 02's 250 m grid


def make_grid(bbox):
    w, s, e, n = bbox
    out_w = int(round((e - w) / RES_DEG))
    out_h = int(round((n - s) / RES_DEG))
    return out_w, out_h, from_bounds(w, s, e, n, out_w, out_h)


def resample(src_path, out_w, out_h, transform):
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


def cell_at(arr, transform, lon, lat):
    col = int((lon - transform.c) / transform.a)
    row = int((lat - transform.f) / transform.e)
    if 0 <= row < arr.shape[0] and 0 <= col < arr.shape[1]:
        return float(arr[row, col])
    return float("nan")


def main() -> int:
    out_w, out_h, transform = make_grid(EXTENDED)
    namag = resample(DERIVED / "namag_extended.tif", out_w, out_h, transform)
    sim_merged = resample(PROJ02 / "data/derived/mag_merged_extended.tif", out_w, out_h, transform)
    sim_residual = resample(PROJ02 / "data/derived/mag_residual_extended.tif", out_w, out_h, transform)

    finite = np.isfinite(namag) & np.isfinite(sim_merged) & np.isfinite(sim_residual)
    print(f"grid {out_h}x{out_w}; finite-in-all = {finite.sum()}/{finite.size}")

    sp_merged = spearmanr(namag[finite], sim_merged[finite])
    sp_residual = spearmanr(namag[finite], sim_residual[finite])
    pe_merged = float(np.corrcoef(namag[finite], sim_merged[finite])[0, 1])
    pe_residual = float(np.corrcoef(namag[finite], sim_residual[finite])[0, 1])

    print(f"NAMAG vs SIM3188 merged   Spearman={sp_merged.statistic:.3f}  Pearson={pe_merged:.3f}")
    print(f"NAMAG vs SIM3188 residual Spearman={sp_residual.statistic:.3f}  Pearson={pe_residual:.3f}")

    # Sample at specific cells of interest
    cells = {
        "talc_primary_top": (-123.724, 39.166),
        "talc_primary_top_2": (-123.726, 39.166),
        "east_edge_cluster": (-123.626, 39.196),
        "east_edge_blueschist": (-123.621, 39.309),
        "primary_centre": (-123.74, 39.22),
        "bell_valley_um": (-123.354, 39.006),
        "mn_district": (-123.389, 39.444),
    }
    cell_rows = []
    for name, (lon, lat) in cells.items():
        n = cell_at(namag, transform, lon, lat)
        m = cell_at(sim_merged, transform, lon, lat)
        r = cell_at(sim_residual, transform, lon, lat)
        cell_rows.append({"cell": name, "lon": lon, "lat": lat,
                          "namag": n, "sim_merged": m, "sim_residual": r})
        print(f"  {name:24s} ({lon:.3f}, {lat:.3f})  "
              f"NAMAG={n:7.2f}  SIM_merged={m:7.2f}  SIM_residual={r:7.2f}")

    # Save manifest
    manifest = {
        "namag_vs_sim_merged_spearman": float(sp_merged.statistic),
        "namag_vs_sim_residual_spearman": float(sp_residual.statistic),
        "namag_vs_sim_merged_pearson": pe_merged,
        "namag_vs_sim_residual_pearson": pe_residual,
        "n_finite_cells": int(finite.sum()),
        "cell_samples": cell_rows,
    }
    out = DERIVED / "mag_independence_probe.json"
    out.write_text(json.dumps(manifest, indent=2))
    print(f"\nwrote {out}")

    # Verdict
    if abs(pe_merged) > 0.95:
        print("\nverdict: NAMAG ≈ SIM 3188 merged. Treat as filter robustness check, not independent.")
    elif abs(pe_merged) > 0.7:
        print("\nverdict: NAMAG and SIM 3188 merged are correlated. Partial independence.")
    else:
        print("\nverdict: NAMAG meaningfully independent of SIM 3188.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
