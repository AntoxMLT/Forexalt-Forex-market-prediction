from pathlib import Path
from types import SimpleNamespace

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

    def test_read_series_empty_file_returns_empty(self, tmp_path, monkeypatch):
        """An empty CSV (header only) should return an empty DataFrame."""
        monkeypatch.setattr(fm, "RAW_DIR", tmp_path)

        # Header only, no data rows
        path = tmp_path / "fred_EMPTY.csv"
        path.write_text("DATE,VALUE\n", encoding="utf-8")

        df = fm.read_series("fred_EMPTY.csv")
        assert df.empty
        assert list(df.columns) == ["date", "EMPTY"]

    def test_read_series_daily_does_not_fill_weekdays(self, tmp_path, monkeypatch):
        """
        Daily-like series should not fill missing weekdays, only weekend gaps.
        """
        monkeypatch.setattr(fm, "RAW_DIR", tmp_path)

        rows = [
            ("2023-01-02", "10"),  # Monday
            ("2023-01-03", "11"),  # Tuesday
            # Wednesday 2023-01-04 is missing on purpose
            ("2023-01-05", "20"),  # Thursday
            ("2023-01-06", "30"),  # Friday
            ("2023-01-09", "40"),  # Next Monday
        ]
        _write_csv(tmp_path, "fred_TEST_GAP.csv", rows)

        df = fm.read_series("fred_TEST_GAP.csv")
        col = "TEST_GAP"

        # Wednesday should be present but remain NaN (not forward-filled)
        wed = df[df["date"] == pd.Timestamp("2023-01-04")].iloc[0]
        assert pd.isna(wed[col])

        # Weekend (7–8 Jan) is inside the [min, max] range and should be filled
        wknd = df[(df["date"] >= "2023-01-07") & (df["date"] <= "2023-01-08")]
        assert not wknd.empty
        # Both days should have Friday's value (30)
        assert (wknd[col] == 30).all()

    def test_read_series_invalid_dates_yield_empty(self, tmp_path, monkeypatch):
        """
        If all dates are invalid or cannot be parsed into any known frequency,
        the function should return an empty DataFrame with proper columns.
        """
        monkeypatch.setattr(fm, "RAW_DIR", tmp_path)

        # Use invalid strings that are NOT length 10, to avoid the daily_like path
        rows = [
            ("notdate", "1.0"),  # length 7, will be treated as monthly-like but invalid
            ("alsobad", "2.0"),  # same
        ]
        _write_csv(tmp_path, "fred_BADDATES.csv", rows)

        df = fm.read_series("fred_BADDATES.csv")

        assert df.empty
        assert list(df.columns) == ["date", "BADDATES"]

    def test_merge_wide_outer_join_integration(self, tmp_path, monkeypatch):
        """
        merge_wide should run read_series on each file and outer-join on 'date'.
        """
        monkeypatch.setattr(fm, "RAW_DIR", tmp_path)

        _write_csv(tmp_path, "fred_SERA.csv", [("2023-01", "10")])
        _write_csv(tmp_path, "fred_SERB.csv", [("2023-02-03", "21.0")])

        wide = fm.merge_wide(["fred_SERA.csv", "fred_SERB.csv"])

        assert {"date", "SERA", "SERB"} <= set(wide.columns)
        assert pd.Timestamp("2023-01-01") in set(wide["date"])
        assert pd.Timestamp("2023-02-03") in set(wide["date"])

    def test_merge_wide_no_valid_series_raises(self, tmp_path, monkeypatch):
        """If no series yields data, merge_wide should raise a ValueError."""
        monkeypatch.setattr(fm, "RAW_DIR", tmp_path)

        # No files exist under RAW_DIR
        with pytest.raises(ValueError):
            fm.merge_wide(["fred_DOES_NOT_EXIST.csv"])

    def test_save_creates_parent_directory(self, tmp_path, monkeypatch):
        """save() must create parent directories for OUT_PATH."""
        monkeypatch.setattr(fm, "RAW_DIR", tmp_path)

        nested_out = tmp_path / "deep" / "nested" / "fred_merged.csv"
        monkeypatch.setattr(fm, "OUT_PATH", nested_out)

        _write_csv(tmp_path, "fred_X.csv", [("2016-01-01", "1.0")])
        monkeypatch.setattr(fm, "FILES", ["fred_X.csv"])

        fm.save()

        assert nested_out.exists()
        df = pd.read_csv(nested_out, parse_dates=["date"])
        assert {"date", "X"} <= set(df.columns)


class TestOverrides:
    def test_apply_overrides_env_fallback(self, tmp_path, monkeypatch):
        """When CLI args are empty, environment variables should be used."""
        # Env setup
        monkeypatch.setenv(fm.ENV_FRED_MERGE_RAW_DIR, str(tmp_path / "raw_env"))
        monkeypatch.setenv(fm.ENV_FRED_MERGE_OUT, str(tmp_path / "out_env.csv"))
        monkeypatch.setenv(fm.ENV_FRED_MERGE_FILES, "a.csv, b.csv , , c.csv")

        # Fake empty CLI args
        fake_args = SimpleNamespace(raw_dir="", out="", files=[])
        monkeypatch.setattr(fm, "_parse_args", lambda: fake_args)

        fm._apply_overrides()

        assert fm.RAW_DIR == (tmp_path / "raw_env").resolve()
        assert fm.OUT_PATH == (tmp_path / "out_env.csv").resolve()
        assert fm.FILES == ["a.csv", "b.csv", "c.csv"]

    def test_apply_overrides_cli_precedence_over_env(self, tmp_path, monkeypatch):
        """CLI arguments must override environment variables."""
        # Env that should be ignored by CLI
        monkeypatch.setenv(fm.ENV_FRED_MERGE_RAW_DIR, str(tmp_path / "raw_env"))
        monkeypatch.setenv(fm.ENV_FRED_MERGE_OUT, str(tmp_path / "out_env.csv"))
        monkeypatch.setenv(fm.ENV_FRED_MERGE_FILES, "env1.csv,env2.csv")

        fake_args = SimpleNamespace(
            raw_dir=str(tmp_path / "raw_cli"),
            out=str(tmp_path / "out_cli.csv"),
            files=["cli1.csv", "cli2.csv"],
        )
        monkeypatch.setattr(fm, "_parse_args", lambda: fake_args)

        fm._apply_overrides()

        assert fm.RAW_DIR == (tmp_path / "raw_cli").resolve()
        assert fm.OUT_PATH == (tmp_path / "out_cli.csv").resolve()
        assert fm.FILES == ["cli1.csv", "cli2.csv"]
