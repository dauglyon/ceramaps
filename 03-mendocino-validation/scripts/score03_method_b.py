"""Phase 2.2 — Method B: unsupervised PCA + k-means over data layers.

The point: 02 and 03 Method A both impose author-defined per-target
signatures. Unsupervised clustering doesn't. If clustering surfaces the
same regions of EXTENDED that the per-target scoring does, the
signatures are tracking real population structure. If not, the
signatures may be projecting patterns onto noise.

Stack 9 input signals, standardise, PCA → 4 components (cumulatively
~80% of variance), k-means with k=8 clusters. Output a cluster-label
raster on the same 250 m grid as 02/03 score rasters. Identify which
clusters spatially overlap mapped Franciscan, um, mélange polygons —
those are the "geologically interesting" clusters.

Output:
  data/derived/clusters_extended.tif       (uint8, cluster labels 0..7)
  data/derived/cluster_assignments.json    cluster characterisation

Notes on signals:
  - mag_residual (02 SIM 3188) is INCLUDED here so the clustering uses
    the full data we have, including 02's mag input. This makes
    Method B comparable to BOTH 02 and 03.
"""
from __future__ import annotations

import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.features import rasterize
from rasterio.transform import from_bounds
from rasterio.warp import Resampling, reproject
from scipy.ndimage import distance_transform_edt
from shapely.geometry import box as shp_box
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler

PROJ02 = Path("/home/dauglyon/projects/ceramaps/02-elk-big-river")
PROJ = Path("/home/dauglyon/projects/ceramaps/03-mendocino-validation")
DERIVED = PROJ / "data/derived"

PRIMARY = (-123.85, 39.13, -123.62, 39.31)
EXTENDED = (-123.85, 39.00, -123.20, 39.50)
RES_DEG = 0.0025
N_CLUSTERS = 8
N_PCA = 4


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


def rasterize_geom(geom, transform, out_w, out_h, all_touched=True):
    if geom is None or geom.is_empty:
        return np.zeros((out_h, out_w), dtype="uint8")
    return rasterize([(geom, 1)], out_shape=(out_h, out_w),
                     transform=transform, all_touched=all_touched, dtype="uint8")


