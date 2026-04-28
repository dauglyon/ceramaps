# Project 02 — Elk River to Big River, Mendocino County

**Status: planning.** No data collected yet. This README is the plan.

## Goal

Identify candidate sources of **non-iron** ceramic raw materials in the
narrow coastal strip between Elk River (~39.13° N) and Big River (~39.30° N),
inland to roughly the ridge crest of the Coast Range. Targets are chosen
because they are useful to a ceramicist *and* potentially detectable from
open data — not because the brief said so.

Lessons from Project 01 are inverted into method:
- aeromagnetics is **supporting**, not primary;
- multiple independent signals must agree before a candidate is named;
- map scale matches target scale (no 1:750k for block-scale objects);
- "what could be there" is not a finding.

## Bounding box

| | longitude | latitude |
|---|---|---|
| west (offshore margin) | -123.85 | |
| east (inland, ridge ~10 km in) | -123.62 | |
| south (Elk) | | 39.130 |
| north (Big River mouth) | | 39.310 |

~25 km × 20 km. **Entirely inside** the SIM 3188 high-resolution survey
footprint (39.08–39.88° N) — so when we *do* use mag data, it's the new,
clean stuff. Project 01 was half outside that footprint and we didn't catch
it until late.

## Targets, in priority order

Each target lists the ceramic use, the rock association, and the
*detectable signature* across the data sources we plan to pull. Where a
signature is "—" the data type is uninformative for that target.

| Ceramic target | Useful as | Rock association | Mag | Gravity | Radiometric | Stream-sed geochem | Soil (SSURGO) | Spectral (ASTER/S2) | NGMDB quad | MRDS |
|---|---|---|---|---|---|---|---|---|---|---|
| Limestone (Ca) | whiting, body flux | exotic blocks in `KJfm` | low | **low** (ρ≈2.7) | low K/Th/U | Ca/Sr halo | high pH, calcic horizons | **carbonate index (ASTER B6/B8)** | mapped at 1:24k | "limestone" prospects |
| Mn-bearing chert (Mn) | purple/black colorant | ribbon chert in `KJfm` | — | low | — | **Mn / Fe-Mn anomaly** | — | red/black SWIR signature | "chert", "Mn" prospects | "manganese" prospects |
| Talc-altered serpentinite (Mg-Si) | steatite, cordierite body | sheared `um` | **low** (talc destroys magnetite) | high (ρ≈2.7) | low K | Mg/Cr/Ni halo | "serpentine soils" classified | **Mg-OH SWIR (ASTER B7/B6)** | "talc"/"steatite" units | **"talc"** in MRDS |
| Glaucophane schist (Na) | rare; novelty body | high-P blocks in `KJfm` | moderate | high | low | Na/Al not diagnostic at trace | — | blue color in field, hard to map remote | mapped as "schist" / "blueschist" | rare |
| Tourmaline-bearing rock (B) | low-fire glaze flux | hydrothermal alteration of `um`/contacts | — | — | — | B not in standard NGS sweeps | — | — | rare for this terrane | "tourmaline" or "boron" prospects |
| Chromite (Cr) | green colorant, refractory | accessory in `um` | high | high | low | Cr anomaly | "serpentine soils" | Fe³⁺ feature 0.55 µm | mapped where >1m thick | **"chromite"** prospects |

Iron-only targets are deliberately omitted from this list. A polygon that
"lights up everything" is treated as a red flag, not a confirmation —
that was the mistake in Project 01.

## Data sources

The strategy is to require **at least two independent signals** to flag a
candidate. Rough priority order:

### Tier A — primary
1. **USGS MRDS (Mineral Resources Data System).** Historic prospects and
   producing mines, queryable via mrdata.usgs.gov. Free CSV/JSON export.
   This is the *prior*: where someone has already noticed something.
   We will pull commodity = {limestone, manganese, talc, soapstone,
   chromite, tourmaline, magnesite, asbestos} clipped to the bbox.
   Source: https://mrdata.usgs.gov/mrds/
