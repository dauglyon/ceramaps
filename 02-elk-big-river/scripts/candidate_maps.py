"""Phase 3 — render candidate maps per target × scope.

For each target, draws a 2-panel figure with:
  left: PRIMARY-bbox-internal score raster + top 10 candidate dots
  right: EXTENDED scope score raster + top 10 candidate dots

Overlays: ocean (water polygon, light blue), coastline (its boundary, dark
line), Franciscan polygons, ultramafic, faults, MRDS prospects, town
markers, PRIMARY box. Score rasters are masked to land only so the
western edge ends at the actual coastline rather than fading into a
land-data gap.
"""
from pathlib import Path

import geopandas as gpd
import matplotlib.patches as mpatches
import matplotlib.patheffects as patheffects
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio
from rasterio.features import rasterize

PROJ = Path("/home/dauglyon/projects/ceramaps/02-elk-big-river")
DERIVED = PROJ / "data/derived"
PRIMARY = (-123.85, 39.13, -123.62, 39.31)
EXTENDED = (-123.85, 39.00, -123.20, 39.50)

TOWNS = [
    ("Mendocino", -123.7993, 39.305),
    ("Big River", -123.79, 39.30),
    ("Albion", -123.7682, 39.227),
    ("Elk", -123.7186, 39.130),
    ("Caspar", -123.815, 39.36),
]


def land_mask_for(score_path: Path, water_geom):
    """Return a boolean array (same shape as the score raster) where
    True = land. Cells whose centre falls inside `water_geom` are False."""
    with rasterio.open(score_path) as r:
        if water_geom is None or water_geom.is_empty:
            return np.ones((r.height, r.width), dtype=bool)
        water_raster = rasterize(
            [(water_geom, 1)],
            out_shape=(r.height, r.width),
            transform=r.transform,
            all_touched=False,
            dtype="uint8",
        )
    return water_raster == 0


def primary_box(ax, **kwargs):
    w, s, e, n = PRIMARY
    ax.plot(
        [w, e, e, w, w],
        [s, s, n, n, s],
        color=kwargs.get("color", "cyan"),
        lw=kwargs.get("lw", 2),
        zorder=10,
    )


def render_panel(ax, score_path, scope_bbox, litho, faults, um, mrds, sub_cands, water):
    with rasterio.open(score_path) as r:
        arr = r.read(1)
        extent = [r.bounds.left, r.bounds.right, r.bounds.bottom, r.bounds.top]
    land = land_mask_for(score_path, water.geometry.union_all() if not water.empty else None)
    arr_masked = np.where(land, arr, np.nan)

    # Ocean fill underneath
    if not water.empty:
        water.plot(ax=ax, color="#cce4f3", edgecolor="none", zorder=0)

    im = ax.imshow(arr_masked, extent=extent, origin="upper", cmap="plasma", vmin=0, vmax=1, zorder=1)
    plt.colorbar(im, ax=ax, label="score", shrink=0.6)

    # Coastline = water polygon boundary
    if not water.empty:
        water.boundary.plot(ax=ax, color="#1f4f70", lw=1, zorder=2)

    # Lithology overlays
    litho[litho["PTYPE"].isin(["KJf", "KJfs", "KJfm"])].boundary.plot(
        ax=ax, color="lime", lw=0.9, alpha=0.9, zorder=3
    )
    if not um.empty:
        um.boundary.plot(ax=ax, color="purple", lw=2, zorder=4)
    fault_lines = faults[faults["LTYPE"].astype(str).str.startswith("fault")]
    fault_lines.plot(ax=ax, color="black", lw=0.4, alpha=0.7, zorder=3)

    # Town markers
    for name, lon, lat in TOWNS:
        if scope_bbox[0] <= lon <= scope_bbox[2] and scope_bbox[1] <= lat <= scope_bbox[3]:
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

    # MRDS prospects (white dots; over-plotted so they're clearly on land/at coast)
    if not mrds.empty:
        ax.scatter(
            mrds["lon"],
            mrds["lat"],
            s=20,
            color="white",
            edgecolor="black",
            lw=0.5,
            zorder=7,
        )

    # Top-10 candidate circles
    ax.scatter(
        sub_cands["lon"],
        sub_cands["lat"],
        s=180,
        facecolor="none",
        edgecolor="yellow",
        lw=1.8,
        zorder=8,
    )
    for i, (_, row) in enumerate(sub_cands.iterrows(), 1):
        ax.annotate(
            f"#{i}",
            (row["lon"], row["lat"]),
            xytext=(6, 6),
            textcoords="offset points",
            fontsize=9,
            color="yellow",
            weight="bold",
            zorder=11,
            path_effects=[patheffects.withStroke(linewidth=2, foreground="black")],
        )

    primary_box(ax)
    ax.set_xlim(scope_bbox[0], scope_bbox[2])
    ax.set_ylim(scope_bbox[1], scope_bbox[3])
    # Latitude correction: 1 deg lon ≈ cos(lat) deg lat at latitude 39°N
    ax.set_aspect(1.0 / np.cos(np.radians(39.2)))
    ax.set_xlabel("Longitude")
    ax.set_ylabel("Latitude")


def render(target: str, fig_path: Path, litho, faults, um, water, mrds, cands):
    fig, axes = plt.subplots(1, 2, figsize=(20, 10))
    for ax, scope, bbox in zip(axes, ["primary", "extended"], [PRIMARY, EXTENDED]):
        sub = cands[(cands["target"] == target) & (cands["scope"] == scope)].head(10)
        render_panel(
            ax,
            DERIVED / f"score_{target}_{scope}.tif",
            bbox,
            litho,
            faults,
            um,
            mrds,
            sub,
            water,
        )
        ax.set_title(f"{target} — {scope}")
    fig.tight_layout()
    fig.savefig(fig_path, dpi=140)
    plt.close(fig)
    print(f"  wrote {fig_path}")


def main():
    litho = gpd.read_file(PROJ / "data/raw/cgs_lithology_extended.geojson")
    faults = gpd.read_file(PROJ / "data/raw/cgs_faults_extended.geojson")
    um = litho[litho["PTYPE"] == "um"]
    water = litho[litho["PTYPE"] == "water"]
    mrds = pd.read_csv(DERIVED / "mrds_extended.csv").drop_duplicates("dep_id")
    mrds = mrds[mrds["ceramic_relevant"] == True]
    cands = pd.read_csv(DERIVED / "candidates.csv")

    figdir = DERIVED / "figs"
    figdir.mkdir(exist_ok=True)
    for target in ["talc", "Mn_chert", "limestone", "blueschist", "Cu_fault_hosted"]:
        render(target, figdir / f"candidates_{target}.png", litho, faults, um, water, mrds, cands)


if __name__ == "__main__":
    main()
