"""Phase 0.1 — pull USGS MRDS records for the Elk–Big River bbox via WFS.

Endpoint: https://mrdata.usgs.gov/services/mrds (WFS 2.0).
Layer names: ms:mrds-high (high-confidence) and ms:mrds-low.
Output format only supports GML 3.2 — we save the GML and parse the few
ms: child elements we care about into a flat CSV.
"""
from __future__ import annotations

import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

PROJ = Path("/home/dauglyon/projects/ceramaps/02-elk-big-river")
RAW = PROJ / "data/raw"
DERIVED = PROJ / "data/derived"

# PRIMARY = the original Elk–Big River framing. Candidates reported as
# findings must lie inside this bbox.
PRIMARY = (-123.85, 39.13, -123.62, 39.31)
# EXTENDED = analysis context. Captures Anderson Valley (south), the Mn
# district (north), and the Cr/Ni/Cu/Cly cluster (east), so regional
# signal can inform PRIMARY without driving its conclusions.
EXTENDED = (-123.85, 39.00, -123.20, 39.50)
BBOX = EXTENDED  # the active fetch bbox
BUFFER = EXTENDED  # buffer == EXTENDED here (we already widened to capture context)

WFS = "https://mrdata.usgs.gov/services/mrds"
LAYERS = ["ms:mrds-high", "ms:mrds-low"]

CERAMIC_COMMODITY_CODES = {
    # Industrial-mineral / body / flux
    "LS", "MARL", "DOLO", "DOL", "MARB", "STN_C",  # carbonates and stone
    "TALC", "TAL", "STEAT", "SOAP",                # talc / steatite
    "MGS",                                         # magnesite
    "ASB",                                         # asbestos (relevant to ultramafic suite)
    "F",                                           # fluorite — flux
    "BAR",                                         # barite — sometimes ceramic
    "GYP",                                         # gypsum — plaster
    "FE", "ILMR",                                  # iron oxides — colorants (kept; user noted boring but classes as relevant)
    # Glaze colorants & opacifiers (metals)
    "CU",                                          # copper — greens, turquoise, copper-red
    "CO",                                          # cobalt — blue
    "MN",                                          # manganese — purple, brown, black
    "CR",                                          # chromium — green
    "NI",                                          # nickel — grey, brown
    "SN",                                          # tin — opacifier (cassiterite)
    "ZN",                                          # zinc — willemite, crystalline glazes
    "ZR",                                          # zirconium — opacifier (zircon)
    "PB",                                          # lead — historical fluxes/colorants
    "SB",                                          # antimony — yellow opacifier
    "BI",                                          # bismuth — lusters
    "V",                                           # vanadium — yellow
    "MO",                                          # molybdenum — yellow (rare)
    "W",                                           # tungsten (rare)
    # Light/Alkali/Alkaline earth (fluxes, body)
    "B",                                           # boron — flux
    "LI",                                          # lithium — flux
    "K",                                           # potassium minerals — flux
    "NA",                                          # sodium — flux
    "SR",                                          # strontium — frit/glaze
    # Lusters (precious metals, PGEs)
    "AU", "AG", "PGE_PT", "PGE_IR", "PGE_PD", "PGE_RH", "PGE_RU", "PGE_OS",
    # Rare earths and yttrium — specialty ceramic colors and effects
    "REE", "CE", "LA", "ND", "PR", "ER", "EU", "Y", "DY", "GD", "SM", "TB",
    "TM", "YB", "LU", "HO",
    # Tourmaline / B-bearing
    "TR",
    # Other useful flux / specialty
    "P",                                           # phosphate — bone-ash analog
    # Note: "STN_C" (crushed stone) and aggregates included only if shale/limestone — flagged separately
}


def fetch(layer: str, bbox: tuple[float, float, float, float], out: Path) -> Path:
    # WFS 2.0 bbox is "miny,minx,maxy,maxx,EPSG:..." (lat,lon order with EPSG:4326).
    bbox_str = f"{bbox[1]},{bbox[0]},{bbox[3]},{bbox[2]},EPSG:4326"
    url = (
        f"{WFS}?service=WFS&version=2.0.0&request=GetFeature"
        f"&typeName={layer}&bbox={bbox_str}"
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["curl", "-sL", "--max-time", "120", "-o", str(out), url], check=True
    )
    return out


FIELD_RE = re.compile(r"<ms:([a-z_]+)>([^<]*)</ms:[a-z_]+>")
FEATURE_SPLIT = re.compile(r"<ms:mrds-(?:high|low)\b[^>]*>", re.IGNORECASE)
FEATURE_END = re.compile(r"</ms:mrds-(?:high|low)>", re.IGNORECASE)
COUNT_RE = re.compile(r'numberMatched="([^"]+)"\s*numberReturned="([^"]+)"')


