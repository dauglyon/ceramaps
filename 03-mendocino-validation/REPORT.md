# Project 03 — Mendocino corridor validation: results

## TL;DR

Project 03 was an independent re-evaluation of Project 02. We audited
02's methodology, acquired data 02 didn't use, re-scored on the same
grid, and compared. Five findings of consequence:

1. **02's Bell Valley talc EXTENDED top — its strongest "validation"
   hit — is geologically wrong.** The same cell scores 0.93 in 02 and
   0.07 in 03 once the contradiction rule that 02's plan specified but
   never shipped is wired in (mag-high inside `um` argues *against*
   talc). Permutation significance test confirms: p=0.000 in 02's
   raster, p=0.81 (random) in 03's raster.
   See [`compare_talc_extended.png`](data/derived/figs/compare_talc_extended.png).

2. **02's PRIMARY talc top at (-123.724, 39.166) is weakened, and the
   relocated 03 top is NAMAG-driven, not LiDAR-driven.** Phase 4.3 LOO:
   drop NAMAG and the talc PRIMARY top moves yet again to a third cell.
   Both 02 and 03 talc PRIMARY claims are weakly grounded; OFR 76-04 is
   the missing source that could resolve them and was unobtainable.

3. **Mn_chert / limestone / blueschist candidates all hold up directionally
   (Spearman 0.88–0.97) but most demote to "weakened" under Phase 4.1
   weight perturbation.** Only `limestone primary` (92% stable),
   `blueschist primary` (84%), and `limestone extended` (80%) remain
   confidently confirmed. The Mn district itself sits at 68% — borderline.

4. **Sonoma cross-validation is a NEGATIVE result for the methodology's
   portability.** At 5 km radius, 03's top-100 cells get 0% MRDS hits
   while random cells get 7.5–16.5%. Mendocino EXTENDED top cells were
   ON the MRDS prospects (sub-km); Sonoma top cells are 8–25 km away.
   The methodology was implicitly tuned to Mendocino. Treat 03's
   coordinates as regional pointers, not pinpoints.

5. **Unsupervised clustering (Method B) puts 02/03's PRIMARY talc /
   Mn_chert / blueschist top candidates ALL in the same generic cluster
   6** (10k cells, 3239 in PRIMARY, 0 in mapped Franciscan). The
   per-target signatures are pulling anomalies out of an otherwise
   undifferentiated population. The Mn district vs its 03-north
   extension fall into DIFFERENT clusters (4 vs 2), suggesting they ARE
   geologically distinct.

## What was done

| phase | what | status |
|---|---|---|
| 0.1 | Methodology audit of 02 | done — see [02_AUDIT.md](02_AUDIT.md) |
| 0.2 | Data-provenance audit of 02 | done |
| 0.3 | Sensitivity probe (perturbed knobs) | done — 02 rankings are weight-stable but **percentile-fragile** |
| 1.1 | USGS NAMAG national magnetic compilation | done — Spearman 0.25 vs SIM 3188 |
| 1.2 | CGS Santa Rosa Bouguer 1988 | NEGATIVE — paper-only AND south of PRIMARY |
| 1.3 | CGS Santa Rosa aeromag 1988 | NEGATIVE — same as 1.2 |
| 1.4 | OFR 76-04 (1976, 1:24k) | NEGATIVE — paper-only confirmed |
| 1.5 | CGS modern preliminary quads | NEGATIVE — inland of PRIMARY |
| 1.6 | USGS 3DEP LiDAR (~10 m) | done — slope, hummock derived |
| 1.7 | Sentinel-2 spectral indices | done — most candidate footprints forested (NDVI 0.85+); only NW-corner candidate and Mn district extension are bare/sparse |
| 1.8 | NGDB geochem (sediment/rock/soil/conc) | NEGATIVE — sediment 0, rock 1 (no chemistry via WFS), soil ~0, conc 0 |
| 1.9 | BLM mining claims | done — 0 active, 3 closed Placer claims (HUDSONS PINE RIDGE, ALICE WONDER 1+2), all inland of PRIMARY |
| 1.10 | CGS landslide inventory (DC1+DC2) | done — 5888 features over EXTENDED |
| 2.1 | Method A reanalysis with NAMAG + LiDAR | done |
| 2.2 | Method B PCA + k-means clustering | done |
| 2.3 | Method C anomaly significance testing | done — 9 of 10 named anomalies p<0.05; Bell Valley talc EXT p=0.81 (random) |
| 3 | Pixel-wise compare 02 vs 03 + per-candidate verdicts | done |
| 4.1 | Weight perturbation (n=50, ±0.15) on 03 | done — top1-stable fractions 48–92% per target×scope |
| 4.2 | Sonoma cross-validation | done — methodology does not generalise at cell scale |
| 4.3 | Signal leave-one-out | done — talc PRIMARY shift is NAMAG-dependent; gravity is essential for low-density targets |
| 5 | Field-prep cards | done — 5 cards in [`data/derived/field_cards/`](data/derived/field_cards/INDEX.md) |
| 6 | This report | done |

