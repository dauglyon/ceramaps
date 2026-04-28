"""Phase 4.1 + 4.3 — robustness tests on 03 Method A.

Phase 4.1: Latin-hypercube weight perturbation, n=50 perturbations per
target. For each, recompute Method A scoring inside PRIMARY and EXTENDED
and check whether each baseline 03 candidate stays in the perturbed
top-10. Report per-candidate stability fraction.

Phase 4.3: leave-one-out on the input signals. Drop NAMAG, drop
hummock, drop slope, drop gravity (each in turn) and check which
candidates collapse — single-source-dependent ones are flagged.

Output: data/derived/robustness_weights.csv,
        data/derived/robustness_loo.csv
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
RES_DEG = 0.0025
N_PERTURB = 50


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


def score_signals(signals, mask, cell_m, weights=None, penalty_mask=None, penalty_value=0.0):
    out_h, out_w = mask.shape
    score = np.zeros((out_h, out_w), dtype="float32")
    for i, (_, arr, direction, base_w) in enumerate(signals):
        w = weights[i] if weights is not None else base_w
        if direction in ("high", "low"):
            norm = percentile_norm(arr, mask)
            if direction == "low":
                norm = np.where(np.isfinite(arr), 1 - norm, 0).astype("float32")
            s = norm
        else:
            s = near_norm(arr, mask, cell_m)
        score += w * s
    if penalty_mask is not None and penalty_value:
        score = score - penalty_value * penalty_mask.astype("float32")
    return score


def top_n_cells(score, mask, transform, n=10):
    arr = np.where(mask & np.isfinite(score), score, -np.inf)
    flat_idx = np.argsort(-arr, axis=None)[:n]
    out = []
    for idx in flat_idx:
        row, col = np.unravel_index(idx, arr.shape)
        if not np.isfinite(arr[row, col]):
            continue
        lon = transform.c + (col + 0.5) * transform.a
        lat = transform.f + (row + 0.5) * transform.e
        out.append((round(lon, 4), round(lat, 4)))
    return out


def main() -> int:
    out_w, out_h, transform = make_grid(EXTENDED)
    cell_m = RES_DEG * 111000

    grav = resample(PROJ02 / "data/derived/gravity_isostatic.tif", out_w, out_h, transform)
    namag = resample(DERIVED / "namag_extended.tif", out_w, out_h, transform)
    slope = resample(DERIVED / "dem_slope.tif", out_w, out_h, transform)
    hummock = resample(DERIVED / "dem_hummock.tif", out_w, out_h, transform)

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

    finite_namag = namag[np.isfinite(namag)]
    namag_p75 = float(np.percentile(finite_namag, 75)) if finite_namag.size else 0.0
    talc_penalty_mask = um_mask & np.isfinite(namag) & (namag > namag_p75)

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
            ("slope", slope, "high", 0.15),
        ],
    }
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

    # Baseline tops to track stability of
    baseline_tops_primary = {}
    baseline_tops_extended = {}
    for name, sigs in targets_primary.items():
        s = score_signals(sigs, primary_mask, cell_m,
                           penalty_mask=talc_penalty_mask if name == "talc" else None,
                           penalty_value=0.5)
        baseline_tops_primary[name] = top_n_cells(s, primary_mask, transform, n=5)
    for name, sigs in targets_extended.items():
        s = score_signals(sigs, extended_mask, cell_m,
                           penalty_mask=talc_penalty_mask if name == "talc" else None,
                           penalty_value=0.5)
        baseline_tops_extended[name] = top_n_cells(s, extended_mask, transform, n=5)

    # ---- Phase 4.1: Latin Hypercube weight perturbation ----
    rng = np.random.default_rng(0)
    perturb_rows = []
    for target_set, scope, mask, base_tops in [
        (targets_primary,  "primary",  primary_mask, baseline_tops_primary),
        (targets_extended, "extended", extended_mask, baseline_tops_extended),
    ]:
        for tname, sigs in target_set.items():
            n = len(sigs)
            base_top1 = base_tops[tname][0] if base_tops[tname] else None
            base_top5 = set(base_tops[tname])
            stays_top1 = 0
            stays_top5_jaccard = []
            for k in range(N_PERTURB):
                # Latin-hypercube-ish: shuffle the base weights, then add noise
                weights = np.array([s[3] for s in sigs])
                weights = weights[rng.permutation(n)] + rng.uniform(-0.15, 0.15, n)
                weights = np.clip(weights, 0.05, None)
                weights = weights / weights.sum()  # re-normalise
                pen_mask = talc_penalty_mask if tname == "talc" else None
                s = score_signals(sigs, mask, cell_m, weights=weights,
                                   penalty_mask=pen_mask, penalty_value=0.5)
                tops = top_n_cells(s, mask, transform, n=10)
                if base_top1 in tops:
                    stays_top1 += 1
                pert_top5 = set(tops[:5])
                jac = len(base_top5 & pert_top5) / max(len(base_top5 | pert_top5), 1)
                stays_top5_jaccard.append(jac)
            perturb_rows.append({
                "target": tname, "scope": scope,
                "stable_top1_fraction": stays_top1 / N_PERTURB,
                "mean_top5_jaccard": float(np.mean(stays_top5_jaccard)),
            })
            print(f"  weight-perturb {tname:12s} {scope:8s}  "
                  f"top1_stable={stays_top1}/{N_PERTURB}  "
                  f"mean_jaccard5={np.mean(stays_top5_jaccard):.3f}")

    pd.DataFrame(perturb_rows).to_csv(DERIVED / "robustness_weights.csv", index=False)
    print(f"wrote {DERIVED/'robustness_weights.csv'}")

    # ---- Phase 4.3: signal leave-one-out ----
    drop_signals = ["gravity", "namag", "hummock", "slope"]
    loo_rows = []
    for drop in drop_signals:
        for target_set, scope, mask, base_tops in [
            (targets_primary,  "primary",  primary_mask, baseline_tops_primary),
            (targets_extended, "extended", extended_mask, baseline_tops_extended),
        ]:
            for tname, sigs in target_set.items():
                # Build modified signal list with drop=0 weight
                mod = []
                for label, arr, direction, w in sigs:
                    if label == drop:
                        mod.append((label, arr, direction, 0.0))
                    else:
                        mod.append((label, arr, direction, w))
                # If nothing left after drop, skip
                if sum(s[3] for s in mod) == 0:
                    continue
                # Re-normalise non-zero weights to sum to 1 (so the comparison
                # is "this signal stack minus the dropped one, rescored")
                weights = np.array([s[3] for s in mod])
                if weights.sum() > 0:
                    weights = weights / weights.sum()
                pen_mask = talc_penalty_mask if tname == "talc" else None
                s = score_signals(mod, mask, cell_m, weights=weights,
                                   penalty_mask=pen_mask, penalty_value=0.5)
                tops = top_n_cells(s, mask, transform, n=10)
                base_top1 = base_tops[tname][0] if base_tops[tname] else None
                base_top5 = set(base_tops[tname])
                pert_top5 = set(tops[:5])
                jac = len(base_top5 & pert_top5) / max(len(base_top5 | pert_top5), 1)
                stays = base_top1 in tops if base_top1 else False
                loo_rows.append({
                    "drop_signal": drop, "target": tname, "scope": scope,
                    "base_top1_in_loo_top10": stays,
                    "loo_top5_jaccard_with_baseline": jac,
                    "baseline_top1": str(base_top1),
                    "loo_top1": str(tops[0]) if tops else None,
                })

    df_loo = pd.DataFrame(loo_rows)
    df_loo.to_csv(DERIVED / "robustness_loo.csv", index=False)
    print(f"wrote {DERIVED/'robustness_loo.csv'}")

    # Print headline LOO findings
    print("\n=== LOO summary (focus: talc primary new top stability) ===")
    sub = df_loo[(df_loo.target == "talc") & (df_loo.scope == "primary")]
    print(sub.to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
