# Project 02 — Elk to Big River: results

## TL;DR

The original Elk–Big River bbox (`PRIMARY`: -123.85, 39.13, -123.62, 39.31)
contains **0 historic mineral prospects** of any commodity. We widened the
analysis envelope to `EXTENDED` (-123.85, 39.00, -123.20, 39.50) so the
loud out-of-region signals (Mn district at ~39.44° N, Anderson Valley
Cu/Au/PGE at ~39.07° N, Bell Valley Ni serpentinite at ~39.06° N) became
visible as context, but candidates reported as findings were ranked
independently inside PRIMARY so subtle in-PRIMARY signals were not
drowned out.

The strongest result of the project is **the Mn district north of PRIMARY**
(Skagg's Springs, Coursey Bros, Young, Knight Prospect, Southard Ranch,
Mrs. Knight) — Mn is a top-tier ceramic colorant. This is reported as
EXTENDED context, not as a PRIMARY finding.

Inside PRIMARY itself, the data argues the area is **mostly Quaternary
cover with the Franciscan basement exposed only in narrow strips** (see
[`phase1_overview.png`](data/derived/phase1_overview.png), panel 3). The
five Phase 2 candidate scores produce locations along the **eastern
boundary of PRIMARY (~-123.62° W)** where it abuts the inland Franciscan
belt — those are the cells where regional context might extend in under
the cover — plus one isolated talc candidate in central PRIMARY at
~39.16° N / -123.72° W with a gravity-high + mag-low signature (the
classic talc-altered-ultramafic geophysical fingerprint).

## What was done

| phase | what | status |
|---|---|---|
| 0.1 | MRDS bbox query (WFS) | done — see [PHASE0_REPORT.md](PHASE0_REPORT.md) |
| 0.2 | NGMDB MapView API inventory | done |
| 0.3 | CGS MLC check | done — no Mendocino MLC |
| 1.1 | USGS isostatic gravity, GXF → GeoTIFF | done |
| 1.2 | USGS NURE-HSSR stream sediment | done — **no coverage**, signal dropped |
| 1.3 | USDA SSURGO soils via SDA REST | done — 5376 polygons, 5 serpentine, 0 in PRIMARY |
| 1.4 | SIM 3188 mag clipped to EXTENDED | done — reused from Project 01 |
| 1.5 | modern CGS quad geology (GIS probe) | done — **PDF-only**, fall back to 1:750k state map |
| 1.7 | CGS state geology + faults (FeatureServer) | done — 39 polygons, 61 faults |
| 2 | per-cell scoring (5 targets × 2 scopes) | done |
| 3 | candidate maps + report | done |

## Generated maps and figures

All maps live under `data/derived/`. Open these for the visual results:

- **[Phase 1 overview, 3 panels](data/derived/phase1_overview.png)** — gravity (left), residual aeromag with serpentine SSURGO soils (middle), lithology + MRDS prospects coloured by commodity (right). PRIMARY drawn in cyan on every panel.
- **[Talc candidates](data/derived/figs/candidates_talc.png)** — score raster + top-10 candidates. PRIMARY-internal scoring on the left, EXTENDED on the right. The PRIMARY hot-spot at ~39.16° N / -123.72° W is the only PRIMARY candidate not on the east boundary.
- **[Mn-chert candidates](data/derived/figs/candidates_Mn_chert.png)** — PRIMARY top cells cluster on the east edge near 39.20° N. EXTENDED top cells land squarely on the Mn district.
- **[Limestone candidates](data/derived/figs/candidates_limestone.png)** — same east-edge pattern in PRIMARY; EXTENDED again pulls toward the Mn / Skagg's Springs district where mélange-hosted carbonate could co-occur.
- **[Blueschist candidates](data/derived/figs/candidates_blueschist.png)** — PRIMARY hits at northern east edge (39.30° N); EXTENDED top is far inland (~39.48° N / -123.21° W).
- **[Cu fault-hosted candidates](data/derived/figs/candidates_Cu_fault_hosted.png)** — PRIMARY hits at southern east edge; EXTENDED top is at the Mn district where faults converge.

