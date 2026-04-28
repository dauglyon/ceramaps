"""Phase 5 — field-prep cards for confirmed and borderline candidates.

For each named candidate, produces:
  - data/derived/field_cards/<id>.md      one-page Markdown card
  - data/derived/field_cards/<id>.png     inset map (lat/lon, ~5 km on a side,
                                          with CPAD land status, lithology
                                          polygons, MRDS dots, BLM claims, towns)

CPAD (California Protected Areas Database, 2025b) is fetched on first
run from the CNRA ArcGIS REST endpoint. Land-status assignment for each
candidate is the CPAD HOLDING_NAME (and ACCESS_TYP) of the polygon
containing the candidate cell, or "private/unprotected" if none contains
it.

Field cards include:
  - lat/lon, target commodity, supporting/contradicting signals
  - 03 score, stability fraction (Phase 4.1), MRDS proximity
  - land status (CPAD), nearest BLM mining claim
  - what to look for in outcrop, sample plan
"""
from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import geopandas as gpd
import matplotlib.patheffects as patheffects
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio
from shapely.geometry import Point, box as shp_box

PROJ02 = Path("/home/dauglyon/projects/ceramaps/02-elk-big-river")
PROJ = Path("/home/dauglyon/projects/ceramaps/03-mendocino-validation")
RAW = PROJ / "data/raw"
DERIVED = PROJ / "data/derived"
CARDS = DERIVED / "field_cards"

EXTENDED = (-123.85, 39.00, -123.20, 39.50)


# ---- CPAD ----

CPAD_URL = "https://gis.cnra.ca.gov/arcgis/rest/services/Boundaries/CPAD_AccessType/MapServer/0/query"


def fetch_cpad(dest: Path):
    if dest.exists() and dest.stat().st_size > 1024:
        return
    bbox_str = f"{EXTENDED[0]},{EXTENDED[1]},{EXTENDED[2]},{EXTENDED[3]}"
    params = {
        "where": "1=1", "geometry": bbox_str,
        "geometryType": "esriGeometryEnvelope",
        "inSR": "4326", "outSR": "4326",
        "spatialRel": "esriSpatialRelIntersects",
        "outFields": "*", "f": "geojson",
    }
    url = f"{CPAD_URL}?{urlencode(params)}"
    print(f"  fetching CPAD")
    with urlopen(Request(url, headers={"User-Agent": "ceramaps-03/0.1"}), timeout=180) as r:
        dest.write_bytes(r.read())


# ---- Candidate definitions ----