## Phase 0 — audit summary

`02_AUDIT.md` documents 10 specific weaknesses in 02's methodology. The
most consequential:

- **`dist_to_um` is a constant inside PRIMARY** (32–64 km range, every
  PRIMARY cell roughly the same distance from the nearest mapped `um`).
  30% of 02's talc weight rests on a non-discriminating signal.
- **Three "independent" CGS distance signals (`um`, `melange`,
  `franciscan`) descend from the same 1:750k state map** — violates the
  plan's own independence rule. The plan asked for ≥2 independent
  signals; the code allowed 2 from the same source.
- **Contradiction rule never wired in.** 02's plan specified
  `mag-high inside um → -1` for talc; the code only weighted positively.
- **`p25_75` perturbation destroys 9 of 10 baseline rankings.** The
  percentile choice is the dominant arbitrary knob.

## Phase 1 — sources acquired

Independent of 02's data:

- **USGS NAMAG** (`magnetic.gxf.gz`, 11 MB) — Spearman 0.25 vs SIM 3188
  merged anomaly. Genuinely independent magnetic information over
  EXTENDED.
- **USGS 3DEP 1/3 arc-second DEM** (n40w124 2025-05-20 vintage,
  394 MB) — slope and hummock-index derived at ~10 m.
- **CPAD 2025b** (1414 polygons over EXTENDED) — for field-card land
  status.
- **BLM mining claims** (3 closed Placer claims, all inland) — historic
  alluvial Au interest, no bedrock claims relevant to PRIMARY.
- **CGS landslide inventory** (5888 features) — exposure-mask
  supplement for spectral analysis.
- **Sentinel-2 L2A 2024-10-03** (cloud-free MGRS 10SDJ) — NDVI, clay
  index (B11/B12), exposure mask.

Sources we couldn't acquire and what they would have changed:

- **OFR 76-04 (1:24k Russian Gulch–Buckhorn Cove, 1976)** — the only
  fine-scale geology over PRIMARY. NGMDB confirms paper-only.
  Without it, no claim about whether PRIMARY's talc cluster is over
  serpentinite or just over Quaternary cover can be settled.
- **CGS Santa Rosa Bouguer / aeromag 1988** — both paper-only AND south
  of PRIMARY. Wouldn't have helped PRIMARY anyway.
- **CGS modern 1:24k preliminary quads** — coverage is east of EXTENDED
  edge by 0–5 km, doesn't reach PRIMARY.

## Phase 2.1 — Method A reanalysis (signature-rules with new data)

Same 250 m grid as 02 (so pixel-wise comparison works). Same target
list except `Cu_fault_hosted` was dropped per audit recommendation 7.

| target | 03 signature changes vs 02 |
|---|---|
| talc | mag_residual → **NAMAG**, **add hummock HIGH (0.25)**, drop dist_to_um in PRIMARY (uninformative). **Contradiction rule wired in** (−0.5 if NAMAG > p75 inside `um`). |
| Mn_chert | mag_residual → NAMAG |
| limestone | mag_residual → NAMAG |
| blueschist | added slope HIGH (0.15) |

Pixel-wise score correlation between 02's rasters and 03's:

| target | scope | Spearman | Pearson | mean abs diff |
|---|---|---:|---:|---:|
| talc | primary | 0.697 | 0.721 | 0.128 |
| talc | extended | 0.615 | 0.727 | 0.099 |
| Mn_chert | primary | 0.878 | 0.873 | 0.045 |
| Mn_chert | extended | 0.893 | 0.896 | 0.061 |
| limestone | primary | 0.755 | 0.759 | 0.067 |
| limestone | extended | 0.724 | 0.746 | 0.091 |
| blueschist | primary | 0.946 | 0.961 | 0.053 |
| blueschist | extended | 0.967 | 0.971 | 0.050 |

