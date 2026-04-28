"""Phase 3 — render candidate maps per target × scope.

For each target, draw a 2-panel figure:
  left: PRIMARY-bbox-internal score raster + top 10 candidate dots
  right: EXTENDED scope score raster + top 10 candidate dots

Overlay: Franciscan polygons, ultramafic, faults, MRDS prospects, PRIMARY box.
"""
from pathlib import Path

import geopandas as gpd
import matplotlib.patheffects as patheffects
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio

PROJ = Path("/home/dauglyon/projects/ceramaps/02-elk-big-river")
DERIVED = PROJ / "data/derived"
PRIMARY = (-123.85, 39.13, -123.62, 39.31)
EXTENDED = (-123.85, 39.00, -123.20, 39.50)


def primary_box(ax):
    w, s, e, n = PRIMARY
    ax.plot([w, e, e, w, w], [s, s, n, n, s], color="cyan", lw=2, zorder=10)


def render(target: str, fig_path: Path, litho, faults, um, mrds, cands):
    fig, axes = plt.subplots(1, 2, figsize=(20, 10))

    for ax, scope, bbox in zip(axes, ["primary", "extended"], [PRIMARY, EXTENDED]):
        with rasterio.open(DERIVED / f"score_{target}_{scope}.tif") as r:
            arr = r.read(1)
            extent = [r.bounds.left, r.bounds.right, r.bounds.bottom, r.bounds.top]
        im = ax.imshow(arr, extent=extent, origin="upper", cmap="plasma", vmin=0, vmax=1)
        plt.colorbar(im, ax=ax, label="score", shrink=0.6)

        litho[litho["PTYPE"].isin(["KJf", "KJfs", "KJfm"])].boundary.plot(
            ax=ax, color="lime", lw=1, alpha=0.8
        )
        if not um.empty:
            um.boundary.plot(ax=ax, color="purple", lw=2)
        fault_lines = faults[faults["LTYPE"].astype(str).str.startswith("fault")]
        fault_lines.plot(ax=ax, color="black", lw=0.4, alpha=0.6)

        # Top 10 candidate dots
        sub = cands[(cands["target"] == target) & (cands["scope"] == scope)].head(10)
        ax.scatter(
            sub["lon"],
            sub["lat"],
            s=180,
            facecolor="none",
            edgecolor="yellow",
            lw=1.8,
            zorder=8,
        )
        for i, (_, row) in enumerate(sub.iterrows(), 1):
            ax.annotate(
                f"#{i}",
                (row["lon"], row["lat"]),
                xytext=(6, 6),
                textcoords="offset points",
                fontsize=9,
                color="yellow",
                weight="bold",
                path_effects=[patheffects.withStroke(linewidth=2, foreground="black")],
            )

        # MRDS prospects (by commodity)
        if not mrds.empty:
            ax.scatter(
                mrds["lon"], mrds["lat"], s=24, color="white", edgecolor="black", lw=0.5, zorder=7
            )

        primary_box(ax)
        ax.set_xlim(bbox[0], bbox[2])
        ax.set_ylim(bbox[1], bbox[3])
        ax.set_aspect("equal")
        ax.set_xlabel("Longitude")
        ax.set_ylabel("Latitude")
        ax.set_title(f"{target} — {scope}")

    fig.tight_layout()
    fig.savefig(fig_path, dpi=140)
    plt.close(fig)
    print(f"  wrote {fig_path}")


def main():
    litho = gpd.read_file(PROJ / "data/raw/cgs_lithology_extended.geojson")
    faults = gpd.read_file(PROJ / "data/raw/cgs_faults_extended.geojson")
    um = litho[litho["PTYPE"] == "um"]
    mrds = pd.read_csv(DERIVED / "mrds_extended.csv").drop_duplicates("dep_id")
    mrds = mrds[mrds["ceramic_relevant"] == True]
    cands = pd.read_csv(DERIVED / "candidates.csv")

    figdir = DERIVED / "figs"
    figdir.mkdir(exist_ok=True)
    for target in ["talc", "Mn_chert", "limestone", "blueschist", "Cu_fault_hosted"]:
        render(target, figdir / f"candidates_{target}.png", litho, faults, um, mrds, cands)


if __name__ == "__main__":
    main()
