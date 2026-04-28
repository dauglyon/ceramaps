"""Vector 3 — fault-zone and ultramafic-associated horizontal gradient peaks.

Hypothesis: localized maxima of the horizontal gradient magnitude (HGM) trace
contact boundaries between magnetically distinct rock bodies. Where those
contacts coincide with mapped faults and/or sheared serpentinite, they
identify hydrothermal-pathway candidates likely to host B (tourmaline), Li,
and Mg/Fe (sheared ultramafic) ceramic-flux materials.

Approach:
  - Load grad_big.xyz peaks (above-mean HGM) for the corridor.
  - For each peak, compute distance (m) to the nearest mapped fault and the
    nearest ultramafic polygon.
  - Rank by amplitude with a proximity bonus and emit a candidate shortlist.
"""
from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import box

PROJ = Path("/home/dauglyon/projects/ceramaps/01-franciscan-coastal-belt")
GRAD_BIG = PROJ / "data/raw/sim3188_database/grad_big.xyz"
LITHOLOGY = PROJ / "data/raw/cgs_lithology_corridor.geojson"
FAULTS = PROJ / "data/raw/cgs_faults_corridor.geojson"
OUT_PEAKS = PROJ / "data/derived/vector3_peaks_ranked.csv"

CORRIDOR_WGS84 = (-123.85, 38.76, -123.30, 39.30)
NAD27 = "EPSG:4267"
UTM10_NAD27 = "EPSG:26710"

# How close to a fault / serpentinite to count as "associated" (metres).
NEAR_FAULT_M = 500
NEAR_UM_M = 1500


