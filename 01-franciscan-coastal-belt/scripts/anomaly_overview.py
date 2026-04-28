"""Two-panel overview of the merged + residual aeromagnetic anomalies with
Franciscan polygons, faults, towns, and the corridor box drawn on top."""
from pathlib import Path

import geopandas as gpd
import matplotlib.patheffects as patheffects
import matplotlib.pyplot as plt
import numpy as np
import rasterio
from shapely.geometry import box

PROJ = Path("/home/dauglyon/projects/ceramaps/01-franciscan-coastal-belt")
CORRIDOR_WGS84 = (-123.85, 38.76, -123.30, 39.30)


def render(ax, raster_path, title, gdf_fr, faults, corridor_geom, town_pts, town_labels, vmin, vmax, water=None):
    with rasterio.open(raster_path) as r:
        arr = r.read(1)
        b = r.bounds
    extent = [b.left, b.right, b.bottom, b.top]
    if water is not None and not water.empty:
        water.plot(ax=ax, color="#cce4f3", edgecolor="none", zorder=0)
    im = ax.imshow(arr, extent=extent, origin="upper", cmap="RdBu_r", vmin=vmin, vmax=vmax, zorder=1)
    plt.colorbar(im, ax=ax, label="nT", shrink=0.7)
    if water is not None and not water.empty:
        water.boundary.plot(ax=ax, color="#1f4f70", lw=1, zorder=2)
    faults.plot(ax=ax, color="black", lw=0.4, alpha=0.6, zorder=3)
    gdf_fr.boundary.plot(ax=ax, color="lime", lw=1.5, zorder=4)
    cx, cy = corridor_geom.exterior.xy
    ax.plot(cx, cy, color="cyan", lw=2)
    for label, pt in zip(town_labels, town_pts):
        ax.plot(pt.x, pt.y, "ko", ms=4)
        ax.annotate(label, (pt.x, pt.y), xytext=(5, 5), textcoords="offset points",
                    fontsize=9, color="white",
                    path_effects=[patheffects.withStroke(linewidth=2, foreground="black")])
    ax.set_xlim(b.left, b.right)
    ax.set_ylim(b.bottom, b.top)
    ax.set_xlabel("Easting (m)")
    ax.set_ylabel("Northing (m)")
    ax.set_title(title)
    ax.set_aspect("equal")


def main():
    with rasterio.open(PROJ / "data/derived/sheet1b_utm.tif") as r:
        crs = r.crs
    gdf = gpd.read_file(PROJ / "data/raw/cgs_lithology_corridor.geojson").to_crs(crs)
    fr = gdf[gdf["PTYPE"].isin(["KJf", "KJfs", "KJfm"])].copy()
    water = gdf[gdf["PTYPE"] == "water"].copy()
    faults = gpd.read_file(PROJ / "data/raw/cgs_faults_corridor.geojson").to_crs(crs)
    corridor_geom = (
        gpd.GeoSeries([box(*CORRIDOR_WGS84)], crs="EPSG:4326").to_crs(crs).iloc[0]
    )
    towns_wgs = [("Gualala", -123.526, 38.766), ("Point Arena", -123.692, 38.911), ("Mendocino", -123.799, 39.305)]
    town_pts = gpd.GeoSeries(
        gpd.points_from_xy([t[1] for t in towns_wgs], [t[2] for t in towns_wgs]),
        crs="EPSG:4326",
    ).to_crs(crs)
    town_labels = [t[0] for t in towns_wgs]

    fig, axes = plt.subplots(1, 2, figsize=(20, 12))
    render(axes[0], PROJ / "data/derived/sheet1b_utm.tif",
           "Merged aeromag anomaly (sheet 1B) — broad wavelength",
           fr, faults, corridor_geom, town_pts, town_labels, vmin=-200, vmax=200, water=water)
    render(axes[1], PROJ / "data/derived/sheet2_utm.tif",
           "Residual aeromag anomaly (sheet 2) — short wavelength",
           fr, faults, corridor_geom, town_pts, town_labels, vmin=-50, vmax=50, water=water)
    out = PROJ / "data/derived/anomaly_overview.png"
    fig.tight_layout()
    fig.savefig(out, dpi=130)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
