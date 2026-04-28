# 02_AUDIT — forensic review of Project 02

This document is the Phase 0 deliverable of Project 03. It exists because
Project 02 (`02-elk-big-river/`) shipped a five-target candidate list whose
methodology, weights, and percentile choices were never audited. The
audit's purpose is not to discredit 02 — it produced a real `candidates.csv`
and a real `score_summary.csv` — but to identify which of 02's claims are
robust and which are fragile artifacts of arbitrary choices, so that
Project 03's independent reanalysis (Phases 1+) targets the right things.

The audit has three parts:

- **0.1 Methodology audit** — what 02 actually computed.
- **0.2 Data-provenance audit** — what 02 fed into the methodology.
- **0.3 Sensitivity probe** — how much 02's rankings depend on author
  choices that could easily have been different.

A "Claims to test" section at the end converts the audit findings into a
priority order for Phase 1 data acquisition.

---

## 0.1 Methodology audit

Source under audit: `02-elk-big-river/scripts/score_targets.py` against
the spec in `02-elk-big-river/README.md` (the project plan).

### What 02 computed

Per cell on a 0.0025° (~280 m) grid spanning EXTENDED:

```
score = sum_{signals} weight_i * normalised_value_i
```

with two normalisation modes:

- `percentile_norm(arr, mask, low_pct=10, high_pct=90)` for raster signals.
  Linear stretch: `(value - p10) / (p90 - p10)`, clipped to `[0, 1]`.
  For "low"-direction signals, the stretch is then inverted as `1 - x`.
- `near_norm(distance, mask, far_pct=90)` for distance signals.
  `1 - clip(distance / max(p90_distance, cell_m), 0, 1)`. So the cell
  closest to the feature gets ~1.0; cells beyond p90 of in-mask
  distances get 0.

The output GeoTIFF is `np.where(mask, score, np.nan)` — every cell inside
the scope gets a score even if individual signals were NaN at that cell
(in which case those signals contribute 0).

### Per-target signal definitions (verbatim from `score_targets.py`)

| target | signal | direction | weight |
|---|---|---|---|
| talc | gravity | high | 0.30 |
| talc | mag_residual | low | 0.30 |
| talc | dist_to_um | near | 0.30 |
| talc | dist_to_fault | near | 0.10 |
| Mn_chert | gravity | low | 0.30 |
| Mn_chert | mag_residual | low | 0.20 |
| Mn_chert | dist_to_melange | near | 0.30 |
| Mn_chert | dist_to_franciscan | near | 0.20 |
| limestone | gravity | low | 0.30 |
| limestone | mag_residual | low | 0.30 |
| limestone | dist_to_melange | near | 0.40 |
| blueschist | gravity | high | 0.40 |
| blueschist | dist_to_melange | near | 0.40 |
| blueschist | dist_to_fault | near | 0.20 |
| Cu_fault_hosted | dist_to_fault | near | 0.50 |
| Cu_fault_hosted | dist_to_franciscan | near | 0.30 |
| Cu_fault_hosted | mag_merged | high | 0.20 |

All weights are author-set, never validated.

### Drift between plan and code

The `02-elk-big-river/README.md` plan called for **two scoring rules** that
`score_targets.py` does not implement:

1. **Contradiction rule.** Plan: "for each signal that the target's
   signature row says is informative, evaluate satisfied / not /
   contradicted: satisfied → +1, contradicted (e.g., mag-high inside `um`
   for talc) → -1, missing or not-informative → 0." Code: only positive
   weighted contributions; no contradiction term, no negative weights, no
   penalty mask. The talc penalty for "magnetic high inside `um`" — the
   classic anti-talc fingerprint — was specified but never wired in.

2. **Independence requirement.** Plan: "a candidate must have ≥2
   *independent* satisfied signals AND no contradicting signals to be
   reported." Code: ranks all cells by raw score; never checks whether
   the supporting signals come from independent classes. In particular,
   `dist_to_um`, `dist_to_melange`, `dist_to_franciscan`, and
   `dist_to_fault` all derive from the same 1:750k CGS layer, so a cell
   that scores high on (say) Mn_chert via `dist_to_melange` AND
   `dist_to_franciscan` is rewarded twice for one independent piece of
   evidence.

### Signals that are uninformative inside PRIMARY

