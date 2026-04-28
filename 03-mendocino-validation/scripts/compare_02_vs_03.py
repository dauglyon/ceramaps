"""Phase 3 — pixel-wise compare 02 vs 03 score rasters and assign per-candidate
verdicts.

Outputs:
  data/derived/diff_<target>_<scope>.tif       (03 - 02), where both finite
  data/derived/score_correlation.csv           Spearman/Pearson summary
  data/derived/comparison_table.csv            verdict per (02 + 03 union) candidate
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from scipy.stats import spearmanr

PROJ02 = Path("/home/dauglyon/projects/ceramaps/02-elk-big-river")
PROJ = Path("/home/dauglyon/projects/ceramaps/03-mendocino-validation")
DERIVED02 = PROJ02 / "data/derived"
DERIVED = PROJ / "data/derived"

TARGETS = ["talc", "Mn_chert", "limestone", "blueschist"]
SCOPES = ["primary", "extended"]


def percentile_of(value, arr):
    finite = arr[np.isfinite(arr)]
    if finite.size == 0 or not np.isfinite(value):
        return float("nan")
    return float((finite <= value).mean() * 100)


def cell_at(arr, transform, lon, lat):
    col = int((lon - transform.c) / transform.a)
    row = int((lat - transform.f) / transform.e)
    if 0 <= row < arr.shape[0] and 0 <= col < arr.shape[1]:
        return float(arr[row, col]), row, col
    return float("nan"), row, col


def main() -> int:
    correl_rows = []
    verdict_rows = []

    for target in TARGETS:
        for scope in SCOPES:
            p02 = DERIVED02 / f"score_{target}_{scope}.tif"
            p03 = DERIVED / f"score03_{target}_{scope}.tif"
            if not p02.exists() or not p03.exists():
                print(f"  {target} {scope}: missing rasters, skip")
                continue

            with rasterio.open(p02) as r02:
                a02 = r02.read(1)
                t02 = r02.transform
                shape02 = a02.shape
            with rasterio.open(p03) as r03:
                a03 = r03.read(1)
                t03 = r03.transform
                shape03 = a03.shape

            assert shape02 == shape03 and t02 == t03, \
                f"grid mismatch for {target} {scope}: {shape02} vs {shape03}"

            both_finite = np.isfinite(a02) & np.isfinite(a03)
            if both_finite.sum() < 5:
                print(f"  {target} {scope}: <5 cells comparable; skip")
                continue

            sp = spearmanr(a02[both_finite], a03[both_finite])
            pe = float(np.corrcoef(a02[both_finite], a03[both_finite])[0, 1])
            mad = float(np.mean(np.abs(a02[both_finite] - a03[both_finite])))
            correl_rows.append({
                "target": target, "scope": scope,
                "n_cells": int(both_finite.sum()),
                "spearman": float(sp.statistic),
                "pearson": pe,
                "mean_abs_diff": mad,
            })
            print(f"  {target:12s} {scope:8s}  Spearman={sp.statistic:+.3f}  "
                  f"Pearson={pe:+.3f}  MAD={mad:.3f}  n={int(both_finite.sum())}")

            # Difference raster
            diff = np.where(both_finite, a03 - a02, np.nan).astype("float32")
            diff_path = DERIVED / f"diff_{target}_{scope}.tif"
            profile = {
                "driver": "GTiff",
                "height": shape02[0], "width": shape02[1],
                "count": 1, "dtype": "float32",
                "crs": "EPSG:4326", "transform": t02,
                "nodata": np.nan, "compress": "deflate",
                "predictor": 3, "tiled": False,
            }
            with rasterio.open(diff_path, "w", **profile) as dst:
                dst.write(diff, 1)

            # Per-candidate comparison: load 02 and 03 candidate lists, take top-5 each
            cands02 = pd.read_csv(DERIVED02 / "candidates.csv")
            cands03 = pd.read_csv(DERIVED / "candidates03.csv")
            sub02 = cands02[(cands02.target == target) & (cands02.scope == scope)].head(10)
            sub03 = cands03[(cands03.target == target) & (cands03.scope == scope)].head(10)

            # 03 top-10 cell set for "is 02's cell in 03's top-10?" test
            cells03_top10 = {(round(r.lon, 4), round(r.lat, 4)) for _, r in sub03.iterrows()}
            cells02_top10 = {(round(r.lon, 4), round(r.lat, 4)) for _, r in sub02.iterrows()}

            # 03 percentile threshold inside the scope
            def percentile_of_scope(v):
                return percentile_of(v, a03)

            # Verdict for each 02 top-5 candidate
            for _, row in sub02.head(5).iterrows():
                lon, lat = row["lon"], row["lat"]
                v03, _, _ = cell_at(a03, t03, lon, lat)
                pct03 = percentile_of_scope(v03)
                in_03_top10 = (round(lon, 4), round(lat, 4)) in cells03_top10
                if not np.isfinite(v03):
                    verdict = "no_03_data"
                elif pct03 >= 90 and in_03_top10:
                    verdict = "confirmed_strong"
                elif pct03 >= 80:
                    verdict = "confirmed"
                elif pct03 >= 50:
                    verdict = "weakened"
                else:
                    verdict = "killed"
                verdict_rows.append({
                    "source": "02", "target": target, "scope": scope,
                    "rank_in_source": int(row["rank"]), "lon": lon, "lat": lat,
                    "score_02": float(row["score"]),
                    "score_03": float(v03) if np.isfinite(v03) else None,
                    "score_03_percentile": pct03,
                    "in_03_top10": in_03_top10,
                    "verdict": verdict,
                })

            # New candidates from 03 not in 02's top-10
            for _, row in sub03.head(5).iterrows():
                lon, lat = row["lon"], row["lat"]
                if (round(lon, 4), round(lat, 4)) in cells02_top10:
                    continue  # already covered above as 02 candidate
                v02, _, _ = cell_at(a02, t02, lon, lat)
                pct02 = percentile_of(v02, a02)
                verdict_rows.append({
                    "source": "03_new", "target": target, "scope": scope,
                    "rank_in_source": int(row["rank"]), "lon": lon, "lat": lat,
                    "score_02": float(v02) if np.isfinite(v02) else None,
                    "score_02_percentile": pct02,
                    "score_03": float(row["score"]),
                    "in_02_top10": False,
                    "verdict": "new_03_candidate",
                })

    pd.DataFrame(correl_rows).to_csv(DERIVED / "score_correlation.csv", index=False)
    pd.DataFrame(verdict_rows).to_csv(DERIVED / "comparison_table.csv", index=False)
    print(f"\nwrote {DERIVED/'score_correlation.csv'} ({len(correl_rows)} rows)")
    print(f"wrote {DERIVED/'comparison_table.csv'} ({len(verdict_rows)} rows)")

    # Print human-readable verdict summary
    print("\n=== verdict summary ===")
    df = pd.DataFrame(verdict_rows)
    if not df.empty:
        for (target, scope), grp in df[df.source == "02"].groupby(["target", "scope"]):
            print(f"\n--- 02 candidates: {target} ({scope}) ---")
            print(grp[["rank_in_source", "lon", "lat", "score_02", "score_03",
                      "score_03_percentile", "in_03_top10", "verdict"]].to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
