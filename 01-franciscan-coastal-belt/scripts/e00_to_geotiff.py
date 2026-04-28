"""Convert ArcInfo Export GRD (.e00) files to GeoTIFF.

SIM 3188 ships its merged aeromagnetic grid as `.e00` (ArcInfo Export) which
rasterio's bundled GDAL doesn't read. The format is small and regular enough
to parse directly: 6 header lines then fixed-width 14-char Fortran-style
floats, 5 per line, row-major from north (top) to south (bottom).
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import rasterio
from rasterio.transform import from_origin

# SIM 3188 native datum is NAD27 UTM Zone 10N. The data release uses NAD27
# for lat/lon (xyz files) and "_utm" filenames without explicit datum.
# NAD27/UTM 10N = EPSG:26710.
NAD27_UTM10N = "EPSG:26710"


def parse_e00_grid(path: Path) -> tuple[np.ndarray, dict]:
    with path.open() as f:
        # Line 1: EXP marker + source filename (ignore)
        f.readline()
        # Line 2: GRD <type>
        grd = f.readline().split()
        assert grd[0] == "GRD", f"Not a GRD file: {grd}"
        # Line 3: ncols nrows celltype nodata
        ncols_str, nrows_str, rest = (
            f.readline().rstrip().rsplit(" ", 1)[0].split()[0],
            None,
            None,
        )
        # The header line is fixed-width: 10c ncols, 10c nrows, then a 1-char type
        # immediately followed by the no-data value as a Fortran E-format float.
        # Re-parse from scratch:
        f.seek(0)
        f.readline()
        f.readline()
        h3 = f.readline().rstrip()
        # Format: 2I10, 1X, I1, E*  →  ncols[0:10], nrows[10:20], space, celltype[21], nodata[22:]
        ncols = int(h3[:10])
        nrows = int(h3[10:20])
        celltype = int(h3[21:22])
        nodata = float(h3[22:])
        # Line 4: cellsize_x cellsize_y
        h4 = f.readline().split()
        dx, dy = float(h4[0]), float(h4[1])
        # Line 5: xmin ymin
        h5 = f.readline().split()
        xmin, ymin = float(h5[0]), float(h5[1])
        # Line 6: xmax ymax
        h6 = f.readline().split()
        xmax, ymax = float(h6[0]), float(h6[1])

        # Each row of `ncols` values is padded with no-data sentinels to land
        # on a 5-value boundary, so the actual stride in the file is
        # `stored_per_row = ((ncols + 4) // 5) * 5`. Without accounting for
        # this padding the values shift progressively across rows, producing
        # the diagonal-stripe artifact that confused earlier parsing attempts.
        stored_per_row = ((ncols + 4) // 5) * 5
        total = stored_per_row * nrows
        flat = np.empty(total, dtype=np.float32)
        i = 0
        for line in f:
            stripped = line.rstrip("\n")
            if not stripped:
                continue
            for k in range(0, len(stripped), 14):
                tok = stripped[k : k + 14]
                if len(tok) < 14:
                    break
                flat[i] = float(tok)
                i += 1
                if i >= total:
                    break
            if i >= total:
                break

    if i != total:
        raise ValueError(f"expected {total} padded values, got {i}")

    # Row-major (C order), top-down. Row 0 = north (ymax), col 0 = west
    # (xmin); slice off the per-row padding columns.
    arr = flat.reshape(nrows, stored_per_row)[:, :ncols].copy()
    # nodata is the float32 sentinel (~-3.4e38). Any real magnetic value is
    # within ±1e5 nT, so anything beyond ±1e30 is a missing cell.
    arr = np.where(np.abs(arr) > 1e30, np.nan, arr)

    info = {
        "ncols": ncols,
        "nrows": nrows,
        "celltype": celltype,
        "nodata_raw": nodata,
        "dx": dx,
        "dy": dy,
        "xmin": xmin,
        "ymin": ymin,
        "xmax": xmax,
        "ymax": ymax,
    }
    return arr, info


def write_geotiff(arr: np.ndarray, info: dict, out: Path, crs: str) -> None:
    transform = from_origin(info["xmin"], info["ymax"], info["dx"], info["dy"])
    profile = {
        "driver": "GTiff",
        "height": info["nrows"],
        "width": info["ncols"],
        "count": 1,
        "dtype": "float32",
        "crs": crs,
        "transform": transform,
        "nodata": np.nan,
        "compress": "deflate",
        "predictor": 3,
        "tiled": True,
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(out, "w", **profile) as dst:
        dst.write(arr.astype("float32"), 1)


def main() -> int:
    raw = Path("/home/dauglyon/projects/ceramaps/01-franciscan-coastal-belt/data/raw/sim3188_database")
    derived = Path("/home/dauglyon/projects/ceramaps/01-franciscan-coastal-belt/data/derived")

    targets = [
        ("sheet1a_utm.e00", "sheet1a_utm.tif", "Mosaic aeromagnetic map"),
        ("sheet1b_utm.e00", "sheet1b_utm.tif", "Merged aeromagnetic map"),
        ("sheet2_utm.e00", "sheet2_utm.tif", "Residual aeromagnetic map"),
    ]

    for src_name, dst_name, label in targets:
        src = raw / src_name
        dst = derived / dst_name
        print(f"converting {src_name} ({label}) ...")
        arr, info = parse_e00_grid(src)
        finite = np.isfinite(arr)
        print(
            f"  shape={arr.shape}  "
            f"finite={finite.sum()}/{arr.size}  "
            f"range=[{np.nanmin(arr):.1f}, {np.nanmax(arr):.1f}] nT  "
            f"extent x:[{info['xmin']:.1f},{info['xmax']:.1f}] y:[{info['ymin']:.1f},{info['ymax']:.1f}]"
        )
        write_geotiff(arr, info, dst, NAD27_UTM10N)
        print(f"  wrote {dst}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
