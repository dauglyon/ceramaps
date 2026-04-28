# Project 01 — Franciscan Coastal Belt aeromagnetic analysis

## Bounding box

`-123.85, 38.76, -123.30, 39.30` (WGS84 lon/lat). Roughly Gualala in the
south to Mendocino in the north, coastline to a few km inland. This is the
strict analysis envelope; Point Arena (~38.91° N) is the lithological
transition zone in the middle.

## Data on disk

```
data/
├── raw/
│   ├── sim3188_database.zip        SIM 3188 GIS database (107 MB, kept for reproducibility)
│   ├── sim3188_database/
│   │   ├── ukiah_mag.xyz           1,648,404 flightline points, 22 cols, NAD27/WGS84 UTM10
│   │   ├── grad_big.xyz            15,861 HGM peak locations (above-mean gradient)
│   │   ├── grad_small.xyz          45,713 HGM peak locations (below-mean gradient)
│   │   ├── sheet1a_utm.e00         Mosaic aeromagnetic grid, ArcInfo Export GRD
│   │   ├── sheet1b_utm.e00         Merged aeromagnetic grid, 200 m cells, 882×1370, UTM Z10
│   │   ├── sheet2_utm.e00          Residual aeromagnetic grid
│   │   ├── metadata_final_data.txt FGDC metadata for ukiah_mag.xyz
│   │   ├── metadata_grad.txt       FGDC metadata for grad_big/small.xyz
│   │   └── sim3188_readme.txt      File-format readme
│   ├── sim3188_pamphlet.pdf        20 pp narrative + figures
│   ├── sim3188_readme.txt          Same readme as inside the ZIP, kept at top level
│   ├── cgs_lithology_corridor.geojson  40 polygons, CGS layer 12 clipped to bbox
│   └── cgs_faults_corridor.geojson     133 lines, CGS layer 8 clipped to bbox
└── derived/                        (empty — generated artifacts go here)
```

## Source attribution

- **Aeromagnetic data**: Langenheim, V.E., Jachens, R.C., Wentworth, C.M., and
  McLaughlin, R.J., 2011, *Aeromagnetic and aeromagnetic-based geologic maps
  of the Coastal Belt, Franciscan Complex, northern California*: USGS
  Scientific Investigations Map 3188, v. 1.1 (May 2017).
  https://pubs.usgs.gov/sim/3188/
- **Surface geology**: California Geological Survey, *Geologic Map of California*,
  2010 edition (Jennings 1977 base, modified). Served from the CGS ArcGIS
  FeatureServer at https://gis.conservation.ca.gov/server/rest/services/CGS/Geologic_Map_of_California/FeatureServer
  (layer 12 polygons, layer 8 lines), 1:750,000 scale. Queried with
  `geometryType=esriGeometryEnvelope`, `inSR=4326`, `outSR=4326`,
  `spatialRel=esriSpatialRelIntersects`, `f=geojson`.

## Aeromagnetic file formats

`ukiah_mag.xyz` columns (whitespace-separated, header line starts with `/`):

```
line  lonnad27  latnad27  xwgs84utm10  ywgs84utm10  xnad27utm10  ynad27utm10
gtime  date  radarm  barom  galt
diurnal  rawmag  cmag  magdc  maglag  igrf  magigrf  tielev  maglev  magfinal
```

`magfinal` (last column, nT) is the published total magnetic field — final
tieline-leveled, decorrugated, microleveled. That is the field to grid /
interpolate for analysis. Diurnal base station was at Ukiah airport. Survey
flown 2009 (date column shows 2009/05/08 etc.).

`grad_big.xyz` and `grad_small.xyz`: three columns, `lon  lat  amplitude`,
NAD27 datum. These are pre-computed local maxima of the horizontal gradient
of the magnetic field, calculated by the Blakely & Simpson (1986) method.
`grad_big` = peaks larger than the mean gradient; `grad_small` = smaller.
Vector 3 can use these directly — no need to recompute HGM from the grid.

`sheet*.e00`: ArcInfo Export interchange GRD files. Sheet 1B header reports
882 cols × 1370 rows, 200 m cell size, no-data sentinel `-3.4028e+38`,
extent in UTM Zone 10 metres roughly xmin=359,708 ymin=4,232,060 xmax=536,108
ymax=4,506,060 (covers ~38.2° N to ~40.7° N, ~−124.6° W to ~−122.6° W;
includes the corridor with margin).

GDAL reads `.e00` via the `E00GRID` driver. Recommended preprocessing:
`gdal_translate -of GTiff sheet1b_utm.e00 sheet1b_utm.tif`.

## Lithology in the corridor (PTYPE → counts)

```
Qoa    8   Pleistocene marine + nonmarine sedimentary
M      6   Miocene marine sedimentary
Q      5   Pleistocene-Holocene marine + nonmarine sedimentary (alluvium etc.)
KJf    2   Cretaceous-Jurassic Franciscan, undivided
KJfm   2   Cretaceous-Jurassic Franciscan mélange
KJfs   1   Cretaceous-Jurassic Franciscan sandstone (graywacke)
Ku     2   Upper Cretaceous marine sedimentary
E      2   Eocene marine sedimentary
E-Ep   2   Eocene-Paleocene marine sedimentary
TK     1   Tertiary-Cretaceous marine sedimentary
Tv     1   Tertiary volcanic
Mzv    1   Mesozoic metavolcanic
P      1   Pliocene marine sedimentary
Qs     2   Pleistocene-Holocene surficial
Qls    1   Pleistocene-Holocene landslide
um     1   Mesozoic ultramafic (serpentinite)
water  2   open water
```

