"""Inspect the .e00 file at the boundary between the GRD body and any
following ArcInfo section. Find where the EOGLOG marker is and dump context."""
from pathlib import Path

P = Path("/home/dauglyon/projects/ceramaps/01-franciscan-coastal-belt/data/raw/sim3188_database/sheet1b_utm.e00")

text = P.read_text()
idx = text.find("EOG")
print(f"first EOG marker at char {idx}")
print(f"context (chars idx-200..idx+200):")
print(repr(text[max(0, idx - 200) : idx + 200]))
print()

# How many lines before the EOG marker?
header_end = 0
for _ in range(6):
    header_end = text.find("\n", header_end) + 1
body = text[header_end:idx]
n_lines = body.count("\n")
print(f"body lines before EOG: {n_lines}")
print(f"body chars before EOG: {len(body)}")
# 5 values × 14 chars + 1 newline = 71 chars per line; 241,668 lines = 17,158,428 chars
print(f"expected for 882×1370 in 5-per-line: lines={882*1370/5:.0f}, chars={882*1370/5*71:.0f}")