def main() -> int:
    out_w, out_h, transform = make_grid(EXTENDED)
    cell_m = RES_DEG * 111000

    print("Resampling signals…")
    grav = resample(PROJ02 / "data/derived/gravity_isostatic.tif", out_w, out_h, transform)
    namag = resample(DERIVED / "namag_extended.tif", out_w, out_h, transform)
    sim_res = resample(PROJ02 / "data/derived/mag_residual_extended.tif", out_w, out_h, transform)
    slope = resample(DERIVED / "dem_slope.tif", out_w, out_h, transform)
    hummock = resample(DERIVED / "dem_hummock.tif", out_w, out_h, transform)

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
        fmask = rasterize_geom(fault_geom, transform, out_w, out_h).astype(bool)
        dist_to_fault = distance_transform_edt(~fmask) * cell_m
    else:
        dist_to_fault = np.full((out_h, out_w), np.inf, dtype="float32")
    dist_to_um = distance_transform_edt(~um_mask) * cell_m
    dist_to_melange = distance_transform_edt(~melange_mask) * cell_m
    dist_to_franciscan = distance_transform_edt(~fr_mask) * cell_m

    # Stack signals; replace inf with large finite value, NaN with feature mean
    feature_names = ["gravity", "namag", "sim_residual", "slope", "hummock",
                     "dist_to_um", "dist_to_melange", "dist_to_franciscan", "dist_to_fault"]
    stack = np.stack([grav, namag, sim_res, slope, hummock,
                       dist_to_um, dist_to_melange, dist_to_franciscan, dist_to_fault], axis=-1)
    stack = np.where(np.isfinite(stack), stack, np.nan).astype("float32")
    finite_any = np.isfinite(stack).all(axis=-1)
    print(f"finite-in-all-signals: {int(finite_any.sum())}/{finite_any.size}")

    flat = stack.reshape(-1, stack.shape[-1])
    finite_rows = np.isfinite(flat).all(axis=1)
    X = flat[finite_rows]

    print(f"PCA + k-means on {X.shape[0]} rows × {X.shape[1]} features")
    scaler = StandardScaler()
    Xs = scaler.fit_transform(X)
    pca = PCA(n_components=N_PCA, random_state=0)
    Xp = pca.fit_transform(Xs)
    print(f"  PCA explained variance: {pca.explained_variance_ratio_}  "
          f"cumulative={pca.explained_variance_ratio_.sum():.3f}")

    km = KMeans(n_clusters=N_CLUSTERS, n_init=10, random_state=0)
    labels = km.fit_predict(Xp)

    out_labels = np.full(out_h * out_w, 255, dtype="uint8")
    out_labels[finite_rows] = labels.astype("uint8")
    out_labels = out_labels.reshape(out_h, out_w)

    profile = {
        "driver": "GTiff", "height": out_h, "width": out_w,
        "count": 1, "dtype": "uint8", "crs": "EPSG:4326",
        "transform": transform, "nodata": 255,
        "compress": "deflate", "tiled": False,
    }
    with rasterio.open(DERIVED / "clusters_extended.tif", "w", **profile) as dst:
        dst.write(out_labels, 1)

    # Characterise each cluster
    print("\nCluster characterisation (geological / spatial):")
    cluster_summary = []
    primary_mask = rasterize_geom(shp_box(*PRIMARY), transform, out_w, out_h).astype(bool)
    for c in range(N_CLUSTERS):
        cmask = (out_labels == c)
        n = int(cmask.sum())
        if n == 0:
            continue
        n_in_primary = int((cmask & primary_mask).sum())
        n_in_franciscan = int((cmask & fr_mask).sum())
        n_in_um = int((cmask & um_mask).sum())
        n_in_melange = int((cmask & melange_mask).sum())
        # Mean of input signals for this cluster (in original units; X already raw)
        cluster_X = X[labels == c]
        means_descaled = cluster_X.mean(axis=0) if cluster_X.size else np.full(len(feature_names), np.nan)
        info = {
            "cluster": c,
            "n_cells": n,
            "frac_extended": n / int(finite_any.sum()),
            "n_in_primary": n_in_primary,
            "n_in_franciscan": n_in_franciscan,
            "n_in_um": n_in_um,
            "n_in_melange": n_in_melange,
            "feature_means": dict(zip(feature_names, [float(v) for v in means_descaled])),
        }
        cluster_summary.append(info)
        print(f"  cluster {c}: n={n}  in_PRIMARY={n_in_primary}  in_franciscan={n_in_franciscan}  "
              f"in_um={n_in_um}  in_melange={n_in_melange}")
        print(f"    means: gravity={info['feature_means']['gravity']:7.2f}  "
              f"NAMAG={info['feature_means']['namag']:6.2f}  "
              f"slope={info['feature_means']['slope']:5.2f}  "
              f"hummock={info['feature_means']['hummock']:5.2f}")

    # Sample each candidate cell's cluster label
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

    def cell_at(arr, lon, lat):
        col = int((lon - transform.c) / transform.a)
        row = int((lat - transform.f) / transform.e)
        if 0 <= row < arr.shape[0] and 0 <= col < arr.shape[1]:
            return int(arr[row, col])
        return None

    sample_clusters = {name: cell_at(out_labels, lon, lat)
                        for name, (lon, lat) in candidates.items()}
    print("\nCandidate cluster assignments:")
    for name, c in sample_clusters.items():
        print(f"  {name:34s} cluster={c}")

    manifest = {
        "n_clusters": N_CLUSTERS,
        "n_pca_components": N_PCA,
        "feature_names": feature_names,
        "explained_variance_ratio": [float(v) for v in pca.explained_variance_ratio_],
        "cluster_summary": cluster_summary,
        "candidate_clusters": sample_clusters,
    }
    (DERIVED / "clusters_manifest.json").write_text(json.dumps(manifest, indent=2))
    print(f"\nwrote {DERIVED/'clusters_extended.tif'} and {DERIVED/'clusters_manifest.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
