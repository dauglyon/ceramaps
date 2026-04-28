# ceramaps

Programmatic analysis of open geologic and geophysical map data to identify
candidate sources of ceramic raw materials — single-element and rare-composition
mineral concentrations that would be useful as glaze colorants, fluxes, opacifiers,
or body components.

The repo is a workspace for several independent map-driven projects. Each project
lives in its own subdirectory with its own data, notebooks, and notes. This
top-level README covers the shared premise and lists projects; per-project
READMEs cover specifics.

## Projects

| # | Subdir | Region | Status |
|---|---|---|---|
| 01 | [`01-franciscan-coastal-belt/`](./01-franciscan-coastal-belt/) | Coastal Belt, Franciscan Complex (Gualala–Mendocino) | complete — see [REPORT.md](./01-franciscan-coastal-belt/REPORT.md). Negative finding: aeromagnetics is largely the wrong tool for ceramic-grade sourcing in this terrane |
| 02 | [`02-elk-big-river/`](./02-elk-big-river/) | Mendocino coast, Elk River to Big River | complete — see [REPORT.md](./02-elk-big-river/REPORT.md). PRIMARY is mostly Quaternary cover with 0 known prospects; talc-signature anomaly identified at 39.166° N / -123.724° W; Mn district to the north flagged as EXTENDED context |

## Cross-project notes

- Aeromagnetic intensity is sensitive only to ferromagnetic minerals. Reaching
  non-ferromagnetic target elements (Ca, Na, B, Li) is always indirect — by
  spatial association with structures or units that the magnetic field can
  resolve.
- Land status (private parcels, parks, tribal land, MPAs, easements) is not
  addressed by any geological dataset and must be checked separately before
  any field work is proposed.
- Map-scale matters. A 1:750,000 state geologic map dissolves block-in-matrix
  textures (e.g. mélange knockers) into a single polygon. For block-scale
  targets, plan to source 1:24,000 or 1:62,500 quadrangle maps from NGMDB.
