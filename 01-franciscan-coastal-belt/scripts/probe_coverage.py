"""Diagnostic: locate Franciscan polygons in the corridor and confirm whether
the merged aeromagnetic grid actually covers them."""
from pathlib import Path

import geopandas as gpd
import rasterio
from rasterio.warp import transform_bounds
from shapely.geometry import box

PROJ = Path("/home/dauglyon/projects/ceramaps/01-franciscan-coastal-belt")

CORRIDOR_WGS84 = (-123.85, 38.76, -123.30, 39.30)

gdf = gpd.read_file(PROJ / "data/raw/cgs_lithology_corridor.geojson")
bbox = gpd.GeoSeries([box(*CORRIDOR_WGS84)], crs="EPSG:4326")
gdf["geometry"] = gdf.geometry.intersection(bbox.union_all())
gdf = gdf[~gdf.geometry.is_empty].copy()

fr = gdf[gdf["PTYPE"].isin(["KJf", "KJfs", "KJfm"])].copy()
fr["centroid_lon"] = fr.geometry.centroid.x
fr["centroid_lat"] = fr.geometry.centroid.y
fr["area_km2"] = fr.geometry.to_crs("EPSG:26710").area / 1e6
print("Franciscan polygons in corridor:")
print(
    fr[["OBJECTID", "PTYPE", "area_km2", "centroid_lon", "centroid_lat"]].to_string(index=False)
)

with rasterio.open(PROJ / "data/derived/sheet1b_utm.tif") as r:
    print("raster crs:", r.crs)
    print("raster bounds UTM10:", r.bounds)
    print("raster bounds WGS84:", transform_bounds(r.crs, "EPSG:4326", *r.bounds))
    print("raster res (m):", r.res)
    print("raster shape:", r.shape)
