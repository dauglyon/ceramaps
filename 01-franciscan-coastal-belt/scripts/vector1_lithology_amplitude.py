"""Vector 1 — broad-wavelength magnetic amplitude per surface lithology.

Hypothesis: within the Franciscan Coastal Belt, polygons mapped as graywacke
(KJfs) and undivided Franciscan (KJf) host elevated mag amplitude where they
contain a high fraction of andesitic detritus, which tracks magnetite/ilmenite
(Fe/Ti) content. Mélange (KJfm) is interpretively similar but with more
heterogeneity from blocks-in-matrix.

Approach:
  - Load the merged aeromagnetic anomaly grid (sheet1b — broad wavelength).
  - Load the corridor lithology, reproject to the grid CRS (NAD27 UTM10N).
  - For each polygon, sample the raster, compute amplitude statistics.
  - Aggregate per PTYPE; rank polygons by abs-mean and 95th-percentile.
"""
from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.mask import mask as rio_mask
from shapely.geometry import box, mapping

PROJ = Path("/home/dauglyon/projects/ceramaps/01-franciscan-coastal-belt")
RASTER = PROJ / "data/derived/sheet1b_utm.tif"
RESIDUAL = PROJ / "data/derived/sheet2_utm.tif"
LITHOLOGY = PROJ / "data/raw/cgs_lithology_corridor.geojson"
OUT_POLY = PROJ / "data/derived/vector1_per_polygon.csv"
OUT_PTYPE = PROJ / "data/derived/vector1_per_ptype.csv"

# Corridor envelope (WGS84 lon/lat) — same as used for the FeatureServer query.
CORRIDOR_WGS84 = (-123.85, 38.76, -123.30, 39.30)


def stats(arr: np.ndarray) -> dict:
    a = arr[np.isfinite(arr)]
    if a.size == 0:
        return {
            "n": 0,
            "mean": np.nan,
            "abs_mean": np.nan,
            "std": np.nan,
            "min": np.nan,
            "p10": np.nan,
            "p50": np.nan,
            "p90": np.nan,
            "p95": np.nan,
            "max": np.nan,
            "max_abs": np.nan,
        }
    return {
        "n": int(a.size),
        "mean": float(a.mean()),
        "abs_mean": float(np.abs(a).mean()),
        "std": float(a.std()),
        "min": float(a.min()),
        "p10": float(np.percentile(a, 10)),
        "p50": float(np.percentile(a, 50)),
        "p90": float(np.percentile(a, 90)),
        "p95": float(np.percentile(a, 95)),
        "max": float(a.max()),
        "max_abs": float(np.abs(a).max()),
    }


def main() -> int:
    gdf = gpd.read_file(LITHOLOGY)
    # Clip lithology polygons to the corridor envelope BEFORE projecting, so
    # stats are confined to our bbox even when an underlying polygon (e.g. the
    # regional KJf body) extends across multiple counties.
    bbox = gpd.GeoSeries([box(*CORRIDOR_WGS84)], crs="EPSG:4326")
    gdf["geometry"] = gdf.geometry.intersection(bbox.union_all())
    gdf = gdf[~gdf.geometry.is_empty].copy()
    gdf = gdf.to_crs("EPSG:26710")
    # Drop the giant offshore "water" polygon — irrelevant for ceramic sourcing.
    gdf = gdf[gdf["PTYPE"] != "water"].reset_index(drop=True)
    print(f"loaded {len(gdf)} polygons in CRS {gdf.crs} after corridor clip")

    rows = []
    for raster_path, label in [(RASTER, "merged"), (RESIDUAL, "residual")]:
        with rasterio.open(raster_path) as src:
            for _, row in gdf.iterrows():
                geom = [mapping(row.geometry)]
                try:
                    out, _ = rio_mask(src, geom, crop=True, nodata=np.nan, filled=True)
                except ValueError:
                    # polygon entirely outside raster — record empty stats
                    s = stats(np.array([], dtype=np.float32))
                else:
                    s = stats(out[0])
                rows.append(
                    {
                        "OBJECTID": row["OBJECTID"],
                        "PTYPE": row["PTYPE"],
                        "GENERAL_LITHOLOGY": row["GENERAL_LITHOLOGY"],
                        "AGE": row["AGE"],
                        "area_km2": row.geometry.area / 1e6,
                        "grid": label,
                        **s,
                    }
                )

    df = pd.DataFrame(rows)
    df.to_csv(OUT_POLY, index=False)
    print(f"wrote {OUT_POLY}  ({len(df)} rows)")

    # Per-PTYPE aggregate: area-weighted mean of polygon-level abs_mean and p95
    agg_rows = []
    for (ptype, grid), sub in df.groupby(["PTYPE", "grid"]):
        sub = sub[sub["n"] > 0]
        if sub.empty:
            continue
        w = sub["area_km2"].to_numpy()
        agg_rows.append(
            {
                "PTYPE": ptype,
                "grid": grid,
                "n_polys": len(sub),
                "total_area_km2": float(w.sum()),
                "total_cells": int(sub["n"].sum()),
                "weighted_abs_mean": float(np.average(sub["abs_mean"], weights=w)),
                "weighted_p95": float(np.average(sub["p95"], weights=w)),
                "weighted_max_abs": float(np.average(sub["max_abs"], weights=w)),
                "median_abs_mean": float(sub["abs_mean"].median()),
                "max_polygon_abs_mean": float(sub["abs_mean"].max()),
                "max_polygon_p95": float(sub["p95"].max()),
            }
        )
    pdf = pd.DataFrame(agg_rows)
    pdf.to_csv(OUT_PTYPE, index=False)
    print(f"wrote {OUT_PTYPE}  ({len(pdf)} rows)")

    # Print headline tables
    pd.set_option("display.width", 160)
    pd.set_option("display.max_columns", 20)

    print("\n=== per-PTYPE, merged anomaly grid (Vector 1 signal) ===")
    show = pdf[pdf["grid"] == "merged"].sort_values("weighted_abs_mean", ascending=False)
    print(show.to_string(index=False, float_format=lambda v: f"{v:.2f}"))

    print("\n=== per-PTYPE, residual anomaly grid (short-λ blocks signal) ===")
    show = pdf[pdf["grid"] == "residual"].sort_values("weighted_abs_mean", ascending=False)
    print(show.to_string(index=False, float_format=lambda v: f"{v:.2f}"))

    print("\n=== top 10 polygons by abs_mean (merged grid) ===")
    top = (
        df[(df["grid"] == "merged") & (df["n"] > 0)]
        .sort_values("abs_mean", ascending=False)
        .head(10)
        [["OBJECTID", "PTYPE", "GENERAL_LITHOLOGY", "area_km2", "n", "abs_mean", "p95", "max_abs"]]
    )
    print(top.to_string(index=False, float_format=lambda v: f"{v:.2f}"))

    print("\n=== top 10 Franciscan polygons by abs_mean (merged grid) ===")
    franciscan = (
        df[(df["grid"] == "merged") & (df["n"] > 0) & (df["PTYPE"].isin(["KJf", "KJfs", "KJfm"]))]
        .sort_values("abs_mean", ascending=False)
        [["OBJECTID", "PTYPE", "GENERAL_LITHOLOGY", "area_km2", "n", "abs_mean", "p95", "max_abs"]]
    )
    print(franciscan.to_string(index=False, float_format=lambda v: f"{v:.2f}"))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
