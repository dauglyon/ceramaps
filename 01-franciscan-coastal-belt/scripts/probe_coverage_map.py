"""Coverage diagnostic, plotted in the raster's native UTM CRS so the data
mask is not warped by an after-the-fact reprojection of imshow extent."""
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import rasterio
from shapely.geometry import box

PROJ = Path("/home/dauglyon/projects/ceramaps/01-franciscan-coastal-belt")
CORRIDOR_WGS84 = (-123.85, 38.76, -123.30, 39.30)

with rasterio.open(PROJ / "data/derived/sheet1b_utm.tif") as r:
    arr = r.read(1)
    b = r.bounds
    crs = r.crs

valid = np.isfinite(arr)
extent_utm = [b.left, b.right, b.bottom, b.top]

# Lithology, projected to the raster CRS so it overlays correctly.
gdf = gpd.read_file(PROJ / "data/raw/cgs_lithology_corridor.geojson").to_crs(crs)
fr = gdf[gdf["PTYPE"].isin(["KJf", "KJfs", "KJfm"])].copy()
corridor_utm = (
    gpd.GeoSeries([box(*CORRIDOR_WGS84)], crs="EPSG:4326").to_crs(crs).iloc[0]
)
survey_utm = (
    gpd.GeoSeries([box(-124.124, 39.0810, -122.411, 39.8826)], crs="EPSG:4326")
    .to_crs(crs)
    .iloc[0]
)
towns_wgs = [("Gualala", -123.526, 38.766), ("Point Arena", -123.692, 38.911), ("Mendocino", -123.799, 39.305)]
town_pts = gpd.GeoSeries(
    gpd.points_from_xy([t[1] for t in towns_wgs], [t[2] for t in towns_wgs]),
    crs="EPSG:4326",
).to_crs(crs)

fig, ax = plt.subplots(figsize=(10, 12))
ax.imshow(valid, extent=extent_utm, origin="upper", cmap="Greys", alpha=0.5)
fr.boundary.plot(ax=ax, color="red", lw=1.2, label="Franciscan (KJf*)")

cx, cy = corridor_utm.exterior.xy
ax.plot(cx, cy, color="blue", lw=2, label="corridor bbox")
sx, sy = survey_utm.exterior.xy
ax.plot(sx, sy, color="green", lw=2, ls="--", label="2009 Firefly survey extent")

for (name, _, _), pt in zip(towns_wgs, town_pts):
    ax.plot(pt.x, pt.y, "ko", ms=4)
    ax.annotate(name, (pt.x, pt.y), xytext=(4, 4), textcoords="offset points", fontsize=9)

ax.set_xlabel("Easting (m, UTM 10 NAD27)")
ax.set_ylabel("Northing (m, UTM 10 NAD27)")
ax.set_title("SIM 3188 sheet1b coverage in native UTM (grey = data)")
ax.legend(loc="lower left")
ax.set_aspect("equal", adjustable="box")
out = PROJ / "data/derived/coverage_diagnostic.png"
fig.tight_layout()
fig.savefig(out, dpi=130)
print(f"wrote {out}")
print(f"valid cells: {valid.sum()} / {valid.size} ({100*valid.mean():.1f}%)")