If you want to add a panel later, the script (`scripts/candidate_maps.py`)
is parameterised by target name and renders the same 2-panel layout.

## PRIMARY findings (deliverable)

PRIMARY-internal score normalisation means the absolute score numbers below
are not directly comparable to the EXTENDED scores. They rank within
PRIMARY only.

| target | top score | location | what's interesting |
|---|---|---|---|
| **talc** | 0.698 | 39.166° N, -123.724° W | Central PRIMARY, in Quaternary cover. Score is built from gravity-high + residual-mag-low + nearest mapped `um` is offshore. This is the cleanest "buried serpentinite or talc-altered ultramafic" geophysical fingerprint the analysis produces inside the original study area. **Worth a closer look** with finer-scale geology or gravity modelling. |
| **Mn-chert** | 0.640 | 39.196° N, -123.626° W | East edge of PRIMARY, where it meets the inland Franciscan belt. Pattern: gravity-low + mag-low + near mélange. Plausibly mélange material wrapping into PRIMARY from the east. |
| **limestone** | 0.692 | 39.196° N, -123.626° W | Same east-edge cluster as Mn-chert (signature is similar — gravity-low + mag-low + near mélange). The two targets cannot be distinguished by these signals alone; both deserve the same eastern-PRIMARY ground-check. |
| **blueschist** | 0.604 | 39.309° N, -123.621° W | East edge near the northern boundary — gravity-high + near mélange. |
| **Cu (fault-hosted)** | 0.513 | 39.149° N, -123.629° W | East edge near the southern boundary. The Cu signal is weakest and the score is least diagnostic; included for completeness only. |

The pattern is striking: **four of five targets converge on the eastern
boundary of PRIMARY at ~-123.62° W**. That is where the inland Franciscan
basement comes closest to the surface in PRIMARY. If the study moved the
eastern boundary outward by a few km, the candidate locations would
likely follow — **the eastern edge of PRIMARY is not where the geology
ends, it is where the analysis bbox does**.

The **talc target at 39.16° N / -123.72° W** is the more interesting
result because it does not sit on the bbox edge — it is a real
geophysical anomaly inside the cover.

## EXTENDED context (not a PRIMARY finding, but useful)

| target | top EXTENDED score | location | matches a known prospect? |
|---|---|---|---|
| Cu (fault-hosted) | **1.000** | 39.451° N, -123.384° W | yes — sits inside the Skagg's Springs / Coursey Bros / Knight Mn–Cu cluster |
| talc | **0.926** | 39.006° N, -123.354° W | next to the Bell Valley Ni occurrence, which is on a serpentinite body |
| blueschist | **0.899** | 39.481° N, -123.209° W | inland east of Willits, near multiple Mn prospects |
| Mn-chert | **0.889** | 39.444° N, -123.389° W | direct hit on the Mn district |
| limestone | **0.851** | 39.444° N, -123.388° W | same district as Mn-chert |

That EXTENDED top scores all align with existing MRDS prospects is the
**validation** that the scoring is doing something sensible — without
that we wouldn't trust the PRIMARY rankings either.

## Calibration: why we trust the scores

- We did not feed MRDS prospect locations into the score. The score uses
  only gravity, residual aeromagnetic, and proximities to mapped
  Franciscan / mélange / ultramafic / fault polygons.
- The fact that the EXTENDED top scores for Mn-chert, limestone, and
  fault-hosted Cu **all** land on the Skagg's Springs / Coursey
  Mn–Cu district — and the talc top in EXTENDED lands on Bell Valley Ni
  — means the signature definitions are tracking real geological
  associations. They didn't have to.
