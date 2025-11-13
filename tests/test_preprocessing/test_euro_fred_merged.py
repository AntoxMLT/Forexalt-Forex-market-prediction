import runpy
import shutil
from pathlib import Path

import pandas as pd
import pytest


def _write_csv(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(rows)
    df.to_csv(path, index=False)


def test_euro_fred_merge_end_to_end(tmp_path: Path):
    repo = tmp_path / "repo"
    src_dir = repo / "src" / "preprocessing"
    proc_dir = repo / "data" / "processed"
    src_dir.mkdir(parents=True, exist_ok=True)
    proc_dir.mkdir(parents=True, exist_ok=True)

    euro_csv = proc_dir / "euro_merged.csv"
    fred_csv = proc_dir / "fred_merged.csv"

    _write_csv(
        euro_csv,
        rows=[
            {"date": "2015-01-01", "eu": 1.0},
            {"date": "2015-01-02", "eu": 2.0},
        ],
    )
    _write_csv(
        fred_csv,
        rows=[
            {"date": "2015-01-02", "fr": 20.0},
            {"date": "2015-01-03", "fr": 30.0},
        ],
    )

    real_script = (
        Path(__file__).resolve().parents[2] / "src" / "preprocessing" / "euro_fred_merged.py"
    )
    test_script = src_dir / "euro_fred_merged.py"
    shutil.copy(real_script, test_script)

    runpy.run_path(str(test_script))

    out_csv = proc_dir / "euro_fred_final.csv"
    assert out_csv.exists(), "Le script n'a pas écrit euro_fred_final.csv"

    out = pd.read_csv(out_csv, parse_dates=["date"]).sort_values("date")

    assert list(out["date"].dt.strftime("%Y-%m-%d")) == [
        "2015-01-01",
        "2015-01-02",
        "2015-01-03",
    ]

    assert {"eu", "fr"} <= set(out.columns)

    row_0101 = out[out["date"] == "2015-01-01"].iloc[0]
    row_0102 = out[out["date"] == "2015-01-02"].iloc[0]
    row_0103 = out[out["date"] == "2015-01-03"].iloc[0]

    assert row_0101["eu"] == pytest.approx(1.0)
    assert pd.isna(row_0101["fr"])

    assert row_0102["eu"] == pytest.approx(2.0)
    assert row_0102["fr"] == pytest.approx(20.0)

    assert pd.isna(row_0103["eu"])
    assert row_0103["fr"] == pytest.approx(30.0)
