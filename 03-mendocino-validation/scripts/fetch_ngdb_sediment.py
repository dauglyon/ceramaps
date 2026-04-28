"""Phase 1.8 — fetch USGS National Geochemical Database (NGDB) stream-sediment
samples within EXTENDED.

NGDB is a superset of NURE-HSSR and includes USFS, USGS-cooperative, and other
sample programs. Project 02 found NURE empty over the bbox; NGDB may have
additional records.

WFS endpoint: https://mrdata.usgs.gov/services/wfs/ngdbsed (GML 3.2)
"""
from __future__ import annotations

import hashlib
import json
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import pandas as pd

PROJ = Path("/home/dauglyon/projects/ceramaps/03-mendocino-validation")
RAW = PROJ / "data/raw"
DERIVED = PROJ / "data/derived"

WFS = "https://mrdata.usgs.gov/services/wfs/ngdbsed"
LAYER = "ms:ngdbsed"  # standard NGDB sediment layer name
EXTENDED = (-123.85, 39.00, -123.20, 39.50)


def fetch_wfs(layer: str, bbox: tuple[float, float, float, float], dest: Path) -> int:
    w, s, e, n = bbox
    params = {
        "service": "WFS",
        "version": "2.0.0",
        "request": "GetFeature",
        "typeNames": layer,
        "bbox": f"{s},{w},{n},{e},urn:ogc:def:crs:EPSG::4326",
        "outputFormat": "application/gml+xml; version=3.2",
    }
    url = f"{WFS}?{urlencode(params)}"
    print(f"  GET {url}")
    req = Request(url, headers={"User-Agent": "ceramaps-03/0.1"})
    with urlopen(req, timeout=120) as resp:
        body = resp.read()
    dest.write_bytes(body)
    print(f"  wrote {dest} ({len(body)} bytes)")
    return len(body)


def parse_gml_features(gml_path: Path) -> list[dict]:
    """Best-effort GML 3.2 parsing — extract one row per featureMember.
    NGDB schema is not statically known; we walk the tree and capture all
    leaf-text fields plus the geographic position from gml:pos."""
    ns_pos = "{http://www.opengis.net/gml/3.2}"
    tree = ET.parse(gml_path)
    root = tree.getroot()
    rows: list[dict] = []
    for member in root.iter():
        # featureMember elements live one level below the FeatureCollection;
        # within each, we pick the inner feature element.
        tag = member.tag.split("}", 1)[-1]
        if tag != "featureMember":
            continue
        feat = next(iter(member), None)
        if feat is None:
            continue
        row: dict = {"_feature_type": feat.tag.split("}", 1)[-1]}
        for child in feat.iter():
            ctag = child.tag.split("}", 1)[-1]
            if ctag == "pos":
                # gml:pos is "lat lon" by default in EPSG:4326 axis order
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
    return rows


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    RAW.mkdir(parents=True, exist_ok=True)
    DERIVED.mkdir(parents=True, exist_ok=True)

    raw_gml = RAW / "ngdb_sediment_extended.gml"
    n_bytes = fetch_wfs(LAYER, EXTENDED, raw_gml)
    rows = parse_gml_features(raw_gml)
    print(f"  parsed {len(rows)} features")

    df = pd.DataFrame(rows)
    out_csv = DERIVED / "ngdb_sediment_extended.csv"
    if df.empty:
        out_csv.write_text("")
    else:
        df.to_csv(out_csv, index=False)
    print(f"  wrote {out_csv} ({len(df)} rows)")

    manifest = {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "wfs_endpoint": WFS,
        "layer": LAYER,
        "bbox": list(EXTENDED),
        "raw_gml_size": n_bytes,
        "raw_gml_sha256": sha256(raw_gml),
        "n_features": len(rows),
        "out_csv": str(out_csv),
    }
    (DERIVED / "ngdb_manifest.json").write_text(json.dumps(manifest, indent=2))
    print(f"  wrote {DERIVED/'ngdb_manifest.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
