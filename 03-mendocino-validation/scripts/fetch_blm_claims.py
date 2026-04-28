"""Phase 1.9 — fetch BLM mining claims (active + closed) within EXTENDED.

Source: BLM ArcGIS MapServer at gis.blm.gov/nlsdb/rest/services/Mining_Claims.
Layers: 1 = Active Mining Claims, 2 = Closed Mining Claims (both polygon).

Captures what people thought was worth claiming over the corridor —
beyond MRDS prospect records. Useful for Phase 5 field cards (where
claim activity exists, the area has at least been walked).

Note: BLM Active claims layer doesn't have a commodity field; claim
type (Lode/Placer/Tunnel/Mill) is the closest proxy. Lode claims are
hard-rock; Placer claims indicate alluvial materials.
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
BLM_BASE = "https://gis.blm.gov/nlsdb/rest/services/Mining_Claims/MiningClaims/MapServer"
LAYERS = {1: "active", 2: "closed"}


def fetch_layer(layer_id: int, bbox: tuple[float, float, float, float], dest: Path) -> dict:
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
    url = f"{BLM_BASE}/{layer_id}/query?{urlencode(params)}"
    print(f"  GET layer {layer_id} ({LAYERS[layer_id]})")
    req = Request(url, headers={"User-Agent": "ceramaps-03/0.1"})
    with urlopen(req, timeout=120) as resp:
        body = resp.read()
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
    all_frames = []
    for lid, name in LAYERS.items():
        dest = RAW / f"blm_claims_{name}_extended.geojson"
        meta = fetch_layer(lid, EXTENDED, dest)
        meta["sha256"] = sha256(dest)
        layer_meta[name] = meta
        if meta["n_features"] > 0:
            gdf = gpd.read_file(dest)
            gdf["claim_status"] = name
            all_frames.append(gdf)

    if all_frames:
        combined = pd.concat(all_frames, ignore_index=True)
        out_gpkg = DERIVED / "blm_claims_extended.gpkg"
        gpd.GeoDataFrame(combined, geometry="geometry", crs=4326).to_file(out_gpkg, driver="GPKG")
        print(f"  wrote {out_gpkg} ({len(combined)} total claims)")
    else:
        out_gpkg = None
        print("  no claims in EXTENDED — corridor is unclaimed")

    manifest = {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "endpoint": BLM_BASE,
        "bbox": list(EXTENDED),
        "layers": layer_meta,
        "out_gpkg": str(out_gpkg) if out_gpkg else None,
    }
    (DERIVED / "blm_claims_manifest.json").write_text(json.dumps(manifest, indent=2))
    print(f"  wrote {DERIVED/'blm_claims_manifest.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
