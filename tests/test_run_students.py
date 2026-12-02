"""End-to-end on a toy block: the pipeline writes every output and every report section."""

import numpy as np
import polars as pl

from vineyard.config import VineyardConfig
from vineyard.layout import build_layout
from vineyard.run_students import run_all, totals

CFG = VineyardConfig(layout="rectangle", n_rows=8, vines_per_row=12)


def test_pipeline_on_toy_block(tmp_path):
    layout = build_layout(CFG)
    year = np.zeros(layout.n_vines, dtype=int)
    year[[10, 11, 23]], year[[22, 35]], year[[34, 47, 46]] = 2014, 2015, 2016
    assert totals(year) == [3, 5, 8]
    path = run_all(layout, year, CFG, 4, tmp_path, days=60, n_jobs=1)
    text = path.read_text()
    for heading in ("## 1. Introduction", "### Decisions", "### What R0 means", "## 2. Results", "## 3. Accuracy"):
        assert heading in text
    runs = pl.read_parquet(tmp_path / "students_in_rows_runs.parquet")
    assert runs.height == 8 and runs["start"].n_unique() == 2
    days = pl.read_parquet(tmp_path / "students_in_rows_days.parquet")
    d0 = np.array(days.filter(pl.col("start") == "D")["infection_day"][0])
    assert np.array_equal(d0 == 0, year == 2014)
    print(text)
