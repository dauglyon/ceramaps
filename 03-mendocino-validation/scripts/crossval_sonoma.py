"""Phase 4.2 — held-out cross-validation on the Sonoma coast strip.

The Sonoma coast (38.50–39.00 N, -123.85 to -123.10 W) sits south of
EXTENDED. It has known MRDS density and was not used to tune anything
in 02 or 03. If 03's per-target scoring is doing real work, top-N cells
in Sonoma should land near MRDS prospects of the relevant commodity at
above-random rates.

Pipeline:
  1. Re-fetch MRDS for SONOMA bbox via the same WFS pattern 02 used.
  2. Re-fetch lithology + faults via the CGS FeatureServer for SONOMA.
  3. Re-clip NAMAG (from raw magnetic.gxf already on disk) and gravity
     (from raw isograv.gxf in 02) for SONOMA.
  4. Build 03 Method A score (no LiDAR — slope/hummock not available
     for SONOMA without another DEM download; the score still uses
     gravity + NAMAG + distance signals).
  5. For each (target × top-N) measure: fraction of top-N cells within
     500 m of an MRDS prospect of relevant commodity.

Output: data/derived/crossval_sonoma_hitrate.csv
"""
from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.features import rasterize
from rasterio.transform import from_bounds, from_origin
from rasterio.warp import Resampling, reproject
from scipy.ndimage import distance_transform_edt
from shapely.geometry import Point, box as shp_box

PROJ02 = Path("/home/dauglyon/projects/ceramaps/02-elk-big-river")
PROJ = Path("/home/dauglyon/projects/ceramaps/03-mendocino-validation")
RAW = PROJ / "data/raw"
DERIVED = PROJ / "data/derived"
RAW02 = PROJ02 / "data/raw"

SONOMA = (-123.85, 38.50, -123.10, 39.00)
RES_DEG = 0.0025
DDS9_ALBERS = (
    "+proj=aea +lat_1=29.5 +lat_2=45.5 +lat_0=0 +lon_0=-96 "
    "+x_0=0 +y_0=0 +ellps=clrk66 +datum=NAD27 +units=m +no_defs"
)


# ----- Re-fetch helpers -----

def fetch_mrds_sonoma(dest_high: Path, dest_low: Path):
    base = "https://mrdata.usgs.gov/services/mrds"
    for layer, dest in [("ms:mrds-high", dest_high), ("ms:mrds-low", dest_low)]:
        params = {
            "service": "WFS", "version": "2.0.0", "request": "GetFeature",
            "typeNames": layer,
            "bbox": f"{SONOMA[1]},{SONOMA[0]},{SONOMA[3]},{SONOMA[2]},urn:ogc:def:crs:EPSG::4326",
            "outputFormat": "application/gml+xml; version=3.2",
        }
        url = f"{base}?{urlencode(params)}"
        print(f"  fetching {layer}")
        with urlopen(Request(url, headers={"User-Agent": "ceramaps-03/0.1"}), timeout=120) as r:
            dest.write_bytes(r.read())


def parse_mrds_gml(*gmls: Path) -> pd.DataFrame:
    rows = []
    for path in gmls:
        if not path.exists():
            continue
        try:
            tree = ET.parse(path)
        except ET.ParseError:
            continue
        for member in tree.iter():
            tag = member.tag.split("}", 1)[-1]
            if tag != "member":
                continue
            feat = next(iter(member), None)
            if feat is None:
                continue
            row = {}
            for child in feat.iter():
                ctag = child.tag.split("}", 1)[-1]
                if ctag == "pos":
                    txt = (child.text or "").strip().split()
                    if len(txt) >= 2:
                        try:
                            row["lat"] = float(txt[0])
                            row["lon"] = float(txt[1])
                        except ValueError:
                            pass
                elif child.text and child.text.strip() and not list(child):
                    row[ctag] = child.text.strip()
            rows.append(row)
    return pd.DataFrame(rows)


CGS_BASE = "https://gis.conservation.ca.gov/server/rest/services/CGS/Geologic_Map_of_California/FeatureServer"


