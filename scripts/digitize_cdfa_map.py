"""Rebuild src/vineyard/data/cdfa_map_2014_2016.csv: the first year each vine was mapped as diseased.

Source: Fuchs, CDFA red blotch report, 25 March 2018, Fig. 1a (p. 3). Usage (needs pymupdf, not a project dependency):
    curl -L -o report.pdf "https://static.cdfa.ca.gov/PiercesDisease/reports%2f2018%2fFuchs%20Red%20Blotch%20Report%203.25.18.pdf"
    uv run --with pymupdf --with-editable . python scripts/digitize_cdfa_map.py report.pdf

Each vine is one coloured cell. Cumulative counts vs the report: 2014 304/305, 2015 463/461, 2016 548/547.
2017 (purple) is dropped: 739 vs 696 reported, unexplained. 23 gray cells (probably missing vines) count as healthy.
"""

import sys
from pathlib import Path

import numpy as np
import pymupdf

from vineyard.layout import FLASCO_ROW_LENGTHS

OUT = Path(__file__).resolve().parents[1] / "src" / "vineyard" / "data" / "cdfa_map_2014_2016.csv"
COLORS = {2014: (191, 0, 0), 2015: (0, 176, 80), 2016: (0, 112, 192), 2017: (191, 26, 230), 0: (255, 255, 255)}
# Grid in the 16x page render: left border of vine 0, top border of row 0, cell width and height (pixels).
X0, Y0, CELL_W, CELL_H = 215, 102, 27.5475, (1910 - 5 - 99) / 44

pix = pymupdf.open(sys.argv[1])[2].get_pixmap(matrix=pymupdf.Matrix(16, 16), clip=pymupdf.Rect(130, 395, 490, 520))
image = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width, pix.n)[..., :3]
years, refs = list(COLORS), np.array(list(COLORS.values()))
lines = ["row,pos,year"]
for row, length in enumerate(FLASCO_ROW_LENGTHS):
    for pos in range(length):
        y, x = int(Y0 + (row + 0.5) * CELL_H), int(X0 + (pos + 0.5) * CELL_W)
        color = np.median(image[y - 6 : y + 7, x - 4 : x + 5].reshape(-1, 3), axis=0)
        year = years[np.linalg.norm(refs - color, axis=1).argmin()]
        if year in (2014, 2015, 2016):
            lines.append(f"{row},{pos},{year}")
OUT.write_text("\n".join(lines) + "\n")
print(f"wrote {len(lines) - 1} vines to {OUT}")
