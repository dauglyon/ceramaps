"""Test the brief's claim: anomaly character changes at Point Arena (~38.91°N).

Hypothesis: north of Point Arena, anomalies are dominated by short-wavelength
peaks from exotic basalt blocks; south of Point Arena, anomalies are broad
graywacke-amplitude variations.

Operationalised checks:
  1. Residual (short-λ) amplitude statistics N vs S of 38.91°N within the
     corridor — N should have higher variance / heavier tails.
  2. Density of HGM peaks per km² N vs S — N should have more discrete peaks.
"""
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.mask import mask as rio_mask
from shapely.geometry import box, mapping

PROJ = Path("/home/dauglyon/projects/ceramaps/01-franciscan-coastal-belt")
CORRIDOR_WGS84 = (-123.85, 38.76, -123.30, 39.30)
SPLIT_LAT = 38.911  # Point Arena
NAD27 = "EPSG:4267"
UTM10_NAD27 = "EPSG:26710"


def stats(arr: np.ndarray, label: str) -> dict:
    a = arr[np.isfinite(arr)]
    if a.size == 0:
        return {"label": label, "n": 0}
    return {
        "label": label,
        "n": int(a.size),
        "area_km2": a.size * 0.04,  # 200 m × 200 m = 0.04 km²
        "mean": float(a.mean()),
        "abs_mean": float(np.abs(a).mean()),
        "std": float(a.std()),
        "p05": float(np.percentile(a, 5)),
        "p50": float(np.percentile(a, 50)),
        "p95": float(np.percentile(a, 95)),
        "max_abs": float(np.abs(a).max()),
        "frac_above_2sigma": float((np.abs(a - a.mean()) > 2 * a.std()).mean()),
        "frac_above_10nT": float((np.abs(a) > 10).mean()),
    }


def main():
    south = box(CORRIDOR_WGS84[0], CORRIDOR_WGS84[1], CORRIDOR_WGS84[2], SPLIT_LAT)
    north = box(CORRIDOR_WGS84[0], SPLIT_LAT, CORRIDOR_WGS84[2], CORRIDOR_WGS84[3])
    sides = gpd.GeoSeries([south, north], crs="EPSG:4326").to_crs(UTM10_NAD27)

    # Raster amplitude stats on residual + merged grids
    rows = []
    for which, path in [("residual", "sheet2_utm.tif"), ("merged", "sheet1b_utm.tif")]:
        with rasterio.open(PROJ / "data/derived" / path) as r:
            for label, geom in zip(["south", "north"], sides):
                out, _ = rio_mask(r, [mapping(geom)], crop=True, nodata=np.nan, filled=True)
                s = stats(out[0], f"{which}_{label}")
                s["grid"] = which
                s["side"] = label
                rows.append(s)
    df = pd.DataFrame(rows)
    print("=== amplitude stats N vs S of Point Arena ===")
    cols = ["grid", "side", "n", "area_km2", "mean", "abs_mean", "std", "p05", "p95", "max_abs", "frac_above_10nT"]
    print(df[cols].to_string(index=False, float_format=lambda v: f"{v:.3f}"))

    # HGM peak density N vs S
    big = pd.read_csv(
        PROJ / "data/raw/sim3188_database/grad_big.xyz",
        sep=r"\s+",
        header=None,
        names=["lon", "lat", "amp"],
        engine="python",
    )
    small = pd.read_csv(
        PROJ / "data/raw/sim3188_database/grad_small.xyz",
        sep=r"\s+",
        header=None,
        names=["lon", "lat", "amp"],
        engine="python",
    )

    def in_box(df, b):
        return df[(df.lon >= b[0]) & (df.lon <= b[2]) & (df.lat >= b[1]) & (df.lat <= b[3])]

    print("\n=== HGM peak density (peaks/km²) N vs S of Point Arena ===")
    south_b = (CORRIDOR_WGS84[0], CORRIDOR_WGS84[1], CORRIDOR_WGS84[2], SPLIT_LAT)
    north_b = (CORRIDOR_WGS84[0], SPLIT_LAT, CORRIDOR_WGS84[2], CORRIDOR_WGS84[3])
    south_geom_utm, north_geom_utm = list(sides)
    south_area = south_geom_utm.area / 1e6
    north_area = north_geom_utm.area / 1e6

    rows2 = []
    for label, df_, b, area in [
        ("big_south", big, south_b, south_area),
        ("big_north", big, north_b, north_area),
        ("small_south", small, south_b, south_area),
        ("small_north", small, north_b, north_area),
    ]:
        sub = in_box(df_, b)
        rows2.append(
            {
                "set": label,
                "n_peaks": len(sub),
                "area_km2": round(area, 1),
                "peaks_per_km2": round(len(sub) / area, 3),
                "mean_amp": round(sub["amp"].mean(), 4) if len(sub) else None,
                "p95_amp": round(sub["amp"].quantile(0.95), 4) if len(sub) else None,
            }
        )
    print(pd.DataFrame(rows2).to_string(index=False))

    df.to_csv(PROJ / "data/derived/point_arena_split.csv", index=False)
    print(f"\nwrote {PROJ / 'data/derived/point_arena_split.csv'}")


if __name__ == "__main__":
    main()