CANDIDATES = [
    {
        "id": "blueschist_primary_east_edge",
        "target": "blueschist",
        "scope": "primary",
        "lon": -123.6213, "lat": 39.3088,
        "verdict": "confirmed_strong",
        "phase4_stability": 0.84,
        "narrative": (
            "Gravity-high + near mélange + near fault. PRIMARY east edge near "
            "the inland Franciscan boundary, ~10 km east of Mendocino. The "
            "single most-confirmed PRIMARY candidate across both 02 and 03 "
            "(Spearman 0.95 between score rasters; Phase 4.1 weight stability "
            "84%; significance test p=0.003)."
        ),
        "what_to_look_for": (
            "Blueschist knockers (metres- to tens-of-metres-scale exotic "
            "blocks of high-pressure schist) embedded in fine-grained "
            "Franciscan mélange. Look for blue-green to grey, foliated, "
            "fine-grained blocks; glaucophane (blue amphibole), lawsonite, "
            "epidote, jadeite. Often associated with serpentinite slivers."
        ),
        "sample_plan": (
            "Hand-sample 100–500 g per knocker for petrography + XRF. "
            "Photo-document scale and matrix relationship. Sodium-rich "
            "minerals (jadeite, glaucophane) give the ceramic-relevant Na "
            "signal."
        ),
    },
    {
        "id": "limestone_primary_nw_corner",
        "target": "limestone",
        "scope": "primary",
        "lon": -123.7988, "lat": 39.2788,
        "verdict": "confirmed",
        "phase4_stability": 0.92,
        "narrative": (
            "NW corner of PRIMARY between Mendocino and Caspar. Score signal: "
            "gravity LOW + NAMAG LOW + near mélange. New finding from 03 — "
            "absent from 02's east-edge cluster. The most stable PRIMARY "
            "candidate in Phase 4.1 (top1 stable in 92% of weight perturbations). "
            "Sentinel-2 sampling shows this is bare/sparse-vegetation (NDVI 0.36)."
        ),
        "what_to_look_for": (
            "Limestone knockers in mélange — typically grey-cream tabular "
            "blocks, weathering rounded, sometimes with internal bedding. "
            "May show fossiliferous or recrystallised carbonate textures. "
            "Calcite/aragonite veins are common in Franciscan limestone."
        ),
        "sample_plan": (
            "Field-test with 10% HCl (fizz = carbonate). Sample 200 g for "
            "ICP analysis of CaO/MgO/SiO2/Fe2O3. Avoid weathered surfaces; "
            "break to fresh face."
        ),
    },
    {
        "id": "Mn_chert_primary_east_edge",
        "target": "Mn_chert",
        "scope": "primary",
        "lon": -123.6263, "lat": 39.1963,
        "verdict": "weakened",
        "phase4_stability": 0.62,
        "narrative": (
            "PRIMARY east edge cluster, also where limestone primary scores high. "
            "Confirmed by Phase 3 (Spearman 0.88, percentile 99.4) but "
            "demoted to weakened in Phase 4.1 (only 62% weight-stability). "
            "The east edge of PRIMARY may be inside-the-cluster of inland "
            "Franciscan; this cell's ranking is fragile to weight choice."
        ),
        "what_to_look_for": (
            "Mn-bearing ribbon chert: thin-bedded red to dark grey/black "
            "siliceous rock with manganese oxide stains (black surface "
            "blotches), often along fold hinges. Look for rhodonite, "
            "rhodochrosite, pyrolusite."
        ),
        "sample_plan": (
            "Photograph bedding and any visible Mn-oxide staining. Sample "
            "~100 g of darkest material, avoid surface lichens. ICP for Mn, "
            "Fe, Ba (Ba-Mn association is diagnostic)."
        ),
    },
    {
        "id": "talc_primary_03_new",
        "target": "talc",
        "scope": "primary",
        "lon": -123.7438, "lat": 39.2037,
        "verdict": "exploratory",
        "phase4_stability": 0.62,
        "narrative": (
            "03's new PRIMARY talc top, ~4 km north of 02's reported top. "
            "Phase 4.3 LOO showed this cell is NAMAG-DRIVEN: drop NAMAG and "
            "the top moves to a third location. So the cell is the position "
            "where NAMAG + gravity-high + LiDAR-hummock co-locate, but the "
            "specific cell is sensitive to which magnetic source you use. "
            "Both 02 and 03 talc PRIMARY claims are weakly grounded "
            "(no fine-scale geology over PRIMARY; OFR 76-04 not obtained)."
        ),
        "what_to_look_for": (
            "If serpentinite-derived: green-grey, soapy/greasy feel, low "
            "specific gravity, locally scaly. Talc is soft (hardness 1, "
            "scratched by fingernail). If absent, terrain is just "
            "Quaternary cover and there's no talc story to investigate."
        ),
        "sample_plan": (
            "Walk transect from -123.745, 39.200 north along contact to "
            "-123.745, 39.210. Photo every outcrop. If serpentinite found, "
            "sample 200 g for XRD (talc detection). DON'T over-invest "
            "without OFR 76-04 in hand."
        ),
    },
    {
        "id": "Mn_district_skaggs_plus_extension",
        "target": "Mn_chert + limestone",
        "scope": "extended",
        "lon": -123.3863, "lat": 39.4675,  # midpoint of 02 (39.444) and 03 (39.491)
        "verdict": "confirmed",
        "phase4_stability": 0.68,
        "narrative": (
            "Skagg's Springs Mn district. 02's reported top at (-123.386, "
            "39.444); 03's score moved 5 km north to (-123.386, 39.491). "
            "Both areas score 99+ percentile in their respective scope. "
            "Multiple historic MRDS prospects (Skagg's Springs, Coursey "
            "Bros, Young, Knight, Mrs. Knight, Southard Ranch). The single "
            "highest-confidence candidate in either project. Mn is a top-"
            "tier ceramic colorant."
        ),
        "what_to_look_for": (
            "Black-purple to dark grey Mn-oxide-stained chert and rhodonite "
            "(pink Mn-silicate) outcrops. Historic adits / shafts may still "
            "be visible. Some of the prospects have small dumps that can be "
            "sampled without entering workings."
        ),
        "sample_plan": (
            "Visit the named MRDS sites first (already road-accessible per "
            "MRDS records). Sample dump material at each, 200–500 g per "
            "site. ICP for Mn, Fe, Ba, Si, plus thin-section petrography "
            "for distinguishing rhodonite/rhodochrosite/pyrolusite."
        ),
    },
]