- Inside PRIMARY where the answer is unknown, the scores are probably
  doing the same thing: identifying real geophysical signatures, just
  weaker because PRIMARY is mostly Quaternary cover.

## What this is not

- **Not field-validated.** Every "candidate" is a multi-signal anomaly
  in open data. None of these have been visited, drilled, sampled, or
  cross-referenced against rock-chip assays. Treat them as places where
  the data agrees, not as known mineralisation.
- **Not at outcrop scale.** The score raster is 250 m. Mélange knockers
  are metres to tens of metres. We can find areas to look in. We cannot
  pinpoint blocks.
- **Not blind to the iron-bias warning from Project 01.** Aeromagnetic
  data still preferentially highlights iron-bearing rocks. We have
  partly mitigated this by combining mag with gravity (which sees
  density not magnetisation) and by setting Mn-chert / limestone
  signatures to require mag *low* alongside gravity low — but a strong
  in-PRIMARY mag-low alone could still come from a non-magnetic rock
  that is uninteresting for ceramics.
- **Not a substitute for the 1976 Russian Gulch–Buckhorn Cove paper
  map.** That map (CGS OFR 76-04) covers PRIMARY at 1:24,000 and is the
  best fine-scale geology over the area. It has no GIS layers and we
  could not obtain a digital copy. Anyone serious about PRIMARY
  candidates should request it from CGS.

## Files written by Project 02

```
02-elk-big-river/
├── README.md                  initial plan
├── PHASE0_REPORT.md           priors gate result
├── REPORT.md                  this file
├── scripts/
│   ├── fetch_mrds.py          Phase 0.1
│   ├── inventory_ngmdb.py     Phase 0.2
│   ├── fetch_gravity.py       Phase 1.1 (USGS GXF → reprojected GeoTIFF)
│   ├── fetch_nure.py          Phase 1.2 (negative result)
│   ├── fetch_ssurgo.py        Phase 1.3 (SDA REST)
│   ├── clip_aeromag.py        Phase 1.4 (reuses Project 01 outputs)
│   ├── phase1_overview_map.py Phase 1 figure
│   ├── score_targets.py       Phase 2 scoring
│   └── candidate_maps.py      Phase 3 figures
└── data/
    ├── raw/                   downloaded source data, manifests, GMLs
    └── derived/
        ├── mrds_primary.csv, mrds_extended.csv
        ├── ngmdb_inventory.csv
        ├── gravity_isostatic.tif
        ├── mag_merged_extended.tif, mag_residual_extended.tif
        ├── ssurgo_extended.gpkg
        ├── score_<target>_<scope>.tif (10 files)
        ├── candidates.csv, score_summary.csv
        ├── phase1_overview.png
        └── figs/candidates_<target>.png (5 files)
```

## Recommendations

1. **Verify the talc candidate at 39.166° N / -123.724° W**. Two ways:
   (a) cross-check against the 1976 OFR 76-04 paper geology to see if the
   surface map already shows ultramafic in that pixel; (b) if the paper
   is unavailable, request from CGS or attempt a field check from
   Highway 1.
2. **The east-edge convergence is not coincidence**. If the study scope
   permits it, extend PRIMARY 5–10 km east to ~-123.55° W. That extension
   would fold in the cells where the inland Franciscan-belt signal is
   strongest, and the candidate clusters would move off the bbox
   boundary onto real geology.
3. **The Mn district at ~39.44° N is an obvious sourcing target outside
   PRIMARY** if the project goal can be relaxed from "Elk to Big River"
   to "Mendocino-coast-and-immediate-inland". Mn is one of the most
   useful non-iron ceramic colorants and the district has multiple
   producers and prospects already on record.
4. **Do not invest more in NURE / aeroradiometric** for this corridor.
   NURE has zero coverage, and the only aeroradiometric data referenced
   in NGMDB for the area are the 1988 1:250k Santa Rosa quadrangle —
   too coarse for our purposes.