Both effects below are direct consequences of running a 250 m scoring grid
on top of a 1:750k geology map.

- **`dist_to_um`** in PRIMARY: min/median/max = **32 / 48 / 64 km**.
  Every PRIMARY cell is at least 32 km from the nearest mapped `um`
  polygon. The `near_norm` then divides by p90 of those PRIMARY-internal
  distances, which gives every PRIMARY cell a score in a narrow band
  around `1 - 0.6` ≈ 0.4. The signal contributes 0.30 of the talc weight
  but adds approximately the same value to every cell. **The 30% talc
  weight on `dist_to_um` is effectively a cell-uniform bias**, not a
  ranking signal, inside PRIMARY.
- **`dist_to_fault`** in PRIMARY: min/median/max = **14 / 25 / 38 km**.
  Same problem: the closest PRIMARY cell to a mapped fault is 14 km
  away. The signal does discriminate weakly (the south-eastern PRIMARY
  cells are nearer to inland faults), but the dynamic range is small.

Inside EXTENDED these signals do meaningful work — `um` polygons exist
inside EXTENDED at Bell Valley (39.06° N) and others. **02's scoring
methodology is healthy in EXTENDED but partially blind in PRIMARY**, and
the PRIMARY scoring is therefore driven primarily by `gravity` and
`mag_residual` despite the weights suggesting otherwise.

### Signature definitions worth questioning

- **talc**: gravity-high + mag-low + near-um is the classic talc-altered
  ultramafic fingerprint, but the talc-alteration mechanism *consumes*
  magnetite, so the magnetic signature should be *low inside an um body*,
  not just generically low. The `mag_residual` signal in 02 is not
  conditioned on um — a low magnetic anomaly anywhere registers as
  "talc-like", including over Quaternary cover that has nothing to do
  with talc.
- **Cu_fault_hosted**: the signature is essentially "near a fault inside
  Franciscan with mag-high". 02's own report flags this as "weakest …
  least diagnostic; included for completeness only". The audit
  concurs — the 0.50 weight on `dist_to_fault` alone makes this an
  unweighted-distance map.
- **blueschist**: "gravity high + near melange + near fault". Blueschist
  knockers in mélange are metres- to tens-of-metres-scale objects; a
  250 m grid cannot resolve them. The blueschist signature is therefore
  picking out *regions where they could occur*, not blocks that exist.

---

## 0.2 Data-provenance audit

The signals fed into 02's score grid:

### `gravity_isostatic.tif`

- **Source**: `https://mrdata.usgs.gov/gravity/` — USGS isostatic gravity
  compilation, GXF format (`isograv.gxf.gz`).
- **Native projection**: NAD27 / Albers Equal-Area Conic DDS-9.
- **Native resolution**: ~2 km cell size (CONUS-scale grid). Sampled at
  station-density-dependent points then interpolated; the Mendocino
  coast is in a region of historically sparse station coverage.
- **Reprojected to**: WGS84, ~1.1 km grid (0.01°) over EXTENDED+10 km pad.
  Then bilinearly resampled to 0.0025° (~280 m) at score time — but the
  upsampling does not add information; the underlying signal is still
  effectively ~2 km.
