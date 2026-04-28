# Project 02 — Phase 0 (Priors) results

## Two bboxes

The analysis is run over an EXTENDED bbox to gather context, but candidates
reported as findings must be evaluated **inside PRIMARY** so the loud
out-of-region signals (Mn district, Anderson Valley) don't drown out
subtler inside-PRIMARY hits.

| | west | south | east | north |
|---|---|---|---|---|
| **PRIMARY** (Elk to Big River, the actual study area) | -123.85 | 39.13 | -123.62 | 39.31 |
| **EXTENDED** (analysis context, ~60 × 55 km) | -123.85 | 39.00 | -123.20 | 39.50 |

EXTENDED was chosen by Phase 0 itself: it captures the four MRDS clusters
visible in the broader area, while PRIMARY remains the deliverable
boundary.

## 0.1 USGS MRDS — bbox query via WFS 2.0

Endpoint: `https://mrdata.usgs.gov/services/mrds`, layers `ms:mrds-high`
and `ms:mrds-low`, GML 3.2 only (no GeoJSON).

### Inside PRIMARY (the actual study area)

**0 records of any commodity.** The Elk–Big River corridor is empty of
MRDS prospects.

### Inside EXTENDED but outside PRIMARY (context only)

24 unique ceramic-relevant prospects after dedup, in three clusters:

