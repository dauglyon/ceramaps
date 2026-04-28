"""Phase 0.2 — query NGMDB MapView API for products covering the bbox.

Endpoint discovered from MapView's `mv.controls.min.js`:
  https://ngmdb.usgs.gov/connect/apiv1/mv/?llb=[lon1,lat1],[lon2,lat2]
The API returns paginated JSON with a results[] of NGMDB products.
"""
from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

PROJ = Path("/home/dauglyon/projects/ceramaps/02-elk-big-river")
RAW = PROJ / "data/raw"
DERIVED = PROJ / "data/derived"

PRIMARY = (-123.85, 39.13, -123.62, 39.31)
EXTENDED = (-123.85, 39.00, -123.20, 39.50)
BBOX = EXTENDED


def fetch(bbox: tuple[float, float, float, float], out: Path) -> None:
    w, s, e, n = bbox
    url = (
        f"https://ngmdb.usgs.gov/connect/apiv1/mv/"
        f"?llb=%5B{w},{s}%5D,%5B{e},{n}%5D&format=json&page_size=500"
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["curl", "-sL", "--max-time", "60", "-o", str(out), url], check=True)


def parse(path: Path) -> pd.DataFrame:
    d = json.loads(path.read_text())
    rows = []
    for r in d.get("results", []):
        try:
            n, s, e, w = float(r.get("north")), float(r.get("south")), float(r.get("east")), float(r.get("west"))
            covers_primary = (
                n >= PRIMARY[1] and s <= PRIMARY[3] and e >= PRIMARY[0] and w <= PRIMARY[2]
            )
        except (TypeError, ValueError):
            covers_primary = None
        rows.append(
            {
                "id": r.get("id"),
                "title": (r.get("title") or "")[:140],
                "authors": r.get("authors"),
                "publisher": r.get("publisher"),
                "year": r.get("year"),
                "scale": r.get("scale"),
                "north": r.get("north"),
                "south": r.get("south"),
                "east": r.get("east"),
                "west": r.get("west"),
                "covers_primary": covers_primary,
                "thumbnail": r.get("thumbnail"),
                "gis": r.get("gis"),
                "proddesc_url": f"https://ngmdb.usgs.gov/Prodesc/proddesc_{r.get('id')}.htm",
            }
        )
    return pd.DataFrame(rows)


def main() -> int:
    out_json = RAW / "ngmdb_mapview_strict.json"
    fetch(BBOX, out_json)
    df = parse(out_json)
    DERIVED.mkdir(parents=True, exist_ok=True)
    df.sort_values(by=["scale", "year"], na_position="last").to_csv(
        DERIVED / "ngmdb_inventory.csv", index=False
    )
    print(f"loaded {len(df)} NGMDB products covering bbox {BBOX}")

    fine = df[(df["scale"].astype("Int64") > 0) & (df["scale"].astype("Int64") <= 100000)]
    print(f"  fine-scale (≤1:100,000): {len(fine)}")
    if not fine.empty:
        print(fine[["id", "year", "scale", "covers_primary", "title", "publisher"]].to_string(index=False))

    medium = df[
        (df["scale"].astype("Int64") > 100000)
        & (df["scale"].astype("Int64") <= 250000)
    ]
    print(f"\n  medium-scale (≤1:250,000): {len(medium)}")
    if not medium.empty:
        print(medium[["id", "year", "scale", "covers_primary", "title", "publisher"]].to_string(index=False))

    manifest = {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "endpoint": "https://ngmdb.usgs.gov/connect/apiv1/mv/",
        "bbox": list(BBOX),
        "n_products": int(len(df)),
        "n_fine_scale_le_100k": int(len(fine)),
        "n_medium_scale_le_250k": int(len(medium)),
    }
    (DERIVED / "ngmdb_manifest.json").write_text(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