- **Limitation**: PRIMARY pixels are **interpolated**, not measured. The
  gravity-high anomaly that drives 02's PRIMARY talc candidate at
  39.166° N could be a real density contrast or could be an artifact of
  station-poor interpolation. The 1988 Santa Rosa 1:250k Bouguer gravity
  (NGMDB #114542) is an independent compilation that should be
  cross-checked — see Phase 1.2.

### `mag_residual_extended.tif` and `mag_merged_extended.tif`

- **Source**: USGS SIM 3188 (Northern California aeromag compilation,
  2014). Project 01 reprocessed sheets 1b (merged anomaly) and 2
  (residual anomaly) into UTM 10 NAD27 GeoTIFFs after fixing the
  .e00 row-padding bug. 02 reprojected those to WGS84 / 0.0025°.
- **Native survey vintage**: SIM 3188 stitches flightlines from multiple
  older surveys. The flightlines covering PRIMARY are largely 1960s-era
  surveys at ~1.6 km (1-mile) flight-line spacing. Effective ground
  resolution is closer to 1.6 km than the 200 m grid suggests.
- **Limitation**: single-vintage, single-compilation. Never
  cross-checked against the 1988 Santa Rosa 1:250k aeromagnetic map
  (NGMDB #114585) — see Phase 1.3.

### `cgs_lithology_extended.geojson`

- **Source**: CGS Geologic Map of California FeatureServer.
- **Native scale**: 1:750,000.
- **Implied positional accuracy**: ~1 km (rule-of-thumb 1 mm at map
  scale). The 250 m scoring grid implies a precision the input data
  doesn't support.
- **Coverage of EXTENDED at the working grid**: 6568 of 52,000 cells
  flagged Franciscan (12.6%). Only 29 cells are flagged `um`. Only 14
  cells are flagged `KJfm` (mélange). The mapped polygons are tiny
  spots on a 1:750k product.
- **Limitation**: 02's distance-to-X signals are essentially distances
  to a handful of pixels on a coarse map. OFR 76-04 (1976, 1:24k)
  covers PRIMARY directly but 02 left it as paper-only — see Phase 1.4.

### `cgs_faults_extended.geojson`

- **Source**: same CGS FeatureServer, faults layer.
- **Limitation**: same 1:750k scale; ~61 fault traces across EXTENDED;
  mapping selectively shows major regional faults and may miss
  smaller-scale structures relevant to Cu vein-hosting.

### `ssurgo_extended.gpkg`

- **Source**: USDA Soil Data Access REST POST.
- **Use in 02**: visual overlay only (serpentine-tagged soils on Phase 1
  overview map). Not used in score grid.

### `mrds_extended.csv`

- **Source**: USGS MRDS WFS 2.0; fetched `2026-04-28T03:34:40Z`.
- **Use in 02**: qualitative validation only ("EXTENDED top scores land
  on MRDS dots"). Never used as a quantitative cross-check.

### NURE-HSSR

- **Source**: USGS NURE WFS at `mrdata.usgs.gov/services/wfs/nuresed`;
  fetched `2026-04-28T03:49:20Z`.
- **Result**: 0 records inside EXTENDED; signal dropped from scoring.
  No alternative geochemistry source explored. NGDB (USGS National
  Geochemical Database) is a superset and may have records — see
  Phase 1.8.

### Independence assessment

The six signals 02 actually used in scoring are:

| signal | source | independence class |
|---|---|---|
| gravity | USGS isostatic GXF | A (geophysics) |
| mag_residual | SIM 3188 | A (geophysics) |
| mag_merged | SIM 3188 | A (geophysics) |
| dist_to_um | CGS 1:750k lithology | B (CGS lithology) |
| dist_to_melange | CGS 1:750k lithology | B (CGS lithology) |
| dist_to_franciscan | CGS 1:750k lithology | B (CGS lithology) |
| dist_to_fault | CGS 1:750k faults | C (CGS structure) |

By the plan's own independence rule, 02 has at most **three independent
signal classes** (geophysics, CGS lithology, CGS structure), and any
target signature that uses two CGS-lithology distances (Mn_chert,
limestone, blueschist) is double-counting one independence class.

---

## 0.3 Sensitivity probe — quantitative findings

Methodology: re-ran 02's scoring with seven knob settings, on the same
data 02 used. For each (target × scope), captured the top-20 cells and
compared to baseline by Jaccard top-5 / top-10 / top-20 plus
"baseline #1 still in perturbed top-10" (yes/no).

Source script: `03-mendocino-validation/scripts/audit_02_methodology.py`.
Output: `data/derived/audit_sensitivity.csv`,
`data/derived/audit_top5_lists.csv`.

### Knobs tested

| name | what changes |
|---|---|
| `baseline` | as 02 shipped: p10/p90 stretch, original weights, no contradiction, no direction flip |
| `p5_95` | percentile stretch widened to 5/95 |
| `p25_75` | percentile stretch narrowed to 25/75 |
| `uniform` | weights replaced with uniform per target |
| `shuffled` | weights rotated within each target |
| `contradict_talc` | talc penalty `-0.5` applied to cells where `um_mask & mag_residual > p75 globally` |
| `dirinvert` | every "high"/"low" direction flipped (sanity check) |

### Headline results

**Headline 1 — `dirinvert` perfectly inverts the rankings**: every
(target × scope) jaccard top-20 is 0.0; 0/10 of baseline-#1 cells
appear in perturbed top-10. This is a sanity check: it confirms the
direction labels are actually driving the score. ✅ methodology not
broken in that direction.

**Headline 2 — `p25_75` destroys the rankings**: 9 of 10 (target ×
scope) groups show jaccard top-10 = 0.000 and the baseline #1 cell
disappears from the perturbed top-10. The single survivor is
`blueschist primary`. **The percentile bound choice is the dominant
arbitrary knob in 02's scoring.**

This matters because there is no principled reason to pick 10/90 vs.
5/95 vs. 25/75. The plan didn't specify; the code happened to pick 10/90.
A reviewer who picked 25/75 would have gotten a completely different
candidate list from the same data.

**Headline 3 — `p5_95` is moderately unstable**: average jaccard top-10
across the 10 (target × scope) groups is 0.43. The talc PRIMARY ranking
is partially preserved (jaccard top-10 = 0.43, base #1 still in pert
top-10); Mn_chert and limestone EXTENDED rankings break entirely.
**Even a one-tick change in percentile bounds re-ranks the EXTENDED top
candidates for several targets.**

**Headline 4 — Weight perturbations are mostly stable**: with `uniform`
weights and `shuffled` weights, base-#1 stays in perturbed top-10 for 9
of 10 (target × scope) groups. The single failure is `blueschist` with
shuffled weights (jaccard 0.0 everywhere) — rotating its weights
swapped the high-direction gravity weight onto a near-direction
distance signal in a way that mattered for that specific target.
**The weights, despite being arbitrary, are *not* the dominant driver
of the rankings.**

**Headline 5 — `contradict_talc` is a no-op**: Jaccard top-20 = 1.0
for every (target × scope), base #1 always retained. Why: the
contradiction mask `um & mag_residual > p75` covers only **10 cells**
across all of EXTENDED, and those cells are inside `um` polygons (~30
km south of the talc PRIMARY top-cluster). None of the cells 02 ranked
in any top-20 are inside `um`, so a penalty inside `um` doesn't move
them.

This is *not* a vindication of 02 omitting the rule — it just means
the rule, even applied, doesn't bite the candidates 02 reported. The
deeper issue is that **a talc penalty on "mag-high inside `um`" is the
wrong rule for PRIMARY**, where there is no `um` polygon to be inside.
The right "anti-talc" rule for PRIMARY would be something like "mag-high
inside areas of high LiDAR-detected ultramafic morphology" — which
cannot be done without LiDAR (Phase 1.6).

### Per-(target × scope) summary

The full table is in `audit_sensitivity.csv`. The summary by perturbation:

| perturbation | mean jaccard top-10 | groups losing base-#1 from pert top-10 |
|---|---|---|
| p5_95 | 0.430 | 4 of 10 |
| p25_75 | 0.105 | 9 of 10 |
| uniform | 0.792 | 0 of 10 |
| shuffled | 0.642 | 1 of 10 |
| contradict_talc | 1.000 | 0 of 10 |
| dirinvert | 0.000 | 10 of 10 |

### What this means for 02's specific findings

02's report named these PRIMARY candidates:

| target | location | status |
|---|---|---|
| talc | 39.166° N, -123.724° W | Survives `p5_95`; broken under `p25_75`; survives weight perturbations. Conclusion: **moderately fragile.** |
| Mn_chert | 39.196° N, -123.626° W | Survives `p5_95`; broken under `p25_75`; survives uniform/shuffled. **Moderately fragile.** |
| limestone | 39.196° N, -123.626° W | Survives `p5_95`; broken under `p25_75`. **Fragile.** |
| blueschist | 39.309° N, -123.621° W | Survives `p5_95`, `p25_75`, `uniform`. Broken under `shuffled`. **Surprisingly robust.** |
| Cu_fault_hosted | 39.149° N, -123.629° W | Already flagged "least diagnostic" in 02. Broken under `p5_95`, broken under `p25_75`. **Most fragile.** |

And these EXTENDED top-scores:

| target | scope=EXTENDED location | status |
|---|---|---|
| talc | 39.006° N, -123.354° W (Bell Valley) | Robust to `uniform`, `shuffled`. Broken under `p25_75`. **Stable enough; on a known prospect.** |
| Mn_chert | 39.444° N, -123.389° W (Mn district) | Robust to `uniform`. Broken under `p5_95`, `p25_75`. **Direct hit on real prospect, but rank-fragile.** |
| limestone | 39.444° N, -123.388° W (same as Mn) | Same fragility profile. |
| blueschist | 39.481° N, -123.209° W | Broken under `p5_95`, `p25_75`, `shuffled`. **Most fragile EXTENDED top.** |
| Cu_fault_hosted | 39.451° N, -123.384° W (Mn district) | Robust to `uniform`, `shuffled`. **Stable enough.** |

The fact that **EXTENDED top-cells often co-locate with real MRDS
prospects** is therefore a more valuable finding than the per-target
ranking would suggest: even when the *ranking* is fragile, the *region*
that gets pulled toward the top of the list overlaps with mineralised
ground. The ranking inside that region is noise; the regionalisation is
signal.

---

## Claims to test (drives Phase 1)

In priority order, derived from the audit:

1. **The PRIMARY talc gravity-high at 39.166° N / -123.724° W**
   (audit headline: moderately fragile under percentile changes,
   robust to weight changes). Test by acquiring an **independent
   gravity dataset** — Phase 1.2 (CGS Santa Rosa Bouguer 1988). If
   the gravity-high reproduces in an independently-collected
   compilation, the geophysical anomaly is real even if 02's ranking
   is noisy. If it doesn't reproduce, the candidate likely came from
   sparse-station interpolation in the USGS isostatic grid.

2. **Whether the residual-mag low at the same cell reproduces in an
   independent magnetic dataset** — Phase 1.3 (CGS Santa Rosa
   aeromag 1988). Same logic: two-source agreement → real anomaly;
   disagreement → SIM 3188 vintage artifact.

3. **Whether finer-scale geology over PRIMARY changes the
   distance-to-X signals** — Phase 1.4 (OFR 76-04, paper) and Phase
   1.5 (CGS modern preliminary 1:24k quads). If finer geology shows
   `um` lenses inside PRIMARY that the 1:750k state map didn't
   capture, the PRIMARY talc candidate might have direct outcrop
   support. If not, the talc candidate has *no* lithology evidence,
   only geophysics.

4. **Whether morphology supports a buried serpentinite at the talc
   candidate footprint** — Phase 1.6 (LiDAR slope/curvature/hummock
   index). Independent of all of 02's data sources.

5. **Whether the EXTENDED-top-scores-overlap-with-MRDS finding
   generalises** — Phase 4.2 (held-out cross-validation on the
   Sonoma coast strip). The audit reframes this from "qualitative
   validation" to "the only empirically grounded claim 02 makes",
   which makes its generalisation an important test.

6. **Lower priority: re-run with the contradiction rule actually
   applied at the right scale** — Phase 2.1. Audit 0.3 showed the
   `mag-high inside um` rule is a no-op for the candidates 02
   reported, but a correctly-scoped LiDAR-conditioned anti-talc rule
   (Phase 2.1 + Phase 1.6) might bite differently.

7. **Drop `Cu_fault_hosted` as a target** unless Phase 1 surfaces
   actual fault-zone geochemistry (NGDB) tying Cu to specific
   structures. The audit confirms 02's own assessment that this
   target's signature is too weak to be diagnostic.

---

## What this audit is NOT

- Not an attack on Project 02. The percentile and weight choices are
  defensible; they just weren't tested.
- Not a re-ranking. This audit only re-scored under perturbations; the
  baseline rankings still come from the same data and are still 02's
  outputs.
- Not a verdict on the candidates themselves — that requires Phase 2's
  independent reanalysis and Phase 3's comparison.
- Not exhaustive. We did not test resolution sensitivity (what if the
  grid were 100 m or 500 m?), bilinear-vs-nearest resampling, or
  alternative distance metrics.

These extensions are deferred to later phases or to a future audit if
warranted by Phase 3 results.

---

## Files written by Phase 0

```
03-mendocino-validation/
├── 02_AUDIT.md                                  this file
├── scripts/audit_02_methodology.py              Phase 0.3 sensitivity probe
└── data/derived/
    ├── audit_sensitivity.csv                    60 rows: per-perturbation jaccards
    └── audit_top5_lists.csv                     350 rows: top-5 per perturbation
```