# ---- Card writer ----

def land_status_for(lon, lat, cpad: gpd.GeoDataFrame) -> dict:
    if cpad.empty:
        return {"holding": None, "agency": None, "access": "unknown",
                 "note": "CPAD layer empty"}
    pt = Point(lon, lat)
    hits = cpad[cpad.contains(pt)]
    if hits.empty:
        return {"holding": "private / unprotected", "agency": None,
                 "access": None, "note": "no CPAD polygon contains this cell"}
    row = hits.iloc[0]
    return {
        "holding": row.get("HOLDING_NAME") or row.get("UNIT_NAME"),
        "agency": row.get("AGNCY_NAME") or row.get("MNG_AG_NAM"),
        "access": row.get("ACCESS_TYP") or row.get("ACCESS_TYPE"),
        "note": None,
    }


def nearest_blm_claim(lon, lat, claims: gpd.GeoDataFrame) -> dict:
    if claims.empty:
        return {"name": None, "distance_km": None}
    distances = claims.geometry.distance(Point(lon, lat)) * 111.0  # crude km
    idx = distances.idxmin()
    row = claims.loc[idx]
    return {
        "name": row.get("CSE_NAME"),
        "claim_type": row.get("BLM_PROD"),
        "status": row.get("CSE_DISP") if "CSE_DISP" in row else row.get("claim_status"),
        "distance_km": float(distances[idx]),
    }


def render_inset_map(cand, cpad, mrds, claims, litho, fault_lines, water, water_geom,
                       extent=0.04, dst_path=None):
    lon, lat = cand["lon"], cand["lat"]
    bbox = (lon - extent, lat - extent, lon + extent, lat + extent)
    fig, ax = plt.subplots(figsize=(8, 8))
    if water_geom is not None and not water.empty:
        water.plot(ax=ax, color="#cce4f3", edgecolor="none", zorder=0)
        water.boundary.plot(ax=ax, color="#1f4f70", lw=1, zorder=2)
    fr = litho[litho["PTYPE"].isin(["KJf", "KJfs", "KJfm"])]
    um = litho[litho["PTYPE"] == "um"]
    fr.plot(ax=ax, facecolor="#dcefdc", edgecolor="green", lw=0.4, alpha=0.7, zorder=1)
    if not um.empty:
        um.plot(ax=ax, facecolor="#cdb4ce", edgecolor="purple", lw=1, zorder=4)
    fault_lines.plot(ax=ax, color="black", lw=0.4, alpha=0.7, zorder=3)
    if not cpad.empty:
        cpad.plot(ax=ax, facecolor="#fff7c2", edgecolor="goldenrod", lw=0.6,
                   alpha=0.5, zorder=5)
    if not mrds.empty:
        ax.scatter(mrds["lon"], mrds["lat"], s=20, color="white", edgecolor="black",
                    lw=0.5, zorder=7, label="MRDS")
    if not claims.empty:
        claims.plot(ax=ax, facecolor="none", edgecolor="orange", lw=0.7,
                     zorder=6, label="BLM claims")
    ax.scatter(lon, lat, s=320, facecolor="none", edgecolor="red", lw=2.5, zorder=10)
    ax.annotate(cand["target"], (lon, lat), xytext=(8, 8),
                  textcoords="offset points", fontsize=11, color="red",
                  weight="bold", zorder=11,
                  path_effects=[patheffects.withStroke(linewidth=2, foreground="black")])
    ax.set_xlim(bbox[0], bbox[2])
    ax.set_ylim(bbox[1], bbox[3])
    ax.set_aspect(1.0 / np.cos(np.radians(lat)))
    ax.set_xlabel("Longitude")
    ax.set_ylabel("Latitude")
    ax.set_title(f"{cand['id']} — {cand['lon']:.4f}, {cand['lat']:.4f}")
    fig.tight_layout()
    fig.savefig(dst_path, dpi=120)
    plt.close(fig)


