"""Phase 1 — multi-panel overview of all data layers over EXTENDED.

Three panels:
  1. Isostatic gravity + Franciscan + um polygons + MRDS by commodity + PRIMARY box
  2. Aeromag residual + serpentine SSURGO soils + MRDS + PRIMARY box
  3. Tagged SSURGO parent materials + MRDS + Franciscan + PRIMARY box

All panels include a light-blue ocean fill and a dark coastline so the
land/water boundary is visible, plus town markers for orientation.
"""
from pathlib import Path

import geopandas as gpd
import matplotlib.patheffects as patheffects
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio
from rasterio.features import rasterize

PROJ = Path("/home/dauglyon/projects/ceramaps/02-elk-big-river")
PRIMARY = (-123.85, 39.13, -123.62, 39.31)
EXTENDED = (-123.85, 39.00, -123.20, 39.50)

TOWNS = [
    ("Mendocino", -123.7993, 39.305),
    ("Albion", -123.7682, 39.227),
    ("Elk", -123.7186, 39.130),
    ("Caspar", -123.815, 39.36),
    ("Boonville", -123.366, 39.011),
    ("Willits", -123.355, 39.410),
]


def primary_box(ax):
    w, s, e, n = PRIMARY
    ax.plot([w, e, e, w, w], [s, s, n, n, s], color="cyan", lw=2, zorder=10, label="PRIMARY")


def land_mask(arr_shape, transform, water_geom):
    if water_geom is None or water_geom.is_empty:
        return np.ones(arr_shape, dtype=bool)
    water_raster = rasterize(
        [(water_geom, 1)],
        out_shape=arr_shape,
        transform=transform,
        all_touched=False,
        dtype="uint8",
    )
    return water_raster == 0


def add_towns_and_coast(ax, water):
    if not water.empty:
        water.plot(ax=ax, color="#cce4f3", edgecolor="none", zorder=0)
        water.boundary.plot(ax=ax, color="#1f4f70", lw=1, zorder=2)
    for name, lon, lat in TOWNS:
        if EXTENDED[0] <= lon <= EXTENDED[2] and EXTENDED[1] <= lat <= EXTENDED[3]:
            ax.plot(lon, lat, "ko", ms=4, zorder=11)
            ax.annotate(
                name,
                (lon, lat),
                xytext=(5, 5),
                textcoords="offset points",
                fontsize=8,
                color="white",
                weight="bold",
                zorder=11,
                path_effects=[patheffects.withStroke(linewidth=2, foreground="black")],
            )