Blueschist is essentially the same in 02 and 03 (signature unchanged
except slope addition). Talc agreement is weakest because both the
magnetic source and the signature changed.

## Phase 2.2 — Method B (unsupervised PCA + k-means)

PCA → 4 components (cumulative 83% variance), k-means k=8 on 50,234
finite cells. Cluster characterisation by mean signal values and
spatial overlap with mapped Franciscan / `um` / mélange:

- **Cluster 6** (10,243 cells; 3239 in PRIMARY, 0 in mapped Franciscan):
  "PRIMARY coastal forested terrain". Mean gravity +2 mGal, NAMAG −48 nT,
  slope 23°, hummock 13 m. **Contains the 02 PRIMARY talc top, 03 PRIMARY
  talc new top, Mn_chert PRIMARY top, AND blueschist PRIMARY top** — all
  four candidates fall in the same cluster.
- **Cluster 5** (4295 cells; 1773 in PRIMARY): "PRIMARY low-relief".
  Slope 3°, hummock 2 m. Contains the 03 limestone PRIMARY NW-corner
  candidate.
- **Cluster 4** (9637 cells; 5908 in mapped Franciscan; 0 in PRIMARY):
  "Franciscan inland". Contains 02's Mn district top.
- **Cluster 2** (3209 cells; 360 in Franciscan; 0 in PRIMARY): "lower-
  gravity Franciscan inland". Contains 03's Mn district north extension.

The two Mn district candidates fall into different clusters — this
suggests the 03 north extension is genuinely a distinct geological
population, not just an alternate ranking of the same area.

The four PRIMARY candidates falling into the same cluster is the more
sobering finding: **the per-target signatures are pulling cells out
of an otherwise homogeneous regional cluster**. Whether the signatures
are tracking real geology or projecting patterns onto noise is
difficult to settle without ground evidence.

## Phase 2.3 — Method C (anomaly significance)

Permutation test (n=1000 random 9×9 patches inside scope) for 9 named
anomalies on the relevant 02 or 03 score raster:

| anomaly | obs mean | obs percentile | p-value |
|---|---:|---:|---:|
| 02 talc primary | 0.640 | 93% | 0.005 |
| 03 talc primary new | 0.802 | 93% | 0.005 |
| 02 east-edge Mn_chert | 0.571 | 96% | 0.003 |
| 03 east-edge Mn_chert | 0.563 | 98% | 0.011 |
| 02 blueschist primary | 0.596 | 100% | 0.000 |
| 03 blueschist primary | 0.678 | 99% | 0.003 |
| **02 Bell Valley talc EXT** | 0.820 | 97% | **0.000** |
| **03 Bell Valley talc EXT** | 0.391 | 41% | **0.810** |
| 02 Mn district | 0.829 | 99% | 0.000 |
| 03 Mn district extension | 0.852 | 100% | 0.004 |

All anomalies are above-noise spatial features (p<0.05) **except** 03
Bell Valley talc EXTENDED, where the cells are statistically random
(p=0.81). The contradiction rule's effect on Bell Valley is not just
"score went down"; it's "spatial coherence was destroyed".

## Phase 3 — pixel-wise compare 02 vs 03 (same as before)

Per-candidate verdicts on 02's reported PRIMARY findings and EXTENDED
context, before any Phase 4 demotion:

| target | scope | 02 top-1 | 02 score | 03 score there | 03 percentile | Phase 3 verdict |
|---|---|---|---:|---:|---:|---|
| talc | primary | -123.724, 39.166 | 0.698 | 0.713 | 79.8 | weakened |
| talc | extended | Bell Valley | 0.926 | 0.108 | 2.8 | killed |
| Mn_chert | primary | -123.626, 39.196 | 0.640 | 0.573 | 99.4 | confirmed |
| Mn_chert | extended | Mn district | 0.889 | 0.859 | 99.6 | confirmed |
| limestone | primary | -123.626, 39.196 | 0.692 | 0.591 | 91.8 | confirmed |
| limestone | extended | Mn district | 0.851 | 0.805 | 99.5 | confirmed |
| blueschist | primary | -123.621, 39.309 | 0.604 | 0.689 | 99.7 | confirmed |
| blueschist | extended | -123.209, 39.481 | 0.899 | 0.837 | 98.1 | confirmed |

03 also surfaces NEW candidates 02 missed or under-ranked (selected):