def write_card(cand, cpad, claims, mrds, dst_md, dst_png):
    land = land_status_for(cand["lon"], cand["lat"], cpad)
    claim = nearest_blm_claim(cand["lon"], cand["lat"], claims)
    if not mrds.empty:
        d_km = (((mrds["lat"] - cand["lat"]) ** 2 +
                  ((mrds["lon"] - cand["lon"]) * np.cos(np.deg2rad(cand["lat"]))) ** 2) ** 0.5) * 111.0
        nearest_idx = d_km.idxmin()
        nearest_mrds = {
            "name": mrds.loc[nearest_idx].get("site_name"),
            "codes": mrds.loc[nearest_idx].get("code_list"),
            "lon": float(mrds.loc[nearest_idx]["lon"]),
            "lat": float(mrds.loc[nearest_idx]["lat"]),
            "distance_km": float(d_km[nearest_idx]),
        }
    else:
        nearest_mrds = {"name": None, "codes": None, "distance_km": None,
                          "lon": None, "lat": None}

    md = [
        f"# Field card: {cand['id']}",
        "",
        f"**Target**: {cand['target']}  ",
        f"**Scope**: {cand['scope']}  ",
        f"**Location**: {cand['lat']:.4f}° N, {cand['lon']:.4f}° W  ",
        f"**Verdict (Phase 3 + Phase 4.1)**: `{cand['verdict']}` (top-1 stable in {cand['phase4_stability']:.0%} of perturbations)",
        "",
        "## Summary",
        cand["narrative"],
        "",
        "## What to look for in outcrop",
        cand["what_to_look_for"],
        "",
        "## Sample plan",
        cand["sample_plan"],
        "",
        "## Land status (CPAD 2025b)",
        f"- Holding: **{land['holding'] or 'unknown'}**",
        f"- Agency: {land['agency'] or 'n/a'}",
        f"- Access type: {land['access'] or 'n/a'}",
    ]
    if land.get("note"):
        md.append(f"- Note: {land['note']}")
    md.extend([
        "",
        "## Nearest BLM mining claim",
        f"- Name: {claim['name'] or 'none'}",
        f"- Type: {claim.get('claim_type') or 'n/a'}",
        f"- Status: {claim.get('status') or 'n/a'}",
        f"- Distance: {claim['distance_km']:.2f} km" if claim["distance_km"] is not None else "- Distance: n/a",
        "",
        "## Nearest MRDS prospect (any commodity)",
    ])
    if nearest_mrds["distance_km"] is not None:
        md.extend([
            f"- Name: {nearest_mrds['name'] or 'unnamed'}",
            f"- Commodity codes: `{nearest_mrds['codes'] or '?'}`",
            f"- Location: {nearest_mrds['lat']:.4f}° N, {nearest_mrds['lon']:.4f}° W",
            f"- Distance: {nearest_mrds['distance_km']:.2f} km",
        ])
    else:
        md.append("- (no MRDS records in EXTENDED)")
    md.extend([
        "",
        "## Inset map",
        f"![{cand['id']}]({dst_png.name})",
        "",
        "## Caveats inherited from Project 03",
        "- Score raster is on a 250 m grid; every coordinate above is a cell centre, "
          "NOT a precise outcrop location. Walk the area within ~1 km of the cell.",
        "- Project 03 could not obtain OFR 76-04 (1976 1:24k Russian Gulch–Buckhorn "
          "Cove, paper-only). Where this card relies on Franciscan or `um` polygons "
          "near PRIMARY, the underlying geology is the 1:750k state map.",
        "- 03's Sonoma cross-validation showed the methodology does NOT generalise to "
          "cell-level prospect prediction outside Mendocino. Treat coordinates as "
          "regional pointers, not pinpoints.",
    ])
    dst_md.write_text("\n".join(md))


