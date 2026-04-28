"""Phase 1.3 — pull SSURGO soils for the EXTENDED bbox via SDA REST.

USDA Soil Data Access supports T-SQL queries against SSURGO. We:
  1. Get all map-unit polygons (`mupolygon`) intersecting EXTENDED.
  2. Join with `mapunit` (name) and `component` (parent material text).
  3. Save as GeoPackage with a flag column for serpentine / ultramafic /
     calcic / limestone parent materials — direct outcrop indicators.

Endpoint: https://sdmdataaccess.nrcs.usda.gov/Tabular/SDMTabularService/post.rest
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import geopandas as gpd
import pandas as pd
from shapely import wkt as shapely_wkt

PROJ = Path("/home/dauglyon/projects/ceramaps/02-elk-big-river")
RAW = PROJ / "data/raw"
DERIVED = PROJ / "data/derived"

EXTENDED = (-123.85, 39.00, -123.20, 39.50)
SDA_URL = "https://sdmdataaccess.nrcs.usda.gov/Tabular/SDMTabularService/post.rest"

PARENT_MATERIAL_TAGS = {
    "serpentine": ["serpentin"],
    "ultramafic": ["ultramafic", "peridotit", "dunite"],
    "calcic": ["calcareous", "calcic"],
    "limestone": ["limestone", "marble", "dolomit"],
    "chert": ["chert"],
    "schist_blueschist": ["blueschist", "glaucophane", "schist"],
    "graywacke_franciscan": ["graywacke", "franciscan", "metasandstone"],
}


def sda_post(query: str, out: Path) -> dict:
    body = json.dumps({"format": "JSON", "query": query})
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "curl",
            "-sL",
            "--max-time",
            "180",
            "-X",
            "POST",
            "-H",
            "Content-Type: application/json",
            "-d",
            body,
            "-o",
            str(out),
            SDA_URL,
        ],
        check=True,
    )
    text = out.read_text()
    if not text.strip():
        return {"Table": []}
    return json.loads(text)


def main() -> int:
    DERIVED.mkdir(parents=True, exist_ok=True)
    w, s, e, n = EXTENDED
    aoi_wkt = (
        f"POLYGON(({w} {s},{e} {s},{e} {n},{w} {n},{w} {s}))"
    )

    # 1. Get polygons intersecting the bbox
    poly_q = f"""
        SELECT mp.mukey, mp.mupolygongeo.STAsText() AS wkt
        FROM mupolygon mp
        WHERE mp.mupolygongeo.STIntersects(
            geometry::STGeomFromText('{aoi_wkt}', 4326)
        ) = 1
    """
    print("fetching polygons intersecting EXTENDED ...")
    d = sda_post(poly_q, RAW / "ssurgo_polygons.json")
    rows = d.get("Table") or []
    print(f"  got {len(rows)} polygons")
    if not rows:
        print("no polygons returned — aborting")
        return 0

    # 2. Get map unit + dominant component parent-material text for those mukeys
    mukey_csv = ",".join({str(int(float(r[0]))) for r in rows})
    pm_q = f"""
        SELECT mu.mukey, mu.musym, mu.muname,
               COALESCE(c.compname, '') AS dominant_component,
               COALESCE(c.comppct_r, 0) AS dominant_component_pct,
               STUFF((
                 SELECT '; ' + cpmg.pmgroupname
                 FROM copmgrp cpmg
                 WHERE cpmg.cokey = c.cokey
                 FOR XML PATH('')
               ), 1, 2, '') AS pm_groups
        FROM mapunit mu
        OUTER APPLY (
          SELECT TOP 1 cokey, compname, comppct_r
          FROM component
          WHERE component.mukey = mu.mukey
          ORDER BY comppct_r DESC
        ) c
        WHERE mu.mukey IN ({mukey_csv})
    """
    print("fetching map-unit + parent-material context ...")
    d2 = sda_post(pm_q, RAW / "ssurgo_attrs.json")
    arows = d2.get("Table") or []
    cols = [
        "mukey",
        "musym",
        "muname",
        "dominant_component",
        "dominant_component_pct",
        "pm_groups",
    ]
    attrs = pd.DataFrame(arows, columns=cols)
    attrs["mukey"] = attrs["mukey"].astype(int)
    print(f"  got {len(attrs)} mapunit attribute rows")

    # 3. Build geometry from WKT
    poly_df = pd.DataFrame(rows, columns=["mukey", "wkt"])
    poly_df["mukey"] = poly_df["mukey"].astype(int)
    poly_df["geometry"] = poly_df["wkt"].map(shapely_wkt.loads)

    gdf = gpd.GeoDataFrame(poly_df, geometry="geometry", crs="EPSG:4326").drop(columns="wkt")
    gdf = gdf.merge(attrs, on="mukey", how="left")

    # 4. Tag parent materials
    def classify(row) -> str:
        text = " ".join(str(row.get(k, "")) for k in ("muname", "dominant_component", "pm_groups")).lower()
        hits = []
        for tag, needles in PARENT_MATERIAL_TAGS.items():
            if any(n in text for n in needles):
                hits.append(tag)
        return ",".join(hits)

    gdf["pm_tags"] = gdf.apply(classify, axis=1)
    from shapely.geometry import box as shp_box

    primary_geom = shp_box(-123.85, 39.13, -123.62, 39.31)
    gdf["in_primary"] = gdf.geometry.intersects(primary_geom)

    out = DERIVED / "ssurgo_extended.gpkg"
    gdf.to_file(out, driver="GPKG", layer="mupolygon")
    print(f"wrote {out}")

    print("\n=== parent-material tag counts (EXTENDED) ===")
    print(gdf["pm_tags"].value_counts(dropna=False).head(20).to_string())
    print("\n=== tagged polygons in PRIMARY ===")
    primary_tagged = gdf[gdf["in_primary"] & gdf["pm_tags"].astype(bool)]
    print(f"count: {len(primary_tagged)}")
    if not primary_tagged.empty:
        print(primary_tagged[["mukey", "musym", "muname", "pm_tags"]].head(20).to_string(index=False))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
