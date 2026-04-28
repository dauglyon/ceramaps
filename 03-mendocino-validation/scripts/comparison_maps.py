"""Phase 3 figures — side-by-side 02 vs 03 score maps with both top-5 lists.

For each (target × scope), produces a 3-panel figure:
  left   : 02 score raster + 02 top-5 (yellow) + 03 top-5 (cyan)
  middle : 03 score raster + same overlays
  right  : difference (03 - 02), red=03 higher, blue=02 higher

Includes ocean fill, Franciscan/um polygons, faults, towns, MRDS, PRIMARY box.
"""
from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import matplotlib.patheffects as patheffects
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio
from rasterio.features import rasterize

PROJ02 = Path("/home/dauglyon/projects/ceramaps/02-elk-big-river")
PROJ = Path("/home/dauglyon/projects/ceramaps/03-mendocino-validation")
DERIVED02 = PROJ02 / "data/derived"
DERIVED = PROJ / "data/derived"
FIGDIR = DERIVED / "figs"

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


def land_mask_for(score_path, water_geom):
    with rasterio.open(score_path) as r:
        if water_geom is None or water_geom.is_empty:
            return np.ones((r.height, r.width), dtype=bool)
        wraster = rasterize(
            [(water_geom, 1)],
            out_shape=(r.height, r.width),
            transform=r.transform,
            all_touched=False,
            dtype="uint8",
        )
    return wraster == 0


def primary_box(ax):
    w, s, e, n = PRIMARY
    ax.plot([w, e, e, w, w], [s, s, n, n, s], color="cyan", lw=2, zorder=10)


def add_overlays(ax, scope_bbox, water, fr, um, fault_lines):
    if not water.empty:
        water.plot(ax=ax, color="#cce4f3", edgecolor="none", zorder=0)
        water.boundary.plot(ax=ax, color="#1f4f70", lw=1, zorder=2)
    fr.boundary.plot(ax=ax, color="lime", lw=0.7, alpha=0.8, zorder=3)
    if not um.empty:
        um.boundary.plot(ax=ax, color="purple", lw=1.5, zorder=4)
    fault_lines.plot(ax=ax, color="black", lw=0.4, alpha=0.7, zorder=3)
    primary_box(ax)
    for name, lon, lat in TOWNS:
        if scope_bbox[0] <= lon <= scope_bbox[2] and scope_bbox[1] <= lat <= scope_bbox[3]:
            ax.plot(lon, lat, "ko", ms=4, zorder=11)
            ax.annotate(name, (lon, lat), xytext=(5, 5),
                        textcoords="offset points", fontsize=8, color="white",
                        weight="bold", zorder=11,
                        path_effects=[patheffects.withStroke(linewidth=2, foreground="black")])
    ax.set_xlim(scope_bbox[0], scope_bbox[2])
    ax.set_ylim(scope_bbox[1], scope_bbox[3])
    ax.set_aspect(1.0 / np.cos(np.radians(39.25)))


def plot_score(ax, path, water_geom, vmin=0, vmax=1, cmap="plasma", label="score"):
    with rasterio.open(path) as r:
        arr = r.read(1)
        ext = [r.bounds.left, r.bounds.right, r.bounds.bottom, r.bounds.top]
    land = land_mask_for(path, water_geom)
    arr_m = np.where(land, arr, np.nan)
    im = ax.imshow(arr_m, extent=ext, origin="upper", cmap=cmap,
                   vmin=vmin, vmax=vmax, zorder=1)
    plt.colorbar(im, ax=ax, label=label, shrink=0.6)


def render(target, scope, fig_path, litho, faults, um, water, water_geom,
           fault_lines, fr, cands02, cands03):
    p02 = DERIVED02 / f"score_{target}_{scope}.tif"
    p03 = DERIVED / f"score03_{target}_{scope}.tif"
    pdf = DERIVED / f"diff_{target}_{scope}.tif"
    if not (p02.exists() and p03.exists() and pdf.exists()):
        print(f"  skip {target} {scope} (missing rasters)")
        return

    fig, axes = plt.subplots(1, 3, figsize=(24, 8))
    bbox = PRIMARY if scope == "primary" else EXTENDED

    plot_score(axes[0], p02, water_geom, label="02 score")
    plot_score(axes[1], p03, water_geom, label="03 score")
    plot_score(axes[2], pdf, water_geom, vmin=-0.5, vmax=0.5,
               cmap="RdBu_r", label="03 − 02")

    for ax in axes:
        add_overlays(ax, bbox, water, fr, um, fault_lines)
        ax.set_xlabel("Longitude")
    axes[0].set_ylabel("Latitude")

    sub02 = cands02[(cands02.target == target) & (cands02.scope == scope)].head(5)
    sub03 = cands03[(cands03.target == target) & (cands03.scope == scope)].head(5)
    for ax in axes:
        ax.scatter(sub02["lon"], sub02["lat"], s=180, facecolor="none",
                   edgecolor="yellow", lw=2, zorder=12, label="02 top-5")
        ax.scatter(sub03["lon"], sub03["lat"], s=180, facecolor="none",
                   edgecolor="cyan", lw=2, marker="s", zorder=12, label="03 top-5")
        for i, (_, row) in enumerate(sub02.iterrows(), 1):
            ax.annotate(f"02#{i}", (row["lon"], row["lat"]), xytext=(7, 7),
                        textcoords="offset points", fontsize=8,
                        color="yellow", weight="bold", zorder=13,
                        path_effects=[patheffects.withStroke(linewidth=1.5, foreground="black")])
        for i, (_, row) in enumerate(sub03.iterrows(), 1):
            ax.annotate(f"03#{i}", (row["lon"], row["lat"]), xytext=(-7, -10),
                        textcoords="offset points", fontsize=8,
                        color="cyan", weight="bold", zorder=13,
                        path_effects=[patheffects.withStroke(linewidth=1.5, foreground="black")])

    axes[0].set_title(f"02 score: {target} ({scope})")
    axes[1].set_title(f"03 score: {target} ({scope})")
    axes[2].set_title("difference (03 − 02)")
    axes[0].legend(loc="lower right", fontsize=8)
    fig.tight_layout()
    fig.savefig(fig_path, dpi=130)
    plt.close(fig)
    print(f"  wrote {fig_path}")


def main():
    FIGDIR.mkdir(parents=True, exist_ok=True)
    litho = gpd.read_file(PROJ02 / "data/raw/cgs_lithology_extended.geojson")
    faults_all = gpd.read_file(PROJ02 / "data/raw/cgs_faults_extended.geojson")
    fault_lines = faults_all[faults_all["LTYPE"].astype(str).str.startswith("fault")]
    fr = litho[litho["PTYPE"].isin(["KJf", "KJfs", "KJfm"])]
    um = litho[litho["PTYPE"] == "um"]
    water = litho[litho["PTYPE"] == "water"]
    water_geom = water.geometry.union_all() if not water.empty else None
    cands02 = pd.read_csv(DERIVED02 / "candidates.csv")
    cands03 = pd.read_csv(DERIVED / "candidates03.csv")

    for target in ["talc", "Mn_chert", "limestone", "blueschist"]:
        for scope in ["primary", "extended"]:
            render(target, scope, FIGDIR / f"compare_{target}_{scope}.png",
                   litho, faults_all, um, water, water_geom, fault_lines, fr,
                   cands02, cands03)


if __name__ == "__main__":
    main()
