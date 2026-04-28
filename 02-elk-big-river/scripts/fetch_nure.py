"""Phase 1.2 — query USGS NURE-HSSR stream sediment for the EXTENDED bbox.

Endpoint: https://mrdata.usgs.gov/services/wfs/nuresed (WFS 2.0, GML 3.2).

Result for the Mendocino coast: NURE returns 0 features in EXTENDED and 0
in a much wider 38.5–40.0° N / -124.0 to -122.0° W envelope. The dense
NURE samples in the broader region sit in NE California / Nevada (HUC
16040201, ~41.7° N / -118° W). The Mendocino coast simply was not
covered by the NURE-HSSR program.

This downgrades the "stream sediment geochemistry" signal in Phase 2: it
is unavailable for both PRIMARY and EXTENDED. We document the negative
result and rely on other layers for ceramic-element targeting.
"""
from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

PROJ = Path("/home/dauglyon/projects/ceramaps/02-elk-big-river")
RAW = PROJ / "data/raw"
DERIVED = PROJ / "data/derived"

EXTENDED = (-123.85, 39.00, -123.20, 39.50)
WIDER = (-124.00, 38.50, -122.00, 40.00)


def fetch(bbox, out: Path) -> int:
    bbox_str = f"{bbox[1]},{bbox[0]},{bbox[3]},{bbox[2]},EPSG:4326"
    url = (
        "https://mrdata.usgs.gov/services/wfs/nuresed"
        "?service=WFS&version=2.0.0&request=GetFeature"
        f"&typeName=ms:nuresed&bbox={bbox_str}"
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["curl", "-sL", "--max-time", "120", "-o", str(out), url], check=True)
    text = out.read_text()
    import re

    m = re.search(r'numberMatched="([^"]+)"\s*numberReturned="([^"]+)"', text)
    return int(m.group(2)) if m and m.group(2).isdigit() else 0


def main() -> int:
    DERIVED.mkdir(parents=True, exist_ok=True)
    n_ext = fetch(EXTENDED, RAW / "nure_extended.gml")
    print(f"NURE-HSSR samples in EXTENDED ({EXTENDED}): {n_ext}")
    n_wide = fetch(WIDER, RAW / "nure_wider.gml")
    print(f"NURE-HSSR samples in WIDER ({WIDER}, capped): {n_wide}")
    manifest = {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "endpoint": "https://mrdata.usgs.gov/services/wfs/nuresed",
        "n_extended": n_ext,
        "n_wider_capped": n_wide,
        "verdict": (
            "no NURE coverage of the Mendocino coast — drop geochem signal in scoring"
            if n_ext == 0
            else "use samples in scoring"
        ),
    }
    (DERIVED / "nure_manifest.json").write_text(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