def main() -> int:
    cols = ["lon_nad27", "lat_nad27", "hgm_amp"]
    peaks = pd.read_csv(GRAD_BIG, sep=r"\s+", header=None, names=cols, engine="python")
    print(f"loaded {len(peaks):,} HGM peaks (grad_big)")

    lon, lat = peaks["lon_nad27"], peaks["lat_nad27"]
    in_corridor = (
        (lon >= CORRIDOR_WGS84[0])
        & (lon <= CORRIDOR_WGS84[2])
        & (lat >= CORRIDOR_WGS84[1])
        & (lat <= CORRIDOR_WGS84[3])
    )
    peaks = peaks[in_corridor].reset_index(drop=True)
    print(f"  {len(peaks):,} inside the Gualala–Mendocino corridor")

    pts = gpd.GeoDataFrame(
        peaks,
        geometry=gpd.points_from_xy(peaks.lon_nad27, peaks.lat_nad27),
        crs=NAD27,
    ).to_crs(UTM10_NAD27)

    faults = gpd.read_file(FAULTS).to_crs(UTM10_NAD27)
    # Keep only "fault" lines, not contacts or water boundaries.
    fault_lines = faults[faults["LTYPE"].astype(str).str.startswith("fault")].copy()
    print(f"  {len(fault_lines)} fault polylines in corridor")

    gdf = gpd.read_file(LITHOLOGY)
    bbox = gpd.GeoSeries([box(*CORRIDOR_WGS84)], crs="EPSG:4326")
    gdf["geometry"] = gdf.geometry.intersection(bbox.union_all())
    gdf = gdf[~gdf.geometry.is_empty].to_crs(UTM10_NAD27)
    um = gdf[gdf["PTYPE"] == "um"].copy()
    franciscan = gdf[gdf["PTYPE"].isin(["KJf", "KJfs", "KJfm"])].copy()
    print(f"  {len(um)} ultramafic polygon(s); {len(franciscan)} Franciscan polygon(s)")

    fault_union = fault_lines.union_all() if len(fault_lines) else None
    um_union = um.union_all() if len(um) else None
    fr_union = franciscan.union_all() if len(franciscan) else None

    pts["dist_to_fault_m"] = (
        pts.geometry.distance(fault_union) if fault_union is not None else np.nan
    )
    pts["dist_to_um_m"] = (
        pts.geometry.distance(um_union) if um_union is not None else np.nan
    )
    pts["inside_franciscan"] = (
        pts.geometry.within(fr_union) if fr_union is not None else False
    )

    pts["near_fault"] = pts["dist_to_fault_m"] <= NEAR_FAULT_M
    pts["near_um"] = pts["dist_to_um_m"] <= NEAR_UM_M

    # Composite score: equal weight on amplitude, fault proximity, and
    # ultramafic proximity, with a small bonus for being inside a Franciscan
    # polygon (matrix host for blocks-in-matrix).
    amp = pts["hgm_amp"].to_numpy()
    amp_score = (amp - amp.min()) / (amp.max() - amp.min())
    fault_score = np.clip(1 - pts["dist_to_fault_m"] / NEAR_FAULT_M, 0, 1)
    um_score = np.clip(1 - pts["dist_to_um_m"] / NEAR_UM_M, 0, 1)
    fr_bonus = pts["inside_franciscan"].astype(float) * 0.1
    pts["score"] = (
        0.34 * amp_score + 0.33 * fault_score + 0.33 * um_score + fr_bonus
    )

    # Spatially de-duplicate: drop peaks within 500 m of an already-kept,
    # higher-scoring peak so the candidate list isn't 12 echoes of one feature.
    pts_sorted = pts.sort_values("score", ascending=False).reset_index(drop=True)
    keep = np.ones(len(pts_sorted), dtype=bool)
    coords = np.column_stack([pts_sorted.geometry.x.values, pts_sorted.geometry.y.values])
    DEDUP_M = 500
    for i in range(len(pts_sorted)):
        if not keep[i]:
            continue
        d = np.hypot(coords[:, 0] - coords[i, 0], coords[:, 1] - coords[i, 1])
        keep[(d < DEDUP_M) & (np.arange(len(pts_sorted)) > i)] = False
    pts_sorted["cluster_keep"] = keep

    out = pts_sorted.drop(columns="geometry")
    out["lon_nad27"] = out["lon_nad27"].round(5)
    out["lat_nad27"] = out["lat_nad27"].round(5)
    out["hgm_amp"] = out["hgm_amp"].round(5)
    out["dist_to_fault_m"] = out["dist_to_fault_m"].round(0)
    out["dist_to_um_m"] = out["dist_to_um_m"].round(0)
    out["score"] = out["score"].round(3)
    out.to_csv(OUT_PEAKS, index=False)
    print(f"wrote {OUT_PEAKS}  ({len(out):,} peaks)")
    print(f"  after 500 m de-dup: {keep.sum():,} distinct features")

    print("\n=== summary in corridor ===")
    print(
        f"  HGM amplitude: min={amp.min():.4f}  median={np.median(amp):.4f}  "
        f"p95={np.percentile(amp, 95):.4f}  max={amp.max():.4f}"
    )
    print(f"  near fault (<{NEAR_FAULT_M} m): {pts['near_fault'].sum():,}")
    print(f"  near ultramafic (<{NEAR_UM_M} m): {pts['near_um'].sum():,}")
    print(f"  inside Franciscan polygon: {pts['inside_franciscan'].sum():,}")
    print(
        f"  near both fault and ultramafic: "
        f"{(pts['near_fault'] & pts['near_um']).sum():,}"
    )

    print("\n=== top 15 distinct candidates (after 500 m spatial de-dup) ===")
    show = out[out["cluster_keep"]].head(15)[
        [
            "lon_nad27",
            "lat_nad27",
            "hgm_amp",
            "dist_to_fault_m",
            "dist_to_um_m",
            "near_fault",
            "near_um",
            "inside_franciscan",
            "score",
        ]
    ]
    print(show.to_string(index=False))

    print("\n=== peaks near BOTH a fault (<500 m) and ultramafic (<1500 m) ===")
    print(
        pts[(pts["near_fault"] & pts["near_um"])]
        .sort_values("hgm_amp", ascending=False)[
            ["lon_nad27", "lat_nad27", "hgm_amp", "dist_to_fault_m", "dist_to_um_m", "inside_franciscan"]
        ]
        .to_string(index=False)
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
