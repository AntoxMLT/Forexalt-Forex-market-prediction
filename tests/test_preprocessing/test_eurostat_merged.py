import textwrap
from pathlib import Path
import pandas as pd
import pytest

from forexalt.preprocessing import eurostat_merged as em


# Helpers

def write_tsv(tmp_path: Path, name: str, content: str) -> Path:
    """
    Create a TSV file with proper indentation handling.
    """
    p = tmp_path / name
    p.write_text(textwrap.dedent(content).lstrip("\n"), encoding="utf-8")
    return p


# Tests for small helpers

class TestSmallHelpers:

    def test_col_name_from(self):
        assert em.col_name_from("prc_hicp_manr.tsv") == "prc_hicp_manr"
        assert em.col_name_from("folder/tec00001.tsv") == "tec00001"
        assert em.col_name_from("x.Y.Z") == "x.Y"  # Updated for your new logic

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
            ("2024", "2024"),       # Your new script returns YYYY (not YYYY-01)
            (" 2024M12 ", "2024-12"),
            ("bad", None),
        ],
    )
    def test_parse_date_label(self, raw, expected):
        assert em.parse_date_label(raw) == expected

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
    def test_clean_value(self, raw, expected):
        out = em.clean_value(raw)
        if expected is None:
            assert out is None or pd.isna(out)
        else:
            assert out == pytest.approx(expected)


# Tests for geo selection

class TestGeoSelection:

    def test_select_geo_row_prefers_preferred_geo(self):
        df = pd.DataFrame(
            {
                "geo\\time": ["DE", "EU27_2020", "FR"],
                "2024M01": ["1", "2", "3"],
                "2024M02": ["4", "5", "6"],
            }
        )
        row = em.select_geo_row(df, ["2024M01", "2024M02"])
        # Must return EU27_2020
        assert str(row.iloc[0]) == "EU27_2020"

    def test_select_geo_row_fallback_on_most_values(self):
        df = pd.DataFrame(
            {
                "geo\\time": ["A", "B"],
                "2024M01": [":", "10"],
                "2024M02": [":", ":"],
            }
        )
        row = em.select_geo_row(df, ["2024M01", "2024M02"])
        assert str(row.iloc[0]) == "B"


# Tests for reading a real TSV series

class TestReadSeriesTSV:

    def test_read_missing_file_returns_empty(self, tmp_path, monkeypatch, caplog):
        monkeypatch.setattr(em, "RAW_DIR", tmp_path)
        caplog.clear()

        df = em.read_series_tsv("does_not_exist.tsv")
        assert df.empty
        assert "Missing file" in caplog.text

    def test_read_series_daily_monthly_yearly_expansion(self, tmp_path, monkeypatch):
        monkeypatch.setattr(em, "RAW_DIR", tmp_path)

        write_tsv(
            tmp_path,
            "demo.tsv",
            """
            geo\\time\t2023-01-03\t2023M02\t2022\t2023M03
            EU27_2020\t10\t20\t30\t40
            """
        )

        df = em.read_series_tsv("demo.tsv")

        # Column name
        assert "demo" in df.columns

        # Expansion checks
        assert pd.Timestamp("2023-01-03") in df["date"].values  # daily
        assert pd.Timestamp("2023-02-01") in df["date"].values  # monthly
        assert pd.Timestamp("2022-01-01") in df["date"].values  # yearly

    def test_read_series_malformed_tsv(self, tmp_path, monkeypatch, caplog):
        monkeypatch.setattr(em, "RAW_DIR", tmp_path)
        write_tsv(tmp_path, "bad.tsv", "only_one_column")

        caplog.clear()
        df = em.read_series_tsv("bad.tsv")
        assert df.empty
        assert "Malformed TSV" in caplog.text

    def test_read_series_no_time_like_columns(self, tmp_path, monkeypatch, caplog):
        monkeypatch.setattr(em, "RAW_DIR", tmp_path)

        write_tsv(
            tmp_path,
            "notime.tsv",
            """
            geo\\time\tfoo\tbar
            EU27_2020\t1\t2
            """
        )

        caplog.clear()
        df = em.read_series_tsv("notime.tsv")
        assert df.empty
        assert "No time-like columns" in caplog.text


# Merge and save

class TestMergeWide:

    def test_merge_wide_combines_dates(self, tmp_path, monkeypatch):
        monkeypatch.setattr(em, "RAW_DIR", tmp_path)

        write_tsv(
            tmp_path,
            "a.tsv",
            """
            geo\\time\t2023M01
            EU27_2020\t10
            """
        )
        write_tsv(
            tmp_path,
            "b.tsv",
            """
            geo\\time\t2023M02
            EU27_2020\t20
            """
        )

        df = em.merge_wide(["a.tsv", "b.tsv"])
        assert "a" in df.columns
        assert "b" in df.columns
        assert len(df) >= 31 + 28  # monthly expansions

    def test_merge_wide_no_valid_series(self, tmp_path, monkeypatch):
        monkeypatch.setattr(em, "RAW_DIR", tmp_path)
        with pytest.raises(ValueError):
            em.merge_wide(["missing.tsv"])


class TestSave:

    def test_save_writes_output(self, tmp_path, monkeypatch, caplog):
        monkeypatch.setattr(em, "RAW_DIR", tmp_path)

        out_file = tmp_path / "processed" / "euro_merged.csv"
        monkeypatch.setattr(em, "OUT_PATH", out_file)

        write_tsv(
            tmp_path,
            "demo.tsv",
            """
            geo\\time\t2023M01
            EU27_2020\t10
            """
        )

        monkeypatch.setattr(em, "FILES", ["demo.tsv"])

        caplog.clear()
        em.save()

        assert out_file.exists()
        df = pd.read_csv(out_file)
        assert "demo" in df.columns


# Override logic tests

class TestOverrides:

    def test_apply_overrides_env_and_cli(self, tmp_path, monkeypatch):
        # Fake inputs
        monkeypatch.setenv(em.ENV_EUROSTAT_RAW_DIR, str(tmp_path / "rawx"))
        monkeypatch.setenv(em.ENV_EUROSTAT_OUT, str(tmp_path / "outx.csv"))
        monkeypatch.setenv(em.ENV_EUROSTAT_FILES, "x.tsv,y.tsv")

        # Fake args
        class FakeArgs:
            raw_dir = ""
            out = ""
            files = []

        monkeypatch.setattr(em, "parse_args", lambda: FakeArgs())

        em.apply_overrides()

        assert em.RAW_DIR == Path(tmp_path / "rawx")
        assert em.OUT_PATH == Path(tmp_path / "outx.csv")
        assert em.FILES == ["x.tsv", "y.tsv"]
