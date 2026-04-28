"""Phase 0.3 — sensitivity probe of 02's scoring.

Re-runs 02's score_targets.py logic with perturbed knobs and measures how
much the top-N candidate lists move. The point is to find out whether 02's
ranked candidates are an artifact of arbitrary author choices (percentile
bounds, weight assignments, missing contradiction rule) or a robust signal.

Perturbations:
  baseline        — as-shipped
  p5_95           — percentile_norm uses 5/95 instead of 10/90
  p25_75          — percentile_norm uses 25/75 (much narrower stretch)
  uniform         — all signals weighted equally per target
  shuffled        — weights rotated within each target (talc 0.10/0.30/0.30/0.30)
  contradict_talc — talc penalty when mag_residual is HIGH inside `um`
                    (the rule 02's own plan called for but never wired in)
  dirinvert       — sanity check: invert all "high"/"low" directions; if the
                    rankings don't substantially flip, the directions weren't
                    driving the score in the first place

For each (perturbation × target × scope) we compare against baseline's
top-20 cells and report Jaccard top-5/10/20 plus whether baseline's #1
cell is still in the perturbed top-10.

Output: data/derived/audit_sensitivity.csv, audit_top5_lists.csv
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
OUT = Path("/home/dauglyon/projects/ceramaps/03-mendocino-validation/data/derived")

PRIMARY = (-123.85, 39.13, -123.62, 39.31)
EXTENDED = (-123.85, 39.00, -123.20, 39.50)
RES_DEG = 0.0025  # ~280 m


def make_grid(bbox):
    w, s, e, n = bbox
    out_w = int(round((e - w) / RES_DEG))
    out_h = int(round((n - s) / RES_DEG))
    transform = from_bounds(w, s, e, n, out_w, out_h)
    return out_w, out_h, transform


def resample_to(src_path, out_w, out_h, transform):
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


def rasterize_geom(geom, transform, out_w, out_h, all_touched=True):
    if geom is None or geom.is_empty:
        return np.zeros((out_h, out_w), dtype="uint8")
    return rasterize(
        [(geom, 1)],
        out_shape=(out_h, out_w),
        transform=transform,
        all_touched=all_touched,
        dtype="uint8",
    )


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


def score_signals(signals, mask, cell_m, low_pct=10, high_pct=90, penalty_mask=None, penalty_value=0.0):
    out_h, out_w = mask.shape
    score = np.zeros((out_h, out_w), dtype="float32")
    for _, arr, direction, weight in signals:
        if direction in ("high", "low"):
            norm = percentile_norm(arr, mask, low_pct=low_pct, high_pct=high_pct)
            if direction == "low":
                norm = np.where(np.isfinite(arr), 1 - norm, 0).astype("float32")
            s = norm
        else:
            s = near_norm(arr, mask, cell_m)
        score += weight * s
    if penalty_mask is not None and penalty_value:
        score = score - penalty_value * penalty_mask.astype("float32")
    return score


def perturb_weights(signals, mode):
    if mode == "uniform":
        n = len(signals)
        return [(l, a, d, 1.0 / n) for (l, a, d, _) in signals]
    if mode == "shuffled":
        ws = [s[3] for s in signals]
        ws_rot = ws[1:] + ws[:1]
        return [(s[0], s[1], s[2], w) for s, w in zip(signals, ws_rot)]
    return signals


def perturb_directions(signals):
    out = []
    for l, a, d, w in signals:
        if d == "high":
            out.append((l, a, "low", w))
        elif d == "low":
            out.append((l, a, "high", w))
        else:
            out.append((l, a, d, w))
    return out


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


def jaccard(a_set, b_set):
    if not a_set and not b_set:
        return 1.0
    return len(a_set & b_set) / max(len(a_set | b_set), 1)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    out_w, out_h, transform = make_grid(EXTENDED)
    cell_m = RES_DEG * 111000

    grav = resample_to(PROJ02 / "data/derived/gravity_isostatic.tif", out_w, out_h, transform)
    mag_res = resample_to(PROJ02 / "data/derived/mag_residual_extended.tif", out_w, out_h, transform)
    mag_mer = resample_to(PROJ02 / "data/derived/mag_merged_extended.tif", out_w, out_h, transform)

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

    print(
        f"grid {out_h}x{out_w}  "
        f"PRIMARY cells={int(primary_mask.sum())}  EXTENDED cells={int(extended_mask.sum())}  "
        f"um cells={int(um_mask.sum())}  melange cells={int(melange_mask.sum())}  "
        f"fr cells={int(fr_mask.sum())}"
    )
    if np.isfinite(mag_res).any():
        in_um_mag = mag_res[um_mask & np.isfinite(mag_res)]
        print(f"mag_residual: finite={int(np.isfinite(mag_res).sum())}  "
              f"inside_um_finite={int(in_um_mag.size)}  "
              f"in_um_mean={float(in_um_mag.mean()) if in_um_mag.size else float('nan'):.2f}")
    print(
        f"dist_to_um  PRIMARY  min/median/max km = "
        f"{dist_to_um[primary_mask].min()/1000:.2f} / "
        f"{np.median(dist_to_um[primary_mask])/1000:.2f} / "
        f"{dist_to_um[primary_mask].max()/1000:.2f}"
    )
    print(
        f"dist_to_fault PRIMARY  min/median/max km = "
        f"{dist_to_fault[primary_mask].min()/1000:.2f} / "
        f"{np.median(dist_to_fault[primary_mask])/1000:.2f} / "
        f"{dist_to_fault[primary_mask].max()/1000:.2f}"
    )

    baseline_targets = {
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
            ("mag_merged", mag_mer, "high", 0.20),
        ],
    }

    finite_mag_glob = mag_res[np.isfinite(mag_res)]
    if finite_mag_glob.size > 0:
        mag_p75_global = float(np.percentile(finite_mag_glob, 75))
        talc_penalty_mask = um_mask & np.isfinite(mag_res) & (mag_res > mag_p75_global)
    else:
        talc_penalty_mask = np.zeros_like(um_mask, dtype=bool)
    print(f"talc contradiction (um & mag>p75) cells: {int(talc_penalty_mask.sum())}")

    perturbations = {
        "baseline":         dict(low_pct=10, high_pct=90, weight_mode=None,    contradict_talc=False, dir_invert=False),
        "p5_95":            dict(low_pct=5,  high_pct=95, weight_mode=None,    contradict_talc=False, dir_invert=False),
        "p25_75":           dict(low_pct=25, high_pct=75, weight_mode=None,    contradict_talc=False, dir_invert=False),
        "uniform":          dict(low_pct=10, high_pct=90, weight_mode="uniform",  contradict_talc=False, dir_invert=False),
        "shuffled":         dict(low_pct=10, high_pct=90, weight_mode="shuffled", contradict_talc=False, dir_invert=False),
        "contradict_talc":  dict(low_pct=10, high_pct=90, weight_mode=None,    contradict_talc=True,  dir_invert=False),
        "dirinvert":        dict(low_pct=10, high_pct=90, weight_mode=None,    contradict_talc=False, dir_invert=True),
    }

    rows = []
    top_lists: dict[tuple[str, str, str], list[dict]] = {}

    for pname, pcfg in perturbations.items():
        for tname, signals_base in baseline_targets.items():
            signals = signals_base
            if pcfg["weight_mode"] in ("uniform", "shuffled"):
                signals = perturb_weights(signals_base, pcfg["weight_mode"])
            if pcfg["dir_invert"]:
                signals = perturb_directions(signals)

            penalty_mask = None
            penalty_value = 0.0
            if pcfg["contradict_talc"] and tname == "talc":
                penalty_mask = talc_penalty_mask
                penalty_value = 0.5

            for scope, mask in [("primary", primary_mask), ("extended", extended_mask)]:
                score = score_signals(
                    signals, mask, cell_m,
                    low_pct=pcfg["low_pct"], high_pct=pcfg["high_pct"],
                    penalty_mask=penalty_mask, penalty_value=penalty_value,
                )
                tops = top_n(score, mask, transform, n=20)
                top_lists[(pname, tname, scope)] = tops

                if pname == "baseline":
                    continue

                base_tops = top_lists[("baseline", tname, scope)]
                base5 = {(t["lon"], t["lat"]) for t in base_tops[:5]}
                base10 = {(t["lon"], t["lat"]) for t in base_tops[:10]}
                base20 = {(t["lon"], t["lat"]) for t in base_tops[:20]}
                pert5 = {(t["lon"], t["lat"]) for t in tops[:5]}
                pert10 = {(t["lon"], t["lat"]) for t in tops[:10]}
                pert20 = {(t["lon"], t["lat"]) for t in tops[:20]}
                base_top1 = (base_tops[0]["lon"], base_tops[0]["lat"]) if base_tops else None
                rows.append({
                    "perturbation": pname,
                    "target": tname,
                    "scope": scope,
                    "jaccard_top5": jaccard(base5, pert5),
                    "jaccard_top10": jaccard(base10, pert10),
                    "jaccard_top20": jaccard(base20, pert20),
                    "base_top1_in_pert_top10": (base_top1 in pert10) if base_top1 else False,
                })

    df = pd.DataFrame(rows)
    df.to_csv(OUT / "audit_sensitivity.csv", index=False)
    print("\n=== sensitivity ===")
    print(df.to_string(index=False, float_format=lambda v: f"{v:.3f}"))

    list_rows = []
    for (pname, tname, scope), tops in top_lists.items():
        for t in tops[:5]:
            list_rows.append({
                "perturbation": pname, "target": tname, "scope": scope,
                "rank": t["rank"], "score": t["score"],
                "lon": t["lon"], "lat": t["lat"],
            })
    pd.DataFrame(list_rows).to_csv(OUT / "audit_top5_lists.csv", index=False)
    print(f"\nwrote {OUT/'audit_sensitivity.csv'} ({len(df)} rows)")
    print(f"wrote {OUT/'audit_top5_lists.csv'} ({len(list_rows)} rows)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
