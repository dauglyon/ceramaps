"""Test alternate scan-orders for the .e00 GRD body to find the one that
produces a continuous aeromagnetic surface."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

P = Path("/home/dauglyon/projects/ceramaps/01-franciscan-coastal-belt/data/raw/sim3188_database/sheet1b_utm.e00")

with P.open() as f:
    for _ in range(6):
        f.readline()
    n = 882 * 1370
    raw = np.empty(n, dtype=np.float64)
    i = 0
    for line in f:
        s = line.rstrip("\n")
        if not s:
            continue
        for k in range(0, len(s), 14):
            tok = s[k : k + 14]
            if len(tok) < 14:
                break
            raw[i] = float(tok)
            i += 1
            if i >= n:
                break
        if i >= n:
            break
arr = raw.astype(np.float32)
print(f"parsed {arr.size} values; first 5 raw: {arr[:5]}")

base_C = arr.reshape(1370, 882)  # row-major
variants = {
    "C_no_flip": base_C,
    "C_flipud": np.flipud(base_C),
    "C_fliplr": np.fliplr(base_C),
    "C_flip_both": np.flipud(np.fliplr(base_C)),
}

fig, axes = plt.subplots(2, 2, figsize=(14, 14))
for ax, (label, a) in zip(axes.flatten(), variants.items()):
    a_vals = np.where(np.abs(a) > 1e30, np.nan, a)
    im = ax.imshow(a_vals, cmap="RdBu_r", vmin=-200, vmax=200)
    plt.colorbar(im, ax=ax, shrink=0.6, label="nT")
    ax.set_title(f"{label}  shape={a.shape}")
    ax.set_xlabel("col"); ax.set_ylabel("row")

out = Path("/home/dauglyon/projects/ceramaps/01-franciscan-coastal-belt/data/derived/e00_order_variants.png")
fig.tight_layout()
fig.savefig(out, dpi=110)
print(f"wrote {out}")