Total 40 polygons. **No `ls` (limestone) and no `mv` (metavolcanic, distinct
from `Mzv`) polygons fall inside the corridor at 1:750k.**

### What this means for the three vectors

- **Vector 1 (Fe/Ti via graywacke)**: viable. KJf+KJfs+KJfm together are 5
  polygons — the graywacke target. Plan still works: mask `magfinal` to these
  polygons, statistically contrast amplitude against neighbouring `M`, `E`,
  `Ku`, `Q*` clastic polygons.
- **Vector 2 (Ca/Na/Mn via blocks in mélange)**: feasibility downgraded but
  still tractable. Mélange "knockers" of basalt/limestone/blueschist are
  metres- to tens-of-metres scale and are simply not resolved at 1:750k.
  They appear in CGS as a uniform `KJfm` polygon. Discrete short-wavelength
  magnetic peaks **inside** `KJfm` polygons are exactly the signal SIM 3188
  was published to expose — that is where Vector 2 lives. The `ls`/`mv`
  polygon overlay we wanted as ground truth is not in this dataset; we
  would need a finer-scale geologic map (NGMDB quad-level) for that.
- **Vector 3 (B/Li/Mg/Fe in fault zones)**: viable. 95 fault/contact lines in
  the corridor (62 "fault, certain", 13 "fault, approx. located", 7 "fault,
  concealed", 13 contacts/water/scratch) plus 1 `um` polygon to anchor
  serpentinite associations. `grad_big.xyz` already gives peak HGM
  locations — distance-to-nearest-fault and distance-to-`um` joins drop
  straight onto these points.

## Verified vs. assumed (vs. original task brief)

| Brief claim | Reality |
|---|---|
| Data in `.grd`, `.nc`, GeoTIFF | `.xyz` flightline ASCII + ArcInfo `.e00` GRD. No NetCDF or GeoTIFF; can be derived. |
| Geology as `.shp`/`.geojson` from SIM 3188 | SIM 3188 ships **no** geology vectors. Sourced separately from CGS FeatureServer. |
| HGM needs to be computed | Already computed (`grad_big.xyz`, `grad_small.xyz`). |
| "Cretaceous limestone in mélange" near Mendocino | Not mapped at 1:750k. Knockers are sub-pixel. Needs finer map for verification. |
| Coastal Belt mostly Eocene graywacke | Verified by SIM 3188 pamphlet and CGS attributes (Cretaceous-Jurassic for `KJf*`, with Eocene `E`/`E-Ep` adjacent). Note: the CGS map ages Franciscan as Cretaceous-Jurassic, while the pamphlet text describes it as mostly Eocene — different conventions. |
| Ukiah base station, 2009 survey | Verified in flightline header. |

## Refresh commands

```bash
# Geophysics (one-shot, big — kept under data/raw/)
curl -L -o data/raw/sim3188_database.zip https://pubs.usgs.gov/sim/3188/sim3188_database.zip
curl -L -o data/raw/sim3188_pamphlet.pdf https://pubs.usgs.gov/sim/3188/sim3188_pamphlet.pdf
unzip -o data/raw/sim3188_database.zip -d data/raw/

# Geology (cheap, refresh whenever the bbox changes)
BASE="https://gis.conservation.ca.gov/server/rest/services/CGS/Geologic_Map_of_California/FeatureServer"
BBOX="-123.85,38.76,-123.30,39.30"
curl -L --get \
  --data-urlencode "where=1=1" \
  --data-urlencode "geometry=$BBOX" \
  --data-urlencode "geometryType=esriGeometryEnvelope" \
  --data-urlencode "inSR=4326" --data-urlencode "outSR=4326" \
  --data-urlencode "spatialRel=esriSpatialRelIntersects" \
  --data-urlencode "outFields=*" --data-urlencode "f=geojson" \
  -o data/raw/cgs_lithology_corridor.geojson "$BASE/12/query"
curl -L --get \
  --data-urlencode "where=1=1" \
  --data-urlencode "geometry=$BBOX" \
  --data-urlencode "geometryType=esriGeometryEnvelope" \
  --data-urlencode "inSR=4326" --data-urlencode "outSR=4326" \
  --data-urlencode "spatialRel=esriSpatialRelIntersects" \
  --data-urlencode "outFields=*" --data-urlencode "f=geojson" \
  -o data/raw/cgs_faults_corridor.geojson "$BASE/8/query"
```

## Next steps

1. Convert `sheet1b_utm.e00` (merged aeromagnetic grid) to GeoTIFF in WGS84
   for downstream use; keep the original UTM grid available for any analysis
   that should stay metric.
2. Build a working notebook or script that loads `magfinal` from
   `ukiah_mag.xyz`, the gradient peaks, and the geology, all reprojected to
   the corridor in a single CRS, and produces a first map.
3. Run the three vector analyses, starting with Vector 1 (cleanest signal,
   viable polygons present).
4. Decide whether to pull a finer-scale geologic map for the corridor from
   NGMDB before attempting Vector 2 ground-truth.