def parse_gml(path: Path, source_layer: str) -> pd.DataFrame:
    text = path.read_text(encoding="utf-8")
    m = COUNT_RE.search(text)
    matched, returned = (m.group(1), m.group(2)) if m else ("?", "?")
    print(f"  {path.name}: numberMatched={matched} numberReturned={returned}")

    # Split each feature block into a dict of fields.
    rows = []
    chunks = FEATURE_SPLIT.split(text)
    for chunk in chunks[1:]:
        end = FEATURE_END.search(chunk)
        block = chunk[: end.start()] if end else chunk
        attrs = {k: v.strip() for k, v in FIELD_RE.findall(block)}
        if not attrs:
            continue
        # Try to extract lon/lat from gml:pos
        m2 = re.search(r"<gml:pos[^>]*>([^<]+)</gml:pos>", block)
        if m2:
            parts = m2.group(1).strip().split()
            if len(parts) >= 2:
                attrs["lat"] = float(parts[0])
                attrs["lon"] = float(parts[1])
        attrs["source_layer"] = source_layer
        rows.append(attrs)
    return pd.DataFrame(rows)


def is_ceramic(commodity_codes: str) -> bool:
    if not isinstance(commodity_codes, str):
        return False
    codes = {c.strip().upper() for c in commodity_codes.replace(",", " ").split() if c.strip()}
    return bool(codes & CERAMIC_COMMODITY_CODES)


def run_query(label: str, bbox: tuple[float, float, float, float]) -> pd.DataFrame:
    print(f"\n=== MRDS {label} bbox={bbox} ===")
    frames = []
    for layer in LAYERS:
        slug = layer.replace(":", "_").replace("-", "_")
        out = RAW / f"mrds_{label}_{slug}.gml"
        fetch(layer, bbox, out)
        df = parse_gml(out, layer)
        frames.append(df)
    df = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    if not df.empty:
        df["ceramic_relevant"] = df.get("code_list", "").apply(is_ceramic)
    return df


def in_primary(row: pd.Series) -> bool:
    try:
        lon, lat = float(row.get("lon")), float(row.get("lat"))
    except (TypeError, ValueError):
        return False
    return PRIMARY[0] <= lon <= PRIMARY[2] and PRIMARY[1] <= lat <= PRIMARY[3]


def main() -> int:
    DERIVED.mkdir(parents=True, exist_ok=True)
    # Single fetch of the EXTENDED bbox; records get a flag for whether they
    # also lie inside PRIMARY.
    df_ext = run_query("extended", EXTENDED)

    df_strict = df_ext[df_ext.apply(in_primary, axis=1)] if not df_ext.empty else df_ext
    df_buffer = df_ext  # alias for backwards-compat with later code
    print(f"\nrecords in EXTENDED: {len(df_ext)}")
    print(f"  of which in PRIMARY ({PRIMARY}): {len(df_strict)}")

    # Dedup high/low overlap by dep_id (same prospect appears in both layers)
    if "dep_id" in df_strict.columns:
        df_strict = df_strict.drop_duplicates(subset="dep_id", keep="first")
    if "dep_id" in df_buffer.columns:
        df_buffer = df_buffer.drop_duplicates(subset="dep_id", keep="first")

    df_ext["in_primary"] = df_ext.apply(in_primary, axis=1)
    df_ext.to_csv(DERIVED / "mrds_extended.csv", index=False)
    df_strict.to_csv(DERIVED / "mrds_primary.csv", index=False)
    print(f"\nwrote {DERIVED/'mrds_primary.csv'} and {DERIVED/'mrds_extended.csv'}")

    if not df_ext.empty:
        cols = [c for c in ["in_primary", "site_name", "dev_stat", "code_list", "lat", "lon", "url"] if c in df_ext.columns]

        ceramic_primary = df_ext[df_ext["in_primary"] & df_ext.get("ceramic_relevant", False)]
        ceramic_ext_outside = df_ext[~df_ext["in_primary"] & df_ext.get("ceramic_relevant", False)]

        print(f"\n=== ceramic-relevant in PRIMARY ({len(ceramic_primary)}) ===")
        if not ceramic_primary.empty:
            print(ceramic_primary[cols].to_string(index=False))
        else:
            print("(none)")

        print(f"\n=== ceramic-relevant in EXTENDED but outside PRIMARY ({len(ceramic_ext_outside)}) — context only ===")
        if not ceramic_ext_outside.empty:
            print(ceramic_ext_outside[cols].sort_values(["lat", "lon"]).to_string(index=False))

    # Manifest
    manifest = {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "wfs_endpoint": WFS,
        "bbox_strict": BBOX,
        "bbox_buffer": BUFFER,
        "n_strict": int(len(df_strict)),
        "n_buffer": int(len(df_buffer)),
        "n_ceramic_strict": int(df_strict.get("ceramic_relevant", pd.Series(dtype=bool)).sum()) if not df_strict.empty else 0,
        "n_ceramic_buffer": int(df_buffer.get("ceramic_relevant", pd.Series(dtype=bool)).sum()) if not df_buffer.empty else 0,
    }
    (DERIVED / "mrds_manifest.json").write_text(
        __import__("json").dumps(manifest, indent=2)
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