| cluster | rough centre | n | commodities | distance from PRIMARY |
|---|---|---|---|---|
| **Anderson Valley** | 39.07° N, -123.44° W | 4 | Cu (Whipple ×2), Hg+Au+PGE-Pt+PGE-Ir+Zr (Anderson Valley Placer ×2) | ~6 km south |
| **Manganese district** | 39.40° N, -123.33° W | 9 | Mn (Coursey Bros, Young Mine, Skagg's Springs, Mrs. Knight, Knight Prospect, Southard Ranch ×2 with MN+MG, Young, Coursey Brothers) | ~10–18 km north |
| **Eastern inland** | 39.0–39.25° N, -123.20 to -123.30° W | 8 | Cu (Olge, Mcgimpsey, Ogle), Cr (Moore), Cly (Moore), Ni (Bell Valley), Au (Van Allen ×2), PGE+Au (Calpella ×2) | ~15–25 km east |

Plus three structural-stone / aggregate quarries (Krueger, Harris, Boonville,
Ford Canyon, Willits Quarry — STN_C/SDG) and one inactive Cu+Au+Ag past
producer (Redwood Copper Queen) just south.

The **Mn district north of PRIMARY** is the single richest ceramic-relevant
signal in the area. Mn (rhodochrosite/pyrolusite) is a top-tier ceramic
colorant — purple, brown, black. Following the user's rule, this is reported
as context, not as a PRIMARY finding.

The **Mr. and Mrs. Moore (CR) and (CLY)** records at 39.145° N, -123.243° W
flag both **chromium** (green colorant) and **clay** at the same site —
chromium-bearing clay is unusual and interesting; this one would warrant
a closer look but again sits ~12 km east of PRIMARY.

## 0.2 NGMDB catalog — bbox query via MapView API

Endpoint discovered from MapView client JS:
`https://ngmdb.usgs.gov/connect/apiv1/mv/?llb=[lon1,lat1],[lon2,lat2]&format=json&page_size=N`

Across EXTENDED: 45 products of any kind. Of those, **15 fine-scale
(≤1:100,000)** geologic-map products:

### Covers PRIMARY directly

| id | year | scale | publisher | title |
|---|---|---|---|---|
| **68919** | 1976 | 1:24,000 | CDMG | Geologic factors in coastal zone planning, Russian Gulch to Buckhorn Cove (OFR 76-04). **Paper-only.** |
| 65909 | 1984 | 1:24,000 | CDMG | Geology and geomorphic features related to landsliding, Navarro NE quadrangle. Covers PRIMARY's southern edge. Paper-only. |

### EXTENDED context (modern, GIS-likely)

| id | year | scale | publisher | title |
|---|---|---|---|---|
| **111835** | 2021 | 1:24,000 | CGS | Preliminary geologic map of Redwood Valley 7.5' quadrangle |
| **110798** | 2020 | 1:24,000 | CGS | Preliminary geologic map of Ukiah 7.5' quadrangle |
| **114203** | 2022 | 1:24,000 | CGS | Preliminary geologic map of Elledge Peak 7.5' quadrangle |

These three modern CGS preliminary maps are all inland (Hwy 101 corridor),
not on the coast. They constrain the regional Franciscan geology and may
have downloadable GIS layers — needs probing in Phase 1.

### EXTENDED context (paper-only landslide series 1984 + others)

| id | year | scale | publisher | title |
|---|---|---|---|---|
| 65907 | 1984 | 1:24,000 | CDMG | Boonville NW (Bailey Ridge) — landslide |
| 65908 | 1984 | 1:24,000 | CDMG | Boonville SW (Philo) — landslide |
| 65910 | 1984 | 1:24,000 | CDMG | Navarro SE (Cold Spring) — landslide |
| 65911 | 1984 | 1:24,000 | CDMG | Point Arena — landslide |
| 65912 | 1984 | 1:24,000 | CDMG | Point Arena NE (Eureka Hill) — landslide |
| 45201 | 1995 | 1:12,000 | CDMG | Caspar Creek (just north of PRIMARY) |
| 46421 | 2001 | 1:24,000 | CDMG | Noyo River watershed (north of PRIMARY) |
| 63560 | 1991 | 1:6,000 | CDMG | Western Ukiah area landslide hazards |
| 327 | 1989 | 1:100,000 | USGS | Covelo 30×60' reconnaissance |
| 107702 | 2018 | 1:100,000 | USGS | Bartlett Springs fault zone |

Plus, at 1:250,000 (Phase 1 supporting):
- **#114542 (1988)** Bouguer **gravity** map of Santa Rosa quadrangle —
  directly useful for breaking magnetic ambiguity.
- **#114585 (1988)** **aeromagnetic** map of Santa Rosa quadrangle —
  complements the SIM 3188 northern-Coast aeromag we already have.
- 1960 Ukiah sheet (#336) and 1989 continental margin (#114331) cover PRIMARY.

## 0.3 California Geological Survey Mineral Land Classification

The CGS public ArcGIS services for MLC at
`gis.conservation.ca.gov/server/rest/services/CGS/MLC_Index/FeatureServer`
and `.../MineralLandClassification/MapServer` both return HTTP 499 "Token
Required". The public-facing maps at `maps.conservation.ca.gov/mineralresources/`
use auth.

A web-search check for "Mendocino County" + "Mineral Resource Zone" /
"MLC" found no Mendocino-specific MLC report. Known MLC studies are for
populated, aggregate-demand counties (Ash Meadows, Eagle Mountain, Kern,
Banning, Imperial). **There does not appear to be an MLC study for the
rural Mendocino coast.** No further action.

## Gate verdict

Using the original plan's gate language but applied to PRIMARY only:

- **MRDS in PRIMARY**: 0. *Gate not satisfied for the priors-first criterion.*
- **NGMDB ≤1:100k coverage of PRIMARY**: 1 paper-only OFR (#68919), partial
  southern coverage from #65909.
- **CGS MLC**: none.

Strict reading: **Yellow** for PRIMARY. The corridor is essentially
un-prospected, and only 50-year-old paper geology covers it directly.

Practical reading (with EXTENDED context): **Green-with-caveats**. We have
clear regional context — what kinds of mineralisation occur in the
surrounding Franciscan, what the modern CGS quad maps show inland, plus
1:250k aeromag + Bouguer gravity for the wider area, plus our SIM 3188
data on disk. We can build a useful multi-signal stack over PRIMARY using
the EXTENDED data to calibrate signal expectations, and *separately*
report what the data is doing in EXTENDED so the loud peripheral
signals are visible but don't push down PRIMARY thresholds.

## Next steps

Phase 1 begins now. Active scope:
- All Phase 1 layers fetched at EXTENDED extent.
- Phase 2 scoring runs **twice**: once with PRIMARY-internal normalisation
  (so subtle PRIMARY signals are ranked against PRIMARY itself, not
  against the Mn district) and once across EXTENDED. Both reported.
- The 2020–2022 modern CGS quad maps (Ukiah, Redwood Valley, Elledge Peak)
  are the first targets for "do they have GIS we can download?" — that
  capability would cascade into being able to ask CGS whether *coastal*
  quads (Mendocino, Albion, Elk) have unpublished GIS-ready preliminary
  versions too.

## Files written by Phase 0

- `data/raw/mrds_extended_ms_mrds_high.gml` (~36 features)
- `data/raw/mrds_extended_ms_mrds_low.gml` (~36 features)
- `data/raw/ngmdb_mapview_strict.json` (45 products)
- `data/raw/ngmdb_proddesc_68919.html`, `ngmdb_proddesc_65909.html`
- `data/derived/mrds_primary.csv`, `mrds_extended.csv`
- `data/derived/ngmdb_inventory.csv`
- `data/derived/mrds_manifest.json`, `ngmdb_manifest.json`