def main() -> int:
    CARDS.mkdir(parents=True, exist_ok=True)
    cpad_raw = RAW / "cpad_extended.geojson"
    fetch_cpad(cpad_raw)
    try:
        cpad = gpd.read_file(cpad_raw)
        if cpad.crs is None:
            cpad.set_crs("EPSG:4326", inplace=True)
    except Exception as e:
        print(f"  CPAD load failed: {e}; using empty layer")
        cpad = gpd.GeoDataFrame(geometry=[], crs=4326)
    print(f"CPAD: {len(cpad)} polygons")

    # MRDS, BLM claims, lithology, faults
    mrds = pd.read_csv(PROJ02 / "data/derived/mrds_extended.csv")
    mrds["lat"] = pd.to_numeric(mrds["lat"], errors="coerce")
    mrds["lon"] = pd.to_numeric(mrds["lon"], errors="coerce")
    mrds = mrds.dropna(subset=["lon", "lat"]).copy()
    claims_path = DERIVED / "blm_claims_extended.gpkg"
    if claims_path.exists():
        claims = gpd.read_file(claims_path)
    else:
        claims = gpd.GeoDataFrame(geometry=[], crs=4326)
    litho = gpd.read_file(PROJ02 / "data/raw/cgs_lithology_extended.geojson")
    faults_all = gpd.read_file(PROJ02 / "data/raw/cgs_faults_extended.geojson")
    fault_lines = faults_all[faults_all["LTYPE"].astype(str).str.startswith("fault")]
    water = litho[litho["PTYPE"] == "water"]
    water_geom = water.geometry.union_all() if not water.empty else None

    # Per-card MRDS subset (within 5 km of candidate)
    print(f"Generating {len(CANDIDATES)} field cards…")
    for cand in CANDIDATES:
        dst_md = CARDS / f"{cand['id']}.md"
        dst_png = CARDS / f"{cand['id']}.png"
        # Subset MRDS within 5 km
        d_km = (((mrds["lat"] - cand["lat"]) ** 2 +
                  ((mrds["lon"] - cand["lon"]) * np.cos(np.deg2rad(cand["lat"]))) ** 2) ** 0.5) * 111.0
        sub_mrds = mrds[d_km < 5.0].copy()
        # Subset BLM claims within bbox
        bbox = shp_box(cand["lon"] - 0.05, cand["lat"] - 0.05,
                        cand["lon"] + 0.05, cand["lat"] + 0.05)
        sub_claims = claims[claims.intersects(bbox)] if not claims.empty else claims
        sub_cpad = cpad[cpad.intersects(bbox)] if not cpad.empty else cpad
        render_inset_map(cand, sub_cpad, sub_mrds, sub_claims, litho,
                          fault_lines, water, water_geom, extent=0.04, dst_path=dst_png)
        write_card(cand, cpad, claims, mrds, dst_md, dst_png)
        print(f"  -> {dst_md.name}")

    # Index file
    index = ["# Field cards — Project 03\n"]
    index.append("Each card describes one candidate, its supporting/contradicting "
                  "signals, land status, and field-sampling plan.\n")
    for cand in CANDIDATES:
        index.append(f"- [{cand['id']}]({cand['id']}.md) — {cand['target']} "
                       f"({cand['scope']}, verdict: `{cand['verdict']}`)")
    (CARDS / "INDEX.md").write_text("\n".join(index))
    print(f"  -> {CARDS/'INDEX.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