def main():
    grav = rasterio.open(PROJ / "data/derived/gravity_isostatic.tif")
    g_arr = grav.read(1)
    g_extent = [grav.bounds.left, grav.bounds.right, grav.bounds.bottom, grav.bounds.top]
    g_shape, g_transform = g_arr.shape, grav.transform
    grav.close()

    mag = rasterio.open(PROJ / "data/derived/mag_residual_extended.tif")
    m_arr = mag.read(1)
    m_extent = [mag.bounds.left, mag.bounds.right, mag.bounds.bottom, mag.bounds.top]
    m_shape, m_transform = m_arr.shape, mag.transform
    mag.close()

    litho = gpd.read_file(PROJ / "data/raw/cgs_lithology_extended.geojson")
    faults = gpd.read_file(PROJ / "data/raw/cgs_faults_extended.geojson")
    ssurgo = gpd.read_file(PROJ / "data/derived/ssurgo_extended.gpkg")
    mrds = pd.read_csv(PROJ / "data/derived/mrds_extended.csv").drop_duplicates("dep_id")
    mrds = mrds[mrds["ceramic_relevant"] == True]

    fr = litho[litho["PTYPE"].isin(["KJf", "KJfs", "KJfm"])]
    um = litho[litho["PTYPE"] == "um"]
    water = litho[litho["PTYPE"] == "water"]
    water_geom = water.geometry.union_all() if not water.empty else None
    serp_soil = ssurgo[ssurgo["pm_tags"].fillna("").str.contains("serpentine", na=False)]

    commodity_color = {
        "MN": "tab:purple",
        "CU": "tab:orange",
        "AU": "gold",
        "CR": "tab:green",
        "NI": "tab:olive",
        "AG": "silver",
        "ZR": "tab:cyan",
        "PGE_PT": "violet",
        "STN_C": "lightgrey",
    }

    def commodity_color_for(codes_str):
        if not isinstance(codes_str, str):
            return "tab:red"
        for code in codes_str.split():
            c = code.strip().upper()
            if c in commodity_color:
                return commodity_color[c]
        return "tab:red"

    fig, axes = plt.subplots(1, 3, figsize=(24, 11))

    # Panel 1: Gravity
    ax = axes[0]
    add_towns_and_coast(ax, water)
    g_mask = land_mask(g_shape, g_transform, water_geom)
    g_masked = np.where(g_mask, g_arr, np.nan)
    im = ax.imshow(g_masked, extent=g_extent, origin="upper", cmap="terrain", vmin=-40, vmax=10, zorder=1)
    plt.colorbar(im, ax=ax, label="isostatic gravity (mGal)", shrink=0.6)
    fr.boundary.plot(ax=ax, color="lime", lw=1.5, zorder=3, label="Franciscan KJf*")
    if not um.empty:
        um.boundary.plot(ax=ax, color="purple", lw=2, zorder=4, label="um (serpentinite)")
    primary_box(ax)
    ax.set_title("(1) Isostatic gravity + Franciscan + um")
    ax.legend(loc="lower right", fontsize=8)

    # Panel 2: Aeromag residual
    ax = axes[1]
    add_towns_and_coast(ax, water)
    m_mask = land_mask(m_shape, m_transform, water_geom)
    m_masked = np.where(m_mask, m_arr, np.nan)
    im = ax.imshow(m_masked, extent=m_extent, origin="upper", cmap="RdBu_r", vmin=-15, vmax=15, zorder=1)
    plt.colorbar(im, ax=ax, label="residual aeromag (nT)", shrink=0.6)
    if not serp_soil.empty:
        serp_soil.plot(ax=ax, color="purple", alpha=0.4, edgecolor="purple", lw=0.5, zorder=3)
    if not um.empty:
        um.boundary.plot(ax=ax, color="black", lw=1.5, zorder=4)
    primary_box(ax)
    ax.set_title("(2) Aeromag residual + serpentine soils")

    # Panel 3: Lithology + MRDS
    ax = axes[2]
    add_towns_and_coast(ax, water)
    litho_q = litho[litho["PTYPE"].astype(str).str.startswith("Q")]
    fr.plot(ax=ax, color="#c6e8c4", alpha=0.85, edgecolor="green", lw=0.5, zorder=1, label="Franciscan KJf*")
    litho_q.plot(ax=ax, color="#fff3b8", alpha=0.85, edgecolor="goldenrod", lw=0.4, zorder=2)
    if not um.empty:
        um.plot(ax=ax, color="purple", alpha=0.7, edgecolor="black", lw=1, zorder=4, label="um")
    if not serp_soil.empty:
        serp_soil.plot(ax=ax, facecolor="none", edgecolor="purple", hatch="///", lw=0.8, zorder=4)
    fault_lines = faults[faults["LTYPE"].astype(str).str.startswith("fault")]
    fault_lines.plot(ax=ax, color="black", lw=0.4, zorder=5)
    if not mrds.empty:
        for _, row in mrds.iterrows():
            ax.plot(
                row["lon"],
                row["lat"],
                "o",
                color=commodity_color_for(row.get("code_list")),
                markersize=8,
                markeredgecolor="black",
                markeredgewidth=0.5,
                zorder=8,
            )
            label = (str(row.get("code_list", "")) or "").split()[0]
            ax.annotate(
                label,
                (row["lon"], row["lat"]),
                xytext=(4, 4),
                textcoords="offset points",
                fontsize=7,
                color="black",
                zorder=9,
                path_effects=[patheffects.withStroke(linewidth=1.2, foreground="white")],
            )
    primary_box(ax)
    ax.set_title("(3) Lithology + MRDS prospects (color = commodity)")
    ax.legend(loc="lower right", fontsize=8)

    aspect = 1.0 / np.cos(np.radians(39.25))
    for ax in axes:
        ax.set_xlim(EXTENDED[0], EXTENDED[2])
        ax.set_ylim(EXTENDED[1], EXTENDED[3])
        ax.set_aspect(aspect)
        ax.set_xlabel("Longitude")
    axes[0].set_ylabel("Latitude")

    out = PROJ / "data/derived/phase1_overview.png"
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