def fetch_cgs_layer(layer_id: int, dest: Path, label: str):
    bbox_str = f"{SONOMA[0]},{SONOMA[1]},{SONOMA[2]},{SONOMA[3]}"
    params = {
        "where": "1=1", "geometry": bbox_str,
        "geometryType": "esriGeometryEnvelope",
        "inSR": "4326", "outSR": "4326",
        "spatialRel": "esriSpatialRelIntersects",
        "outFields": "*", "f": "geojson",
    }
    url = f"{CGS_BASE}/{layer_id}/query?{urlencode(params)}"
    print(f"  fetching CGS {label} (layer {layer_id})")
    with urlopen(Request(url, headers={"User-Agent": "ceramaps-03/0.1"}), timeout=180) as r:
        dest.write_bytes(r.read())


def fetch_cgs_lithology_sonoma(dest: Path):
    fetch_cgs_layer(12, dest, "lithology")


def fetch_cgs_faults_sonoma(dest: Path):
    fetch_cgs_layer(8, dest, "faults")


def reproject_clip_gxf(gxf_path: Path, dst_path: Path, bbox, pad=0.10, res_deg=0.005):
    """Reuse the NAMAG / gravity GXF reprojection pattern. Trusts rasterio's
    auto-detected transform; overrides CRS to DDS-9 Albers (NAD27)."""
    w, s, e, n = bbox
    box = (w - pad, s - pad, e + pad, n + pad)
    with rasterio.open(gxf_path) as src:
        arr = src.read(1).astype("float32")
        src_transform = src.transform
    arr = np.where(np.abs(arr) > 1e30, np.nan, arr)

    out_w_cells = int((box[2] - box[0]) / res_deg)
    out_h_cells = int((box[3] - box[1]) / res_deg)
    out_transform = from_bounds(box[0], box[1], box[2], box[3], out_w_cells, out_h_cells)
    dst_arr = np.full((out_h_cells, out_w_cells), np.nan, dtype="float32")
    reproject(
        source=arr, destination=dst_arr,
        src_transform=src_transform, src_crs=DDS9_ALBERS,
        src_nodata=np.nan,
        dst_transform=out_transform, dst_crs="EPSG:4326",
        dst_nodata=np.nan, resampling=Resampling.bilinear,
    )
    profile = {
        "driver": "GTiff", "height": out_h_cells, "width": out_w_cells,
        "count": 1, "dtype": "float32", "crs": "EPSG:4326",
        "transform": out_transform, "nodata": np.nan,
        "compress": "deflate", "predictor": 3, "tiled": False,
    }
    dst_path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(dst_path, "w", **profile) as dst:
        dst.write(dst_arr, 1)
    print(f"  -> {dst_path.name}  shape={dst_arr.shape}  finite={int(np.isfinite(dst_arr).sum())}")


# ----- 03-style scoring (no LiDAR) -----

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


def percentile_norm(a, mask):
    inside = a[mask & np.isfinite(a)]
    if inside.size < 5:
        return np.zeros_like(a, dtype="float32")
    lo, hi = np.percentile(inside, [10, 90])
    if hi <= lo:
        return np.zeros_like(a, dtype="float32")
    return np.clip((a - lo) / (hi - lo), 0, 1).astype("float32")


def near_norm(arr, mask, cell_m):
    inside = arr[mask & np.isfinite(arr)]
    if inside.size == 0:
        return np.zeros_like(arr, dtype="float32")
    far = np.percentile(inside, 90)
    return np.clip(1 - arr / max(far, cell_m), 0, 1).astype("float32")


def score_target(signals, mask, cell_m, penalty_mask=None, penalty_value=0.0):
    out_h, out_w = mask.shape
    score = np.zeros((out_h, out_w), dtype="float32")
    for _, arr, direction, w in signals:
        if direction in ("high", "low"):
            n = percentile_norm(arr, mask)
            if direction == "low":
                n = np.where(np.isfinite(arr), 1 - n, 0).astype("float32")
            score += w * n
        else:
            score += w * near_norm(arr, mask, cell_m)
    if penalty_mask is not None and penalty_value:
        score = score - penalty_value * penalty_mask.astype("float32")
    return score


def top_n_cells(score, mask, transform, n):
    arr = np.where(mask & np.isfinite(score), score, -np.inf)
    flat_idx = np.argsort(-arr, axis=None)[:n]
    out = []
    for idx in flat_idx:
        row, col = np.unravel_index(idx, arr.shape)
        if not np.isfinite(arr[row, col]):
            continue
        lon = transform.c + (col + 0.5) * transform.a
        lat = transform.f + (row + 0.5) * transform.e
        out.append((lon, lat, float(arr[row, col])))
    return out