| target | 03 top | 02 score there | 02 percentile there |
|---|---|---:|---:|
| talc primary | -123.744, 39.204 | 0.525 | 64 |
| Mn_chert extended | -123.386, 39.491 (Mn district +5 km N) | 0.717 | 96 |
| limestone primary | -123.799, 39.279 (NW corner) | 0.548 | 88 |
| limestone extended | -123.386, 39.491 | 0.590 | 88 |

## Phase 4 — robustness tests

### Phase 4.1 — weight perturbation (n=50 per target × scope)

| target × scope | top1 stable | mean top-5 jaccard | post-4.1 verdict |
|---|---:|---:|---|
| talc primary | 31/50 (62%) | 0.273 | weakened |
| talc extended | 25/50 (50%) | 0.120 | already killed |
| Mn_chert primary | 31/50 (62%) | 0.371 | weakened |
| Mn_chert extended | 34/50 (68%) | 0.475 | weakened (just below threshold) |
| limestone primary | 46/50 (92%) | 0.544 | **confirmed** |
| limestone extended | 40/50 (80%) | 0.542 | **confirmed** |
| blueschist primary | 42/50 (84%) | 0.506 | **confirmed** |
| blueschist extended | 24/50 (48%) | 0.264 | weakened |

Plan rule: <70% stable → demote to weakened. After Phase 4.1, only
three (target × scope) groups remain confidently confirmed: limestone
primary, limestone extended, blueschist primary.

### Phase 4.2 — Sonoma coast cross-validation

Held-out region (38.50–39.00° N, -123.85 to -123.10° W). Re-fetched
MRDS (60 ceramic-relevant records), CGS lithology + faults, NAMAG +
gravity. Built 03 Method A score (LiDAR not available for SONOMA;
substituted with no slope/hummock). Hit-rate at multiple radii:

| target | top-100 hit-rate by radius | random | lift (5 km) |
|---|---|---:|---:|
| talc | 0% (0.5 km) → 0% (5 km) → 100% (20 km) | 7.5% | **0** |
| Mn_chert | 0% (0.5 km) → 0% (5 km) → 100% (10 km) | 9.5% | **0** |
| limestone | n/a (0 records) | n/a | n/a |
| blueschist | 0% (0.5 km) → 0% (5 km) → 41% (10 km) → 100% (20 km) | 16.5% | **0** |

