"""Phase 2.3 — Method C: anomaly-significance testing for named clusters.

For each anomaly region of interest (02's PRIMARY talc cluster, 03's
PRIMARY talc new top, the east-edge cluster, the Mn district, etc.):

  - Compute spatial coherence: do neighbouring cells co-rank highly?
    Measured as the mean rank-percentile within a 5×5 cell neighbourhood
    around the cluster centroid.
  - Compute observed mean score over the cluster footprint.
  - Compute a permutation p-value: how often does a random patch of the
    same shape/size in the same scope reach an equal or greater mean?
    n=1000 random placements.

Tests are run per (target × score-source). We use 03's score raster
because 03 is the project's deliverable; 02's raster is included for
contrast where it's substantively different (talc).

Output: data/derived/significance_tests.json
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import rasterio
from rasterio.features import rasterize
from shapely.geometry import box as shp_box

PROJ02 = Path("/home/dauglyon/projects/ceramaps/02-elk-big-river")
PROJ = Path("/home/dauglyon/projects/ceramaps/03-mendocino-validation")
DERIVED02 = PROJ02 / "data/derived"
DERIVED = PROJ / "data/derived"

PRIMARY = (-123.85, 39.13, -123.62, 39.31)
EXTENDED = (-123.85, 39.00, -123.20, 39.50)


def lonlat_to_rc(lon, lat, transform):
    col = int((lon - transform.c) / transform.a)
    row = int((lat - transform.f) / transform.e)
    return row, col


def cluster_window_indices(arr, transform, lon, lat, radius_cells=5):
    """Bounding-box window around a centroid, intersected with the finite mask."""
    r, c = lonlat_to_rc(lon, lat, transform)
    h, w = arr.shape
    r0 = max(0, r - radius_cells)
    r1 = min(h, r + radius_cells + 1)
    c0 = max(0, c - radius_cells)
    c1 = min(w, c + radius_cells + 1)
    return r0, r1, c0, c1


def percentile_rank(arr, mask):
    """For each cell return its rank-percentile within `mask` (0..1)."""
    inside = arr[mask & np.isfinite(arr)]
    if inside.size == 0:
        return np.full(arr.shape, np.nan, dtype="float32")
    sorted_vals = np.sort(inside)
    out = np.full(arr.shape, np.nan, dtype="float32")
    finite = mask & np.isfinite(arr)
    out[finite] = np.searchsorted(sorted_vals, arr[finite], side="right") / sorted_vals.size
    return out


def random_patch_pvalue(arr, mask, shape_rc, observed_mean, n=1000, rng=None):
    """Sample n random patches of shape_rc within mask; report fraction with
    mean >= observed_mean. Returns (mean_random, fraction_geq, p_value)."""
    if rng is None:
        rng = np.random.default_rng(42)
    h, w = arr.shape
    pr, pc = shape_rc
    yi, xi = np.where(mask)
    if yi.size == 0:
        return np.nan, np.nan, 1.0
    samples = []
    attempts = 0
    while len(samples) < n and attempts < n * 10:
        attempts += 1
        idx = rng.integers(0, yi.size)
        r0 = yi[idx] - pr // 2
        c0 = xi[idx] - pc // 2
        r1 = r0 + pr
        c1 = c0 + pc
        if r0 < 0 or c0 < 0 or r1 > h or c1 > w:
            continue
        patch = arr[r0:r1, c0:c1]
        if not np.isfinite(patch).any():
            continue
        samples.append(float(np.nanmean(patch)))
    if not samples:
        return np.nan, np.nan, 1.0
    samples_arr = np.array(samples)
    geq = (samples_arr >= observed_mean).sum() / samples_arr.size
    return float(samples_arr.mean()), float(geq), float(geq)


def evaluate_anomaly(label, lon, lat, score_path, scope_bbox, radius_cells=4):
    with rasterio.open(score_path) as r:
        arr = r.read(1)
        transform = r.transform
        h, w = arr.shape
    # scope mask
    smask = rasterize([(shp_box(*scope_bbox), 1)],
                      out_shape=(h, w), transform=transform,
                      all_touched=False, dtype="uint8").astype(bool)
    smask = smask & np.isfinite(arr)
    pranks = percentile_rank(arr, smask)
    r0, r1, c0, c1 = cluster_window_indices(arr, transform, lon, lat, radius_cells)
    patch = arr[r0:r1, c0:c1]
    patch_mask = smask[r0:r1, c0:c1]
    if not patch_mask.any():
        return {"label": label, "skipped": True}
    obs_mean = float(np.nanmean(patch[patch_mask]))
    obs_pct_mean = float(np.nanmean(pranks[r0:r1, c0:c1][patch_mask]))
    rand_mean, rand_geq, p = random_patch_pvalue(arr, smask, patch.shape, obs_mean, n=1000)
    return {
        "label": label,
        "score_source": score_path.name,
        "centroid": [lon, lat],
        "patch_shape_rc": list(patch.shape),
        "observed_mean": obs_mean,
        "observed_mean_percentile_in_scope": obs_pct_mean,
        "random_patch_mean": rand_mean,
        "fraction_random_geq": rand_geq,
        "p_value": p,
    }


def main() -> int:
    anomalies = [
        # (label, lon, lat, score_source, scope_bbox)
        ("02_talc_primary",          -123.7238, 39.1663, DERIVED02 / "score_talc_primary.tif",       PRIMARY),
        ("03_talc_primary_new",      -123.7438, 39.2037, DERIVED / "score03_talc_primary.tif",       PRIMARY),
        ("02_east_edge_Mn_chert",    -123.6263, 39.1963, DERIVED02 / "score_Mn_chert_primary.tif",   PRIMARY),
        ("03_east_edge_Mn_chert",    -123.6263, 39.1963, DERIVED / "score03_Mn_chert_primary.tif",   PRIMARY),
        ("02_blueschist_primary",    -123.6213, 39.3088, DERIVED02 / "score_blueschist_primary.tif", PRIMARY),
        ("03_blueschist_primary",    -123.6213, 39.3062, DERIVED / "score03_blueschist_primary.tif", PRIMARY),
        ("02_bell_valley_talc_ext",  -123.354,  39.006,  DERIVED02 / "score_talc_extended.tif",      EXTENDED),
        ("03_bell_valley_talc_ext",  -123.354,  39.006,  DERIVED / "score03_talc_extended.tif",      EXTENDED),
        ("02_Mn_district",           -123.3863, 39.4438, DERIVED02 / "score_Mn_chert_extended.tif",  EXTENDED),
        ("03_Mn_district_extension", -123.3863, 39.4913, DERIVED / "score03_Mn_chert_extended.tif",  EXTENDED),
    ]
    results = []
    for label, lon, lat, src, bbox in anomalies:
        if not src.exists():
            print(f"  skip {label}: {src} missing")
            continue
        r = evaluate_anomaly(label, lon, lat, src, bbox, radius_cells=4)
        results.append(r)
        if r.get("skipped"):
            print(f"  {label}: skipped (no finite cells in window)")
        else:
            print(f"  {label}: obs_mean={r['observed_mean']:.3f}  "
                  f"obs_pct={r['observed_mean_percentile_in_scope']:.3f}  "
                  f"rand_mean={r['random_patch_mean']:.3f}  "
                  f"p={r['p_value']:.4f}")
    out = DERIVED / "significance_tests.json"
    out.write_text(json.dumps(results, indent=2))
    print(f"\nwrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
