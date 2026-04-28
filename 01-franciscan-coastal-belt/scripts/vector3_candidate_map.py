"""Render the Vector 3 candidate map: residual anomaly underlay + faults +
ultramafic + Franciscan + ranked HGM peaks colored by composite score."""
from pathlib import Path

import geopandas as gpd
import matplotlib.patheffects as patheffects
import matplotlib.pyplot as plt
import pandas as pd
import rasterio
from rasterio.windows import from_bounds
from shapely.geometry import box

PROJ = Path("/home/dauglyon/projects/ceramaps/01-franciscan-coastal-belt")
CORRIDOR_WGS84 = (-123.85, 38.76, -123.30, 39.30)


def main():
    with rasterio.open(PROJ / "data/derived/sheet2_utm.tif") as r:
        crs = r.crs
        corridor_utm_geom = (
            gpd.GeoSeries([box(*CORRIDOR_WGS84)], crs="EPSG:4326").to_crs(crs).iloc[0]
        )
        b = corridor_utm_geom.bounds
        win = from_bounds(*b, transform=r.transform)
        arr = r.read(1, window=win)
        win_transform = rasterio.windows.transform(win, r.transform)
        h, w = arr.shape
        extent = [
            win_transform.c,
            win_transform.c + w * win_transform.a,
            win_transform.f + h * win_transform.e,
            win_transform.f,
        ]

    gdf = gpd.read_file(PROJ / "data/raw/cgs_lithology_corridor.geojson")
    bbox = gpd.GeoSeries([box(*CORRIDOR_WGS84)], crs="EPSG:4326")
    gdf["geometry"] = gdf.geometry.intersection(bbox.union_all())
    gdf = gdf[~gdf.geometry.is_empty].copy()
    water = gdf[gdf["PTYPE"] == "water"].to_crs(crs)
    gdf = gdf[gdf["PTYPE"] != "water"].to_crs(crs)
    fr = gdf[gdf["PTYPE"].isin(["KJf", "KJfs", "KJfm"])]
    um = gdf[gdf["PTYPE"] == "um"]
    faults = gpd.read_file(PROJ / "data/raw/cgs_faults_corridor.geojson").to_crs(crs)
    fault_lines = faults[faults["LTYPE"].astype(str).str.startswith("fault")]

    peaks = pd.read_csv(PROJ / "data/derived/vector3_peaks_ranked.csv")
    pts = gpd.GeoDataFrame(
        peaks,
        geometry=gpd.points_from_xy(peaks.lon_nad27, peaks.lat_nad27),
        crs="EPSG:4267",
    ).to_crs(crs)
    distinct = pts[pts["cluster_keep"]].copy()

    towns_wgs = [("Gualala", -123.526, 38.766), ("Point Arena", -123.692, 38.911), ("Mendocino", -123.799, 39.305)]
    town_pts = gpd.GeoSeries(
        gpd.points_from_xy([t[1] for t in towns_wgs], [t[2] for t in towns_wgs]),
        crs="EPSG:4326",
    ).to_crs(crs)

    fig, ax = plt.subplots(figsize=(11, 12))
    if not water.empty:
        water.plot(ax=ax, color="#cce4f3", edgecolor="none", zorder=0)
    ax.imshow(arr, extent=extent, origin="upper", cmap="RdBu_r", vmin=-30, vmax=30, alpha=0.6, zorder=1)
    if not water.empty:
        water.boundary.plot(ax=ax, color="#1f4f70", lw=1, zorder=2)
    fault_lines.plot(ax=ax, color="black", lw=0.7, alpha=0.7, label="faults", zorder=3)
    fr.boundary.plot(ax=ax, color="lime", lw=2, label="Franciscan", zorder=4)
    um.boundary.plot(ax=ax, color="purple", lw=2.5, label="ultramafic", zorder=5)

    # All distinct (de-duped) peaks, small dots colored by score
    sc = ax.scatter(
        distinct.geometry.x,
        distinct.geometry.y,
        c=distinct["score"],
        cmap="plasma",
        s=18,
        edgecolor="black",
        lw=0.3,
        label="HGM peaks (de-duped)",
    )
    plt.colorbar(sc, ax=ax, label="composite score", shrink=0.6)

    # Top 5 emphasized
    top5 = distinct.head(5)
    ax.scatter(
        top5.geometry.x,
        top5.geometry.y,
        s=240,
        facecolor="none",
        edgecolor="yellow",
        lw=2,
        label="top 5 candidates",
    )
    for i, (_, row) in enumerate(top5.iterrows(), 1):
        ax.annotate(
            f"#{i}",
            (row.geometry.x, row.geometry.y),
            xytext=(8, 8),
            textcoords="offset points",
            fontsize=11,
            color="yellow",
            weight="bold",
            path_effects=[patheffects.withStroke(linewidth=2, foreground="black")],
        )

    for (name, _, _), pt in zip(towns_wgs, town_pts):
        ax.plot(pt.x, pt.y, "ks", ms=6)
        ax.annotate(name, (pt.x, pt.y), xytext=(8, 8), textcoords="offset points",
                    fontsize=10, color="white", weight="bold",
                    path_effects=[patheffects.withStroke(linewidth=2.5, foreground="black")])

    ax.set_xlim(extent[0], extent[1])
    ax.set_ylim(extent[2], extent[3])
    ax.set_xlabel("Easting (m, UTM 10 NAD27)")
    ax.set_ylabel("Northing (m, UTM 10 NAD27)")
    ax.set_title("Vector 3 — HGM peaks ranked by amp + fault + ultramafic proximity")
    ax.legend(loc="lower right")
    ax.set_aspect("equal")
    out = PROJ / "data/derived/vector3_candidate_map.png"
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
