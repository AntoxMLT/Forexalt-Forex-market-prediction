from pathlib import Path

import pandas as pd
import pytest

from forexalt.preprocessing.euro_fred_merged import merge_final


def _write_csv(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(rows)
    df.to_csv(path, index=False)


def test_euro_fred_merge_end_to_end(tmp_path: Path):
    # Setup temporary processed directory mimic
    proc = tmp_path / "data" / "processed"
    proc.mkdir(parents=True, exist_ok=True)

    euro_csv = proc / "euro_merged.csv"
    fred_csv = proc / "fred_merged.csv"
    out_csv = proc / "euro_fred_final.csv"

    _write_csv(
        euro_csv,
        [
            {"date": "2015-01-01", "eu": 1.0},
            {"date": "2015-01-02", "eu": 2.0},
        ],
    )

    _write_csv(
        fred_csv,
        [
            {"date": "2015-01-02", "fr": 20.0},
            {"date": "2015-01-03", "fr": 30.0},
        ],
    )

    # Call the function directly
    merge_final(euro_csv, fred_csv, out_csv)

    # Assertions
    assert out_csv.exists(), "Expected output CSV was not created."

    df = pd.read_csv(out_csv, parse_dates=["date"]).sort_values("date")

    assert list(df["date"].dt.strftime("%Y-%m-%d")) == [
        "2015-01-01",
        "2015-01-02",
        "2015-01-03",
    ]

    assert {"eu", "fr"} <= set(df.columns)

    # Row checks
    row1 = df[df["date"] == "2015-01-01"].iloc[0]
    row2 = df[df["date"] == "2015-01-02"].iloc[0]
    row3 = df[df["date"] == "2015-01-03"].iloc[0]

    assert row1["eu"] == pytest.approx(1.0)
    assert pd.isna(row1["fr"])

    assert row2["eu"] == pytest.approx(2.0)
    assert row2["fr"] == pytest.approx(20.0)

    assert pd.isna(row3["eu"])
    assert row3["fr"] == pytest.approx(30.0)