At ≤5 km, 03's top cells underperform random in Sonoma. Top-cell
distance to nearest relevant MRDS: Mn_chert 8 km, talc 17.6 km,
blueschist 24.4 km. Compare to Mendocino EXTENDED where 02's top cells
sit ON the MRDS prospects (within 100 m of Skagg's Springs).

**The methodology does not transfer at cell scale.** The Mendocino
"top scores land on MRDS dots" pattern is a regional alignment that
doesn't generalise to Sonoma — likely because Sonoma's ceramic-relevant
prospects are in different host rocks (Mayacamas volcanics, not
Franciscan). 03's PRIMARY coordinates should be treated as regional
pointers, not pinpoints.

### Phase 4.3 — signal leave-one-out

For each input signal dropped in turn, does the baseline 03 top-1 stay
in the top-10?

| signal dropped | talc primary | Mn_chert primary | limestone primary | blueschist primary | talc extended | Mn_chert extended | limestone extended | blueschist extended |
|---|---|---|---|---|---|---|---|---|
| gravity | ✓ stays | ✗ moves | ✗ moves 7 km | ✓ stays | ✗ moves | ✗ moves 14 km | ✗ moves 14 km | ✓ stays |
| **NAMAG** | **✗ moves 6 km SW** | ✓ stays | ✗ moves | ✓ stays | ✗ moves | ✗ moves 1 km | ✗ moves 14 km | ✓ stays |
| hummock | ✓ stays (top-5 jacc 0) | ✓ stays | ✓ stays | ✓ stays | ✓ stays | ✓ stays | ✓ stays | ✓ stays |
| slope | ✓ stays | ✓ stays | ✓ stays | ✓ stays | ✓ stays | ✓ stays | ✓ stays | ✗ moves |

Headlines:

- **The talc PRIMARY shift from 02's top to 03's new top is
  NAMAG-dependent, not hummock-dependent.** Drop NAMAG and the talc
  PRIMARY top moves to a third cell at (-123.719, 39.144). LiDAR
  hummock fine-tunes within the cluster; it doesn't drive the
  relocation.
- **Gravity is essential for low-gravity targets** (Mn_chert, limestone,
  blueschist EXTENDED). Drop it and tops move 7–14 km.
- **Slope and hummock are decorative**: they affect within-cluster
  ranking but don't move top-1 cells.

## Phase 5 — field cards

Five field cards generated for confirmed and weakened candidates:
[`data/derived/field_cards/INDEX.md`](data/derived/field_cards/INDEX.md).
Each card includes: location, supporting/contradicting signals,
narrative, what to look for in outcrop, sample plan, CPAD land status,
nearest BLM claim, nearest MRDS, and an inset map showing roads /
land status / lithology.

| id | target | scope | verdict | land status |
|---|---|---|---|---|
| [blueschist_primary_east_edge](data/derived/field_cards/blueschist_primary_east_edge.md) | blueschist | primary | confirmed_strong | check card |
| [limestone_primary_nw_corner](data/derived/field_cards/limestone_primary_nw_corner.md) | limestone | primary | confirmed | check card |
| [Mn_chert_primary_east_edge](data/derived/field_cards/Mn_chert_primary_east_edge.md) | Mn_chert | primary | weakened | private/unprotected |
| [talc_primary_03_new](data/derived/field_cards/talc_primary_03_new.md) | talc | primary | exploratory | check card |
| [Mn_district_skaggs_plus_extension](data/derived/field_cards/Mn_district_skaggs_plus_extension.md) | Mn_chert + limestone | extended | confirmed | check card |

Bell Valley and 02's PRIMARY talc top are not field-carded —
killed and weakened-then-superseded respectively.

## Generated maps and figures

All under `data/derived/`. Each compare-map shows 02 score (left), 03
score (middle), 03 − 02 difference (right), with both top-5 lists
overlaid.

- **Phase 3 comparison maps**:
  [talc primary](data/derived/figs/compare_talc_primary.png),
  [talc extended](data/derived/figs/compare_talc_extended.png),
  [Mn_chert primary](data/derived/figs/compare_Mn_chert_primary.png),
  [Mn_chert extended](data/derived/figs/compare_Mn_chert_extended.png),
  [limestone primary](data/derived/figs/compare_limestone_primary.png),
  [limestone extended](data/derived/figs/compare_limestone_extended.png),
  [blueschist primary](data/derived/figs/compare_blueschist_primary.png),
  [blueschist extended](data/derived/figs/compare_blueschist_extended.png).
- **Phase 5 field-card insets**: per-card `.png` next to the `.md` file.

Numerical outputs:
- `audit_sensitivity.csv`, `audit_top5_lists.csv` — Phase 0.3
- `score_correlation.csv` — Phase 3
- `comparison_table.csv` — Phase 3 verdicts
- `score03_summary.csv`, `candidates03.csv` — Phase 2.1
- `clusters_manifest.json`, `clusters_extended.tif` — Phase 2.2
- `significance_tests.json` — Phase 2.3
- `robustness_weights.csv`, `robustness_loo.csv` — Phase 4.1, 4.3
- `crossval_sonoma_hitrate.csv` — Phase 4.2
- `mag_independence_probe.json` — NAMAG vs SIM 3188

## Verdict on Project 02

Reading audit + Phase 3 + Phase 4 together:

**Where 02 was right** — the regional patterns. The Mn district north of
PRIMARY is a real ceramic-relevant target. The east-edge convergence at
-123.62° W in PRIMARY is a real signal of inland Franciscan extending
under cover. PRIMARY is largely Quaternary cover with limited
fine-scale geology evidence.

**Where 02 was wrong** — Bell Valley talc EXTENDED (the methodology's
strongest "validation" hit) is the candidate that most directly fails
the geological test the methodology itself called for. The
contradiction rule was specified, written into the plan, and never
shipped. Magnetic-high inside `um` is the textbook anti-talc
fingerprint; 02's top EXTENDED talc cell sits exactly there.

**Where 02 was rank-fragile** — Phase 0.3 showed `p25_75` destroys 9
of 10 baseline rankings. Phase 4.1 weight-perturbation on 03 confirms
that 5 of 8 (target × scope) groups are also weight-fragile (top1
stable in <70% of perturbations). The candidates that survive both
weight-perturbation AND independent-data substitution are: limestone
primary, limestone extended, blueschist primary. Everything else is
rank-fragile within an otherwise-real region.

**Where 02 over-claimed validation** — the "EXTENDED top scores land on
MRDS dots" finding is a Mendocino-specific regional alignment that
does not transfer. Sonoma cross-val: top cells are 8–25 km from
nearest relevant MRDS, while random cells achieve 7.5–16.5% hit-rates
at 5 km radius. The methodology does not generalise at cell scale.

The honest summary: 02 identified real *regions* and one
geologically-impossible candidate. 03 confirms the regions, kills the
impossible candidate, demotes most cells from "confirmed" to "weakened",
and surfaces three new candidates of comparable confidence.

## What we still don't know

- Whether the talc PRIMARY cluster (any of it) is over actual
  serpentinite vs. Quaternary cover. **OFR 76-04 is the missing data**
  and was unobtainable.
- Whether 03's NW-corner limestone candidate at (-123.799, 39.279) is
  over actual carbonate. Sentinel-2 shows it's bare/sparse-vegetation
  (NDVI 0.36) — the only candidate where spectral can speak — but
  Sentinel-2's broad B11/B12 SWIR can't distinguish carbonate from
  clay reliably. ASTER would be needed for confirmation.
- Whether the Mn district extension (~5 km north of 02's top) is a
  real prospect or an artifact. Method B clusters it differently from
  the original district, suggesting it IS distinct, but no MRDS records
  exist there.
- Whether the talc PRIMARY shift to (-123.744, 39.204) is geological
  or magnetic-source-specific noise. Phase 4.3 LOO showed the cell is
  NAMAG-dependent.

## What this is not

- Not a field campaign. Every output is desk-scale.
- Not a verdict on the methodology in the abstract. The audit, Phase 3
  comparison, and Phase 4.2 cross-val apply only to this corridor.
  Phase 4.2 says the methodology does not generalise to Sonoma; it
  could generalise to other Franciscan corridors (Marin, San Mateo)
  but that wasn't tested.
- Not blind to 03's own assumptions. 03 added LiDAR hummock without
  field validation. The contradiction rule penalty value (−0.5) is
  author-set, not tuned. Both could be wrong.

## Files written by Project 03

```
03-mendocino-validation/
├── 02_AUDIT.md                                       Phase 0 audit
├── REPORT.md                                         this file
├── scripts/
│   ├── audit_02_methodology.py                       Phase 0.3
│   ├── fetch_namag.py                                Phase 1.1
│   ├── fetch_lidar_3dep.py                           Phase 1.6
│   ├── fetch_sentinel2_spectral.py                   Phase 1.7
│   ├── fetch_ngdb_sediment.py                        Phase 1.8
│   ├── fetch_blm_claims.py                           Phase 1.9
│   ├── fetch_landslides.py                           Phase 1.10
│   ├── probe_mag_independence.py                     Phase 2 NAMAG vs SIM 3188 probe
│   ├── score03_method_a.py                           Phase 2.1
│   ├── score03_method_b.py                           Phase 2.2 PCA + k-means
│   ├── significance_tests.py                         Phase 2.3
│   ├── compare_02_vs_03.py                           Phase 3
│   ├── comparison_maps.py                            Phase 3 figures
│   ├── robustness_tests.py                           Phase 4.1 + 4.3
│   ├── crossval_sonoma.py                            Phase 4.2
│   └── field_cards.py                                Phase 5
└── data/{raw,derived,derived/figs,derived/field_cards}/
```

## Recommendations to Project 04 (if any)

If a fourth project is justified, in priority order:

1. **Get OFR 76-04**. Direct CGS Publications request, mail order. The
   talc PRIMARY question cannot be honestly resolved without it.
2. **ASTER L1T SWIR over the NW-corner limestone candidate
   at (-123.799, 39.279)**. This is the only candidate where spectral
   can plausibly resolve mineralogy (sparse vegetation per
   Sentinel-2). ASTER's narrow SWIR bands separate carbonate from clay
   reliably; Sentinel-2's broad B11/B12 cannot.
3. **Field-visit the Mn district**. The most actionable confirmed
   finding in 02 + 03. Per-prospect dossier: status, accessibility,
   ceramic-grade Mn assays. The 03 north extension at
   (-123.386, 39.491) gets walked too.
4. **Test methodology on a different Franciscan corridor** before
   trusting it for new ground. Phase 4.2 showed Sonoma fails; it's
   open whether Marin, San Mateo, or Diablo Range Franciscan would
   work. If they do, the methodology is a Franciscan-specific tool. If
   they don't, it's a Mendocino-specific tool.
5. **Drop talc as a target** until OFR 76-04 is in hand. Both 02 and 03
   talc claims are too weakly grounded.