2. **USGS USMIN.** Newer, curated, deposit-focused database
   (https://www.usgs.gov/centers/gggsc/science/usmin-mineral-deposit-database).
   Cross-reference with MRDS.
3. **California Geological Survey — Mineral Land Classification (MLC).**
   CGS produces formal classifications for industrial minerals (limestone,
   sand, etc.) at the county scale. Mendocino County MLC reports — if
   they exist — would be definitive.
   Source: https://www.conservation.ca.gov/cgs/minerals
4. **NGMDB MapView for the Mendocino quadrangle and neighbours.** Pull
   any 1:24,000 or 1:62,500 geologic maps that cover the bbox so we
   actually have block-scale lithology. Source: https://ngmdb.usgs.gov/

### Tier B — geophysical context (multi-signal triangulation)
5. **USGS isostatic / Bouguer gravity anomaly grids.** Density contrast
   discriminates basalt+serpentinite (heavy) from limestone (medium) and
   chert (lighter). Pairs with mag to break the "is this knocker basalt
   or limestone?" ambiguity SIM 3188 can't answer.
   Source: https://mrdata.usgs.gov/gravity/
6. **USGS aeroradiometric (K/Th/U) grids** for California, where flown.
   Check coverage; if the bbox is covered, K-low + Th-low favours
   limestone or non-K rocks; high K can flag granitic/pegmatitic
   alteration.
   Source: https://mrdata.usgs.gov/sgmc/ and SGMC-affiliated layers.
7. **SIM 3188 aeromagnetic GeoTIFFs from Project 01** (already on disk).
   Used *narrowly*: to find magnetic *lows* within mapped `um` polygons
   (talc-altered candidates) and to map structural lineaments only. Not
   the lead signal.

### Tier C — geochemical
8. **USGS National Geochemical Database / NURE-HSSR stream sediment.**
   Trace-element analyses of stream sediments. Mn, Cr, Ni, Cu, Zn, Pb
   anomalies map into upstream catchments. The bbox is small enough that
   even a few sample points are useful.
   Source: https://mrdata.usgs.gov/ngdb/sed/
9. **USGS NGS (1980s national geochemical survey)** — companion to NGDB,
   sometimes finer-resolution.

### Tier D — surface mineralogy and ground truth
10. **USDA SSURGO / gNATSGO soil polygons.** Soil parent-material
    classifications in California explicitly tag *serpentine soils*,
    which is a free outcrop indicator for ultramafic. Calcic horizons
    flag carbonate-rich parents.
    Source: https://websoilsurvey.nrcs.usda.gov/
11. **Sentinel-2 / ASTER scenes** clipped to the bbox. ASTER B6/B8 ratio
    is a published carbonate index; B7/B6 picks up Mg-OH (talc, chlorite).
    Caveat: dense Mendocino vegetation will limit usefulness — outcrops
    may need to be identified from DEM relief and a vegetation mask
    first.
    Source: USGS EarthExplorer / GEE.
12. **3DEP 1 m LiDAR DEM** where flown for the Mendocino coast.
    Outcrop identification, structural lineaments, drainage extraction
    for stream-sediment catchment work.
    Source: https://apps.nationalmap.gov/

### Tier E — context
13. **California protected areas database (CPAD)** + parcel boundaries.
    Land status before any field-work suggestion is even drafted —
    state parks, conservation easements, tribal land, MPAs.

## Method outline

1. **Pull the priors** (Tier A). If MRDS already lists chromite or
   limestone in the bbox, those localities are the first candidates and
   the rest of the analysis is *validation*.
2. **Build a multi-signal stack** (Tiers B+C+D) clipped to the bbox in a
   common CRS (probably EPSG:26910, NAD83 UTM 10N, since most modern
   layers are NAD83).
3. **Per-target scoring**: for each target row in the table above,
   compute a binary "signature satisfied?" per data layer, then a
   per-cell composite score requiring ≥2 independent positive signals.
4. **Cross-check** every candidate against MRDS (existing prospect
   nearby?) and against Tier-A geology at 1:24k (does the polygon match?).
5. **Flag conflicts**: e.g. a magnetic high inside an `um` polygon is
   *evidence against* talc, even if other signals look favourable.
6. **Output**: a ranked CSV of localities with: target, score, supporting
   signals, MRDS match, land-status flag, notes.

## Known unknowns

- **Whether NURE/NGDB stream-sediment coverage actually includes this
  small bbox** at usable density. Likely sparse on the Mendocino coast.
  Will check first; if too sparse, downweight that signal.
- **Whether aeroradiometric data exists** for this bbox. The new SIM 3188
  flightline survey was magnetics-only. There may be older USGS gamma
  surveys; need to query mrdata.usgs.gov.
- **Vegetation cover.** Coastal redwood + Douglas-fir canopy will defeat
  most spectral mapping. The strip between Elk and Big River is heavily
  forested. Spectral signals will work mainly where outcrops are exposed
  (sea cliffs, road cuts, stream banks).
- **Whether MRDS has any prospects in this corridor at all.** If MRDS is
  empty for the bbox for ceramic-relevant commodities, that is itself a
  finding and would lead us to widen the bbox or move terranes.

## Risks and exits

- **Risk**: the bbox produces no candidates from any combination of
  signals.
  **Exit**: this is a legitimate negative result. Document it and either
  (a) widen the bbox along the Mendocino coast, or (b) move to a known
  productive terrane (Klamath ultramafics for Cr/talc; Sierra foothills
  pegmatites for Li/B; Mojave for borate). Project 01 already established
  that the Coastal Belt is structurally well-imaged but ceramic-poor;
  Project 02 stress-tests the smaller, better-data subset of that
  conclusion.
- **Risk**: the multi-signal scoring is dominated by serpentinite
  "lights everything up" as in Project 01.
  **Mitigation**: enforce the rule that magnetic *highs* inside `um`
  argue *against* talc. Bake that asymmetry into the scoring.

## Out of scope

- No Fe-only targets.
- No Vector-1-style "graywacke amplitude" framing.
- No analysis on data south of 39.08° N (where SIM 3188 high-resolution
  doesn't reach).
