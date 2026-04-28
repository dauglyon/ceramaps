"""Phase 1.10 — fetch CGS California Landslide Inventory.

Sources two layers from the CGS LandslideInventory MapServer:
  - Active/Historic + Dormant Young (current standard, layer 17 of
    `LandslideInventory_DC1_Younger/MapServer`)
  - Mapped (older standard, layer 3 of `LandslideInventory_OS_LS/MapServer`)

Landslide deposits expose bedrock — useful as exposure-mask supplement
for spectral analysis (Phase 1.7) and for field-card outcrop access
notes (Phase 5).
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import geopandas as gpd
import pandas as pd

PROJ = Path("/home/dauglyon/projects/ceramaps/03-mendocino-validation")
RAW = PROJ / "data/raw"
DERIVED = PROJ / "data/derived"

EXTENDED = (-123.85, 39.00, -123.20, 39.50)

# Polygon deposit/single-feature layers from both DC1 (current standard) and
# DC2 (older standard) services. We pull all polygon classes so the union
# captures every mapped landslide deposit and source/scarp polygon.
DC1_BASE = "https://gis.conservation.ca.gov/server/rest/services/CGS/LandslideInventory_DC1_Younger/MapServer"
DC2_BASE = "https://gis.conservation.ca.gov/server/rest/services/CGS/LandslideInventory_DC2/MapServer"
LAYERS = {
    "dc1_single_10": f"{DC1_BASE}/10",
    "dc1_single_12": f"{DC1_BASE}/12",
    "dc1_source_13": f"{DC1_BASE}/13",
    "dc1_source_14": f"{DC1_BASE}/14",
    "dc1_deposit_15": f"{DC1_BASE}/15",
    "dc1_deposit_17": f"{DC1_BASE}/17",
    "dc2_single_7":  f"{DC2_BASE}/7",
    "dc2_single_9":  f"{DC2_BASE}/9",
    "dc2_source_10": f"{DC2_BASE}/10",
    "dc2_source_12": f"{DC2_BASE}/12",
    "dc2_deposit_13": f"{DC2_BASE}/13",
    "dc2_deposit_15": f"{DC2_BASE}/15",
}


def fetch_layer(label: str, base_url: str, bbox, dest: Path) -> dict:
    w, s, e, n = bbox
    geometry = json.dumps({"xmin": w, "ymin": s, "xmax": e, "ymax": n,
                           "spatialReference": {"wkid": 4326}})
    params = {
        "where": "1=1",
        "geometry": geometry,
        "geometryType": "esriGeometryEnvelope",
        "spatialRel": "esriSpatialRelIntersects",
        "outFields": "*",
        "outSR": "4326",
        "returnGeometry": "true",
        "f": "geojson",
    }
    url = f"{base_url}/query?{urlencode(params)}"
    print(f"  GET {label}")
    req = Request(url, headers={"User-Agent": "ceramaps-03/0.1"})
    try:
        with urlopen(req, timeout=180) as resp:
            body = resp.read()
    except Exception as e:
        print(f"    fetch failed: {e}")
        return {"size": 0, "n_features": 0, "error": str(e)}
    dest.write_bytes(body)
    try:
        gj = json.loads(body)
        n_feat = len(gj.get("features", []))
    except Exception as e:
        print(f"    parse error: {e}")
        n_feat = 0
    print(f"    wrote {dest} ({len(body)} bytes, {n_feat} features)")
    return {"size": len(body), "n_features": n_feat}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    RAW.mkdir(parents=True, exist_ok=True)
    DERIVED.mkdir(parents=True, exist_ok=True)
    layer_meta = {}
    frames = []
    for label, base in LAYERS.items():
        dest = RAW / f"landslides_{label}_extended.geojson"
        meta = fetch_layer(label, base, EXTENDED, dest)
        if dest.exists() and dest.stat().st_size > 0:
            meta["sha256"] = sha256(dest)
        layer_meta[label] = meta
        if meta.get("n_features", 0) > 0:
            try:
                gdf = gpd.read_file(dest)
                gdf["source_layer"] = label
                frames.append(gdf)
            except Exception as e:
                print(f"    read failed: {e}")

    if frames:
        # The two services have different schemas; concat after retaining
        # only geometry + source label + a couple of common identifying fields.
        keep_cols = ["source_layer", "geometry"]
        normalised = []
        for f in frames:
            out = f[["geometry"]].copy()
            out["source_layer"] = f["source_layer"]
            for col in ("OBJECTID", "Slide_Type", "AGE", "TYPE", "Confidence"):
                if col in f.columns:
                    out[col] = f[col]
            normalised.append(out)
        combined = pd.concat(normalised, ignore_index=True)
        out_gpkg = DERIVED / "landslides_extended.gpkg"
        gpd.GeoDataFrame(combined, geometry="geometry", crs=4326).to_file(out_gpkg, driver="GPKG")
        print(f"  wrote {out_gpkg} ({len(combined)} landslide features total)")
    else:
        out_gpkg = None
        print("  no landslide deposits returned")

    manifest = {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "bbox": list(EXTENDED),
        "layers": layer_meta,
        "out_gpkg": str(out_gpkg) if out_gpkg else None,
    }
    (DERIVED / "landslides_manifest.json").write_text(json.dumps(manifest, indent=2))
    print(f"  wrote {DERIVED/'landslides_manifest.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
