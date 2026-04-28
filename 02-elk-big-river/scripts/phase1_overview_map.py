"""Phase 1 — multi-panel overview of all data layers over EXTENDED.

Three panels:
  1. Isostatic gravity + Franciscan + um polygons + MRDS by commodity + PRIMARY box
  2. Aeromag residual + serpentine SSURGO soils + MRDS + PRIMARY box
  3. Tagged SSURGO parent materials + MRDS + Franciscan + PRIMARY box
"""
from pathlib import Path

import geopandas as gpd
import matplotlib.patheffects as patheffects
import matplotlib.pyplot as plt
import pandas as pd
import rasterio

PROJ = Path("/home/dauglyon/projects/ceramaps/02-elk-big-river")
PRIMARY = (-123.85, 39.13, -123.62, 39.31)
EXTENDED = (-123.85, 39.00, -123.20, 39.50)


def primary_box(ax):
    w, s, e, n = PRIMARY
    ax.plot(
        [w, e, e, w, w], [s, s, n, n, s], color="cyan", lw=2, zorder=10, label="PRIMARY"
    )


def main():
    grav = rasterio.open(PROJ / "data/derived/gravity_isostatic.tif")
    g_arr = grav.read(1)
    g_extent = [grav.bounds.left, grav.bounds.right, grav.bounds.bottom, grav.bounds.top]
    grav.close()

    mag = rasterio.open(PROJ / "data/derived/mag_residual_extended.tif")
    m_arr = mag.read(1)
    m_extent = [mag.bounds.left, mag.bounds.right, mag.bounds.bottom, mag.bounds.top]
    mag.close()

    litho = gpd.read_file(PROJ / "data/raw/cgs_lithology_extended.geojson")
    faults = gpd.read_file(PROJ / "data/raw/cgs_faults_extended.geojson")
    ssurgo = gpd.read_file(PROJ / "data/derived/ssurgo_extended.gpkg")
    mrds = pd.read_csv(PROJ / "data/derived/mrds_extended.csv").drop_duplicates("dep_id")
    mrds = mrds[mrds["ceramic_relevant"] == True]

    fr = litho[litho["PTYPE"].isin(["KJf", "KJfs", "KJfm"])]
    um = litho[litho["PTYPE"] == "um"]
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

    def commodity_color_for(codes_str: str) -> str:
        if not isinstance(codes_str, str):
            return "tab:red"
        for code in codes_str.split():
            c = code.strip().upper()
            if c in commodity_color:
                return commodity_color[c]
        return "tab:red"

    fig, axes = plt.subplots(1, 3, figsize=(24, 11), sharey=True)

    # Panel 1: Gravity
    ax = axes[0]
    im = ax.imshow(g_arr, extent=g_extent, origin="upper", cmap="terrain", vmin=-40, vmax=10)
    plt.colorbar(im, ax=ax, label="isostatic gravity (mGal)", shrink=0.6)
    fr.boundary.plot(ax=ax, color="lime", lw=1.5, label="Franciscan KJf*")
    if not um.empty:
        um.boundary.plot(ax=ax, color="purple", lw=2, label="um (serpentinite)")
    primary_box(ax)
    ax.set_title("(1) Isostatic gravity + Franciscan + um")
    ax.legend(loc="lower right", fontsize=8)

    # Panel 2: Aeromag residual
    ax = axes[1]
    im = ax.imshow(m_arr, extent=m_extent, origin="upper", cmap="RdBu_r", vmin=-15, vmax=15)
    plt.colorbar(im, ax=ax, label="residual aeromag (nT)", shrink=0.6)
    if not serp_soil.empty:
        serp_soil.plot(ax=ax, color="purple", alpha=0.4, edgecolor="purple", lw=0.5, label="serpentine SSURGO")
    if not um.empty:
        um.boundary.plot(ax=ax, color="black", lw=1.5)
    primary_box(ax)
    ax.set_title("(2) Aeromag residual + serpentine soils")
    ax.legend(loc="lower right", fontsize=8)

    # Panel 3: Lithology + MRDS
    ax = axes[2]
    litho_q = litho[litho["PTYPE"].astype(str).str.startswith("Q")]
    litho_q.plot(ax=ax, color="lightyellow", alpha=0.5, edgecolor="goldenrod", lw=0.3)
    fr.plot(ax=ax, color="lightgreen", alpha=0.5, edgecolor="green", lw=0.5, label="Franciscan KJf*")
    if not um.empty:
        um.plot(ax=ax, color="purple", alpha=0.7, edgecolor="black", lw=1, label="um")
    if not serp_soil.empty:
        serp_soil.plot(ax=ax, facecolor="none", edgecolor="purple", hatch="///", lw=0.8, label="serp soils")
    fault_lines = faults[faults["LTYPE"].astype(str).str.startswith("fault")]
    fault_lines.plot(ax=ax, color="black", lw=0.4)
    # MRDS points colored by primary commodity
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
                path_effects=[patheffects.withStroke(linewidth=1.2, foreground="white")],
            )
    primary_box(ax)
    ax.set_title("(3) Lithology + MRDS prospects (color = commodity)")
    ax.legend(loc="lower right", fontsize=8)

    for ax in axes:
        ax.set_xlim(EXTENDED[0], EXTENDED[2])
        ax.set_ylim(EXTENDED[1], EXTENDED[3])
        ax.set_aspect("equal")
        ax.set_xlabel("Longitude")
    axes[0].set_ylabel("Latitude")

    out = PROJ / "data/derived/phase1_overview.png"
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
