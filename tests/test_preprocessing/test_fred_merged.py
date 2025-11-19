from pathlib import Path

import pandas as pd
import pytest

from forexalt.preprocessing import fred_merged as fm


# Utility function to create mock FRED CSV files
def _write_csv(tmp_path: Path, name: str, rows: list[tuple[str, str]]) -> Path:
    """
    Write a minimal 2-column FRED CSV:
    - First column: DATE
    - Second column: VALUE
    """
    path = tmp_path / name
    content = "DATE,VALUE\n" + "\n".join(f"{d},{v}" for d, v in rows)
    path.write_text(content, encoding="utf-8")
    return path


# Test suite
class TestFredMerged:
    # col_name_from
    def test_col_name_from(self):
        assert fm.col_name_from("fred_UNRATE.csv") == "UNRATE"
        assert fm.col_name_from("fred_T10Y3M.csv") == "T10Y3M"
        assert fm.col_name_from("UNRATE.csv") == "UNRATE"

    # read_series()
    def test_read_series_daily_with_weekend_fill(self, tmp_path, monkeypatch):
        monkeypatch.setattr(fm, "RAW_DIR", tmp_path)

        rows = [
            ("2023-01-02", "100"),
            ("2023-01-03", "101"),
            ("2023-01-04", "102"),
            ("2023-01-05", "103"),
            ("2023-01-06", "104"),
            ("2023-01-09", "105"),
        ]
        _write_csv(tmp_path, "fred_TEST_DAILY.csv", rows)

        df = fm.read_series("fred_TEST_DAILY.csv")
        assert set(df.columns) == {"date", "TEST_DAILY"}

        # weekend expansion
        assert pd.Timestamp("2023-01-08") in set(df["date"])
        wknd = df[(df["date"] >= "2023-01-07") & (df["date"] <= "2023-01-08")]
        assert (wknd["TEST_DAILY"] == 104).all()

    def test_read_series_weekly_expansion(self, tmp_path, monkeypatch):
        monkeypatch.setattr(fm, "RAW_DIR", tmp_path)

        rows = [
            ("2023-01-02", "10"),
            ("2023-01-09", "20"),
            ("2023-01-16", "30"),
        ]
        _write_csv(tmp_path, "fred_TEST_WEEKLY.csv", rows)

        df = fm.read_series("fred_TEST_WEEKLY.csv")

        week = df[(df["date"] >= "2023-01-02") & (df["date"] <= "2023-01-08")]
        assert len(week) == 7
        assert week["TEST_WEEKLY"].nunique() == 1
        assert week["TEST_WEEKLY"].iloc[0] == pytest.approx(10)

    def test_read_series_monthly_7char(self, tmp_path, monkeypatch):
        monkeypatch.setattr(fm, "RAW_DIR", tmp_path)

        rows = [("2023-01", "1.5"), ("2023-02", "2.5")]
        _write_csv(tmp_path, "fred_TEST_MON7.csv", rows)

        df = fm.read_series("fred_TEST_MON7.csv")

        jan = df[(df["date"] >= "2023-01-01") & (df["date"] <= "2023-01-31")]
        feb = df[(df["date"] >= "2023-02-01") & (df["date"] <= "2023-02-28")]

        assert len(jan) == 31 and len(feb) == 28
        assert jan["TEST_MON7"].nunique() == 1
        assert feb["TEST_MON7"].nunique() == 1
        assert feb["TEST_MON7"].iloc[0] == pytest.approx(2.5)

    def test_read_series_monthly_first_day(self, tmp_path, monkeypatch):
        monkeypatch.setattr(fm, "RAW_DIR", tmp_path)

        rows = [
            ("2023-01-01", "11"),
            ("2023-02-01", "22"),
            ("2023-03-01", "33"),
        ]
        _write_csv(tmp_path, "fred_TEST_MONFD.csv", rows)

        df = fm.read_series("fred_TEST_MONFD.csv")

        feb = df[(df["date"] >= "2023-02-01") & (df["date"] <= "2023-02-28")]
        assert len(feb) == 28
        assert feb["TEST_MONFD"].nunique() == 1
        assert feb["TEST_MONFD"].iloc[0] == pytest.approx(22)

    def test_read_series_annual_4char(self, tmp_path, monkeypatch):
        monkeypatch.setattr(fm, "RAW_DIR", tmp_path)

        rows = [("2022", "7.0"), ("2023", "8.0")]
        _write_csv(tmp_path, "fred_TEST_YR4.csv", rows)

        df = fm.read_series("fred_TEST_YR4.csv")

        y2022 = df[(df["date"] >= "2022-01-01") & (df["date"] <= "2022-12-31")]
        assert len(y2022) == 365
        assert y2022["TEST_YR4"].nunique() == 1
        assert y2022["TEST_YR4"].iloc[0] == pytest.approx(7.0)

    def test_read_series_annual_first_day(self, tmp_path, monkeypatch):
        monkeypatch.setattr(fm, "RAW_DIR", tmp_path)

        rows = [
            ("2020-01-01", "1"),
            ("2021-01-01", "2"),
            ("2022-01-01", "3"),
        ]
        _write_csv(tmp_path, "fred_TEST_YRFD.csv", rows)

        df = fm.read_series("fred_TEST_YRFD.csv")

        y2021 = df[(df["date"] >= "2021-01-01") & (df["date"] <= "2021-12-31")]
        assert len(y2021) == 365
        assert y2021["TEST_YRFD"].nunique() == 1
        assert y2021["TEST_YRFD"].iloc[0] == pytest.approx(2)

    def test_read_series_missing_file(self, tmp_path, monkeypatch, caplog):
        monkeypatch.setattr(fm, "RAW_DIR", tmp_path)

        caplog.clear()
        with caplog.at_level("WARNING"):
            df = fm.read_series("fred_DOES_NOT_EXIST.csv")

        assert df.empty
        assert "Missing file (skipped): fred_DOES_NOT_EXIST.csv" in caplog.text

    # merge_wide()
    def test_merge_wide_outer_join(self, tmp_path, monkeypatch):
        monkeypatch.setattr(fm, "RAW_DIR", tmp_path)

        _write_csv(tmp_path, "fred_SERA.csv", [("2023-01", "10")])
        _write_csv(tmp_path, "fred_SERB.csv", [("2023-02-03", "21.0")])

        a = fm.read_series("fred_SERA.csv")
        b = fm.read_series("fred_SERB.csv")

        wide = pd.merge(a, b, on="date", how="outer").sort_values("date")

        assert {"SERA", "SERB"} <= set(wide.columns)
        assert pd.Timestamp("2023-01-01") in set(wide["date"])
        assert pd.Timestamp("2023-02-03") in set(wide["date"])

    # save()
    def test_save_produces_csv_and_filters_2015(self, tmp_path, monkeypatch, caplog):
        monkeypatch.setattr(fm, "RAW_DIR", tmp_path)

        out_csv = tmp_path / "processed" / "fred_merged.csv"
        monkeypatch.setattr(fm, "OUT_PATH", out_csv)

        _write_csv(tmp_path, "fred_AAA.csv", [("2014-12-01", "1.0"), ("2015-01-01", "2.0")])
        _write_csv(tmp_path, "fred_BBB.csv", [("2015-02", "3.0")])

        monkeypatch.setattr(fm, "FILES", ["fred_AAA.csv", "fred_BBB.csv"])

        caplog.clear()
        with caplog.at_level("INFO"):
            fm.save()

        assert out_csv.exists()

        df = pd.read_csv(out_csv, parse_dates=["date"])
        assert (df["date"] >= pd.Timestamp("2015-01-01")).all()
        assert {"date", "AAA", "BBB"} <= set(df.columns)