def main() -> int:
    DERIVED.mkdir(parents=True, exist_ok=True)
    RAW.mkdir(parents=True, exist_ok=True)

    # 1. MRDS for SONOMA
    mrds_high = RAW / "mrds_sonoma_high.gml"
    mrds_low = RAW / "mrds_sonoma_low.gml"
    if not mrds_high.exists() or not mrds_low.exists():
        fetch_mrds_sonoma(mrds_high, mrds_low)
    mrds_df = parse_mrds_gml(mrds_high, mrds_low)
    print(f"MRDS Sonoma: {len(mrds_df)} records")
    if not mrds_df.empty:
        mrds_df = mrds_df.dropna(subset=["lon", "lat"])
        # Keep only ceramic-relevant codes (broad criterion: any Mn, Cr, Ni, Cu,
        # CHM/CHL, MAG, TLC, LMS, ASB, BR, BR_LI, ZR, AU/AG/PGE/REE)
        ceramic_codes = {"MN", "CR", "NI", "CU", "TLC", "LMS", "MAG", "MGS",
                          "CLY", "ASB", "BR", "B", "LI", "ZR", "AU", "AG",
                          "PGE", "PGE_PT", "REE", "CE", "LA", "ND",
                          "STN_C", "DOL", "MARB"}
        if "code_list" in mrds_df.columns:
            mask = mrds_df["code_list"].fillna("").apply(
                lambda s: any(c.strip().upper() in ceramic_codes for c in str(s).split())
            )
            mrds_df = mrds_df[mask].copy()
        print(f"  ceramic-relevant: {len(mrds_df)}")
        mrds_df.to_csv(DERIVED / "mrds_sonoma.csv", index=False)
    else:
        mrds_df = pd.DataFrame()

    # 2. Lithology + faults
    litho_path = RAW / "cgs_lithology_sonoma.geojson"
    faults_path = RAW / "cgs_faults_sonoma.geojson"
    if not litho_path.exists():
        fetch_cgs_lithology_sonoma(litho_path)
    if not faults_path.exists():
        fetch_cgs_faults_sonoma(faults_path)
    litho = gpd.read_file(litho_path)
    faults_all = gpd.read_file(faults_path)
    print(f"Lithology: {len(litho)} polygons; Faults: {len(faults_all)} features")

    # 3. Re-clip NAMAG and gravity to SONOMA
    namag_sonoma = RAW / "namag_sonoma.tif"
    grav_sonoma = RAW / "gravity_sonoma.tif"
    if not namag_sonoma.exists():
        reproject_clip_gxf(RAW / "magnetic.gxf", namag_sonoma, SONOMA, pad=0.10, res_deg=0.005)
    if not grav_sonoma.exists():
        reproject_clip_gxf(RAW02 / "isograv.gxf", grav_sonoma, SONOMA, pad=0.10, res_deg=0.01)

    # 4. Build score grid over SONOMA
    out_w, out_h, transform = make_grid(SONOMA)
    cell_m = RES_DEG * 111000
    grav = resample_to(grav_sonoma, out_w, out_h, transform)
    namag = resample_to(namag_sonoma, out_w, out_h, transform)

    fr_geom = litho[litho["PTYPE"].isin(["KJf", "KJfs", "KJfm"])].union_all()
    melange_geom = litho[litho["PTYPE"] == "KJfm"].union_all()
    um_geom = litho[litho["PTYPE"] == "um"].union_all()
    if "LTYPE" in faults_all.columns:
        faults = faults_all[faults_all["LTYPE"].astype(str).str.startswith("fault")]
    else:
        faults = faults_all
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

    # Targets (Method A signature, no LiDAR — slope/hummock not available)
    targets = {
        "talc": [
            ("gravity", grav, "high", 0.30),
            ("namag", namag, "low", 0.35),
            ("dist_to_um", dist_to_um, "near", 0.25),
            ("dist_to_fault", dist_to_fault, "near", 0.10),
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
            ("gravity", grav, "high", 0.50),
            ("dist_to_melange", dist_to_melange, "near", 0.40),
            ("dist_to_fault", dist_to_fault, "near", 0.10),
        ],
    }

    # MRDS commodity → target mapping (rough)
    target_codes = {
        "talc":       {"TLC", "MGS", "ASB", "MAG", "CR", "NI"},  # ultramafic-derived
        "Mn_chert":   {"MN"},
        "limestone":  {"LMS", "DOL", "MARB"},
        "blueschist": {"CR", "NI", "CU"},  # blueschist often co-occurs with these
    }

    # Build MRDS GeoDataFrame for distance computation
    if not mrds_df.empty:
        mrds_gdf = gpd.GeoDataFrame(
            mrds_df,
            geometry=[Point(float(r["lon"]), float(r["lat"]))
                       for _, r in mrds_df.iterrows()],
            crs="EPSG:4326",
        )
    else:
        mrds_gdf = gpd.GeoDataFrame(geometry=[], crs="EPSG:4326")

    # 5. Hit-rate per target × top-N at multiple radii.
    # 500 m is the plan's threshold but is unforgiving on a 250 m grid where
    # MRDS are point records of historic prospects with large positional
    # uncertainty. We report 0.5 / 1 / 2 / 5 km for context. Random-baseline
    # hit-rate (random cells) is also computed for each radius.
    extended_mask = np.ones((out_h, out_w), dtype=bool)
    rng = np.random.default_rng(42)
    radii_km = [0.5, 1.0, 2.0, 5.0, 10.0, 20.0]
    rows = []
    for tname, sigs in targets.items():
        pen_mask = talc_penalty_mask if tname == "talc" else None
        score = score_target(sigs, extended_mask, cell_m,
                              penalty_mask=pen_mask, penalty_value=0.5)
        codes = target_codes[tname]
        if "code_list" in mrds_gdf.columns and not mrds_gdf.empty:
            relevant = mrds_gdf[mrds_gdf["code_list"].fillna("").apply(
                lambda s: any(c.strip().upper() in codes for c in str(s).split())
            )]
        else:
            relevant = mrds_gdf

        # Random-baseline: 200 random cells inside extended_mask
        rand_n = 200
        valid_rows, valid_cols = np.where(extended_mask & np.isfinite(score))
        rand_idx = rng.choice(valid_rows.size, size=min(rand_n, valid_rows.size), replace=False)
        rand_cells = [(transform.c + (valid_cols[i] + 0.5) * transform.a,
                        transform.f + (valid_rows[i] + 0.5) * transform.e)
                       for i in rand_idx]

        def hit_count(cells, radius_km):
            radius_deg = radius_km / 111.0  # crude (works for <100km)
            if relevant.empty:
                return 0
            n = 0
            mr_x = relevant.geometry.x.values
            mr_y = relevant.geometry.y.values
            for lon, lat in cells:
                dlat = mr_y - lat
                dlon = (mr_x - lon) * np.cos(np.deg2rad(lat))
                d = np.hypot(dlat, dlon)
                if (d < radius_deg).any():
                    n += 1
            return n

        for top_n in [10, 25, 50, 100]:
            tops = top_n_cells(score, extended_mask, transform, top_n)
            if not tops:
                continue
            top_cells = [(lon, lat) for lon, lat, _ in tops]
            for rk in radii_km:
                n_hit = hit_count(top_cells, rk)
                # baseline: hit-rate of random cells at this radius
                n_rand_hit = hit_count(rand_cells, rk)
                rand_rate = n_rand_hit / len(rand_cells) if rand_cells else 0.0
                rows.append({
                    "target": tname, "top_n": top_n, "radius_km": rk,
                    "n_relevant_mrds": int(len(relevant)),
                    "n_hits": n_hit,
                    "hit_rate": n_hit / top_n,
                    "random_hit_rate": rand_rate,
                    "lift": (n_hit / top_n) / rand_rate if rand_rate > 0 else float("nan"),
                })
            # one summary line per top_n at radius=1km
            r1 = next((r for r in rows if r["target"] == tname and r["top_n"] == top_n
                        and r["radius_km"] == 1.0), None)
            if r1:
                print(f"  {tname:12s} top-{top_n:3d} @1km: {r1['n_hits']}/{top_n} hits  "
                      f"({r1['hit_rate']:.2%})  random={r1['random_hit_rate']:.2%}  "
                      f"lift={r1['lift']:.2f}x")

    df = pd.DataFrame(rows)
    df.to_csv(DERIVED / "crossval_sonoma_hitrate.csv", index=False)
    print(f"\nwrote {DERIVED/'crossval_sonoma_hitrate.csv'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
