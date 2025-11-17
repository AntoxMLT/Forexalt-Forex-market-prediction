import textwrap
from pathlib import Path

import pandas as pd
import pytest

from forexalt.preprocessing import eurostat_merged as em


def _write_tsv(tmp_path: Path, name: str, content: str) -> Path:
    p = tmp_path / name
    p.write_text(textwrap.dedent(content).lstrip("\n"), encoding="utf-8")
    return p


def test_col_name_from():
    assert em.col_name_from("prc_hicp_manr.tsv") == "prc_hicp_manr"
    assert em.col_name_from("folder/tec00001.tsv") == "tec00001"
    assert em.col_name_from("x.Y.Z") == "Z"


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("2024-02-29", "2024-02-29"),
        ("2024-02", "2024-02"),
        ("2024M01", "2024-01"),
        ("2024Q1", "2024-01"),
        ("2024Q2", "2024-04"),
        ("2024Q3", "2024-07"),
        ("2024Q4", "2024-10"),
        ("2024", "2024-01"),
        (" 2024M12 ", "2024-12"),
        ("bad", None),
    ],
)
def test_parse_date_label(raw, expected):
    assert em._parse_date_label(raw) == expected


@pytest.mark.parametrize(
    "raw,expected",
    [
        (None, None),
        (":", None),
        ("", None),
        ("123.4", 123.4),
        ("123,4", 123.4),
        ("123.4 p", 123.4),
        ("  99,1 u  ", 99.1),
        ("abc", None),
    ],
)
def test_clean_value(raw, expected):
    out = em._clean_value(raw)
    if expected is None:
        assert pd.isna(out) or out is None
    else:
        assert out == pytest.approx(expected)


def test_pick_geo_row_prefers_preferred_geos():
    df = pd.DataFrame(
        {
            "geo\\time": ["DE unit=X", "EU27_2020 unit=Y", "FR unit=Z"],
            "2024M01": ["1", "2", "3"],
            "2024M02": ["4", "5", "6"],
        }
    )
    row = em._pick_geo_row(df)
    assert "FR" in str(row.iloc[0]) or "EU27_2020" in str(row.iloc[0])


def test_read_series_tsv_daily_and_monthly_expansion(tmp_path, monkeypatch):
    monkeypatch.setattr(em, "RAW_DIR", tmp_path)
