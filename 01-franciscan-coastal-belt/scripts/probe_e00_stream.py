"""Stream-parse the .e00 body, treating it as a sequence of 14-char tokens
ignoring line boundaries. Compare value counts."""
from pathlib import Path
import numpy as np

P = Path("/home/dauglyon/projects/ceramaps/01-franciscan-coastal-belt/data/raw/sim3188_database/sheet1b_utm.e00")

with P.open() as f:
    for _ in range(6):
        f.readline()
    body = f.read()

# Body has 5 values per line (70 chars) + newlines, plus footer sections.
# Strip newlines, slice by 14, but first detect where the GRD body ends.
no_nl = body.replace("\n", "")
print(f"raw body chars (no newlines): {len(no_nl)}")
print(f"first 70 chars: {no_nl[:70]!r}")

# Try parsing tokens until we hit a non-float
tokens = []
for k in range(0, len(no_nl), 14):
    tok = no_nl[k : k + 14]
    if len(tok) < 14:
        break
    try:
        tokens.append(float(tok))
    except ValueError:
        print(f"stopped at token {k//14} (offset {k}): {tok!r}")
        break

print(f"parsed {len(tokens)} tokens; expected {882*1370} = {882*1370}")
arr = np.array(tokens[: 882 * 1370], dtype=np.float32)
arr = np.where(np.abs(arr) > 1e30, np.nan, arr)
print(f"finite count: {np.isfinite(arr).sum()}")
print(f"value range (finite): {np.nanmin(arr):.2f} .. {np.nanmax(arr):.2f}")

# Now check line-by-line vs no-newlines parsing
print()
print("LINE-BY-LINE check:")
with P.open() as f:
    for _ in range(6):
        f.readline()
    n_body_lines = 0
    bad = 0
    for line in f:
        s = line.rstrip("\n")
        if not s:
            continue
        if len(s) % 14 != 0:
            bad += 1
            if bad < 5:
                print(f"  irregular line len={len(s)}: {s!r}")
        n_body_lines += 1
        if n_body_lines >= 241668 + 5:
            break
print(f"  body lines scanned: {n_body_lines}, irregular: {bad}")
