# Project 01 — Final Report

## Outcome

The study was scoped around USGS SIM 3188 aeromagnetic data over the Gualala–
Mendocino corridor, framed by the original brief as a search for ceramic raw
materials via three vectors: Fe/Ti in graywacke, Ca/Na/Mn in mélange blocks,
and B/Li/Mg/Fe in fault zones with serpentinite. We assembled the data,
implemented the three vectors, and ran them. The headline conclusion is
narrower than the brief promised:

> Aeromagnetics over the Coastal Belt of the Franciscan Complex is largely the
> wrong tool for ceramic-grade mineral sourcing. It maps the magnetic
> structure of the accretionary prism — which is exactly what SIM 3188 was
> published to do — but the ceramic-relevant signal it carries in this
> terrane is thin, and the one defensible candidate it produces (Garcia
> River ultramafic, ~38.98° N / -123.36° W) points at chromite-bearing
> peridotite, not the broader basket of Mg/B/Li/Mn we initially sketched.

The deliverables (data, scripts, figures, CSVs) under `data/derived/` and
`scripts/` are correct and reusable; the *interpretive* claim attached to
them was overscoped at first and has been corrected in the discussion below.

## What the analysis actually established

- **The data work works.** SIM 3188's `.e00` grids parse correctly to
  GeoTIFF after accounting for an undocumented row-padding quirk (rows
  padded to a 5-value boundary). The CGS Geologic Map FeatureServer
  delivers a workable corridor lithology and fault layer in seconds.
  Three published Sheets (1A merged-mosaic, 1B merged, 2 residual) are
  available as 200 m UTM-10 NAD27 GeoTIFFs.
- **Vector 1 (graywacke amplitude)** confirms the Coastal Belt's known
  magnetic signature (Franciscan KJf/KJfs/KJfm units carry abs-mean
  ~110–155 nT in the merged grid; residual abs-mean ~3.3 nT in `KJf`,
  ~3 × the value over Miocene marine cover). The magnetisation is
  consistent with volcanic detritus — magnetite/ilmenite — but **plain Fe
  is not a useful ceramic-sourcing target** so the vector should be
  treated as background characterisation, not a recommendation.
- **Vector 3 (HGM peaks vs faults & ultramafic)** identifies a small
  cluster east of Point Arena (Garcia River, ~38.98° N) where mapped
  serpentinite, mapped faults, and Franciscan country rock coincide with
  high gradient peaks. This is the strongest result of the project but
  applies only to chromite/Ni accessories — see below.
- **Vector 2 / Point Arena split** confirms the brief's claim that
  short-wavelength residual energy is higher north of Point Arena (std
  3.76 vs 3.22 nT, p95 6.5 vs 5.6 nT, max\|x\| 65 vs 30 nT, big-peak
  amplitude p95 +43%) — consistent with mélange knockers concentrating
  there. But knockers are *sub-pixel* at 1:750,000 and aeromagnetics
  preferentially highlights the iron-bearing (basalt) ones, not the
  ceramic-relevant ones (Ca limestone, Mn chert, Na blueschist). So the
  finding is real and consistent with the literature, but does not
  produce a sourcing recommendation by itself.

## Lessons learned

1. **Pattern-match the goal, not the brief.** The brief was framed around
   Fe/Ti and structural fabric — both of which aeromagnetics finds well —
   and we let that frame drive the analysis. For a ceramicist, Fe is a
   bystander, Ti without a discriminator is also unhelpful, and the
   structural fabric is interesting only inasmuch as it points at non-
   magnetic mineralisation. The goal needed to lead the data choice, not
   the other way around.
2. **A single signal cannot license a wishlist.** A mapped `um` polygon
   plus a magnetic high does not equal "talc + chromite + magnesite +
   tourmaline + Li." The magnetisation argues *against* talc (talc
   alteration destroys magnetite), tourmaline and Li are not typical
   ultramafic minerals at all, and only chromite/Ni are well-licensed.
   Conflating "what could be there" with "what we found" was the main
   interpretive error.
3. **Verify the survey footprint vs. the analysis bbox.** The new 2009
   Firefly survey extends only 39.08–39.88° N; everything south of that
   in the corridor was covered only by lower-resolution legacy data
   merged into the published grids. We didn't catch this until coverage
   diagnostics were run. For Project 02, fix the bbox to the actual
   high-resolution footprint up front.
4. **Map scale is part of the data.** Mélange knockers — limestone,
   blueschist, chert — are tens of metres across and dissolve into the
   `KJfm` polygon at 1:750,000. Searching for them at that scale was
   structurally impossible. NGMDB quadrangle maps (1:24,000–1:62,500) are
   the right base layer for any block-scale work.
5. **Undocumented format quirks are normal.** The `.e00` GRD body in
   SIM 3188 pads each row to a 5-value boundary with no-data sentinels.
   This is not in the file's readme and produced a diagonal-stripe
   artifact that took three iterations to diagnose. The probe scripts
   (`probe_e00_*.py`) are kept as evidence and as a template for future
   format-quirk hunts.
6. **Aeromagnetics is biased toward ferromagnetic minerals — period.**
   Anything non-magnetic (Ca, Na, B, Li, K, Mn except in some chert)
   reaches the magnetic field only by association with a magnetic
   neighbour. For ceramic sourcing of those elements, magnetic data is
   *supporting*, not *primary*. Project 02 should lead with a different
   signal.
7. **Aeromagnetic high inside an ultramafic argues *against* talc, not
   for it.** Important counter-intuition for ceramic sourcing: if you
   are looking for talc/steatite, you want magnetic *lows* (or at least
   gradients) inside `um` polygons, where alteration has consumed the
   magnetite. We had the polarity backwards in our first pass.

## Directory pointers

- `data/raw/` — SIM 3188 download (ZIP + extracted), CGS corridor lithology
  and faults as GeoJSON, pamphlet PDF.
- `data/derived/` — three GeoTIFFs (sheet1a, sheet1b, sheet2 in
  EPSG:26710), Vector 1 per-polygon and per-PTYPE CSVs, Vector 3 ranked
  peak CSV, Point Arena split CSV, four diagnostic figures
  (`coverage_diagnostic.png`, `anomaly_overview.png`,
  `corridor_focus_map.png`, `vector3_candidate_map.png`).
- `scripts/` — `e00_to_geotiff.py` (final, with row-padding fix),
  `vector1_lithology_amplitude.py`, `vector3_gradient_peaks.py`,
  `point_arena_split.py`, plus `probe_*.py` files documenting the parser
  hunt and `*_map.py` figure generators.
- `README.md` — original project README with data inventory.
- `REPORT.md` (this file) — final report.

## What we would do differently

If this corridor were the goal (it isn't), the next moves would be: pair
the magnetic data with isostatic gravity to discriminate block lithology
in `KJfm`, pull a 1:24,000 NGMDB quadrangle map for the corridor, and
cross-check the Garcia River `um` against the USGS Mineral Resources
Database for any historic chromite or magnesite prospects. None of that
unblocks a ceramic-grade material we couldn't find more directly
elsewhere, which is why Project 02 changes both the area and the signal
strategy — see `../02-elk-big-river/`.
