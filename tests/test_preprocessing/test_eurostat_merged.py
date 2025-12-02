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
            ("2024", "2024"),  # Your new script returns YYYY (not YYYY-01)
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

    def test_select_geo_row_all_missing_returns_none(self):
        """If all geo rows only contain ':' or empty values, return None."""
        df = pd.DataFrame(
            {
                "geo\\time": ["A", "B"],
                "2024M01": [":", ""],
                "2024M02": [":", ":"],
            }
        )
        row = em.select_geo_row(df, ["2024M01", "2024M02"])
        assert row is None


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
            """,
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
            """,
        )

        caplog.clear()
        df = em.read_series_tsv("notime.tsv")
        assert df.empty
        assert "No time-like columns" in caplog.text

    def test_read_series_no_valid_geo_row(self, tmp_path, monkeypatch, caplog):
        """If select_geo_row returns None, read_series_tsv must return an empty frame."""
        monkeypatch.setattr(em, "RAW_DIR", tmp_path)

        write_tsv(
            tmp_path,
            "nogeo.tsv",
            """
            geo\\time\t2023M01\t2023M02
            A\t:\t:
            B\t:\t:
            """,
        )

        caplog.clear()
        df = em.read_series_tsv("nogeo.tsv")

        assert df.empty
        assert "No valid geography data" in caplog.text

    def test_read_series_bad_time_labels_yield_empty(self, tmp_path, monkeypatch, caplog):
        """
        Time-like labels that cannot be parsed (e.g. 2024M13) should lead to an
        empty expanded series.
        """
        monkeypatch.setattr(em, "RAW_DIR", tmp_path)

        write_tsv(
            tmp_path,
            "badtime.tsv",
            """
            geo\\time\t2024M13
            EU27_2020\t100
            """,
        )

        caplog.clear()
        df = em.read_series_tsv("badtime.tsv")

        assert df.empty

    def test_read_series_duplicate_dates_last_value_wins(self, tmp_path, monkeypatch):
        """
        When multiple labels expand to the same date (daily + monthly),
        the aggregation 'last' should keep the last value.
        """
        monkeypatch.setattr(em, "RAW_DIR", tmp_path)

        write_tsv(
            tmp_path,
            "dup.tsv",
            """
            geo\\time\t2023-01-01\t2023M01
            EU27_2020\t1\t2
            """,
        )

        df = em.read_series_tsv("dup.tsv")
        col = "dup"

        # January 1st appears from both the daily and the monthly expansion.
        row = df[df["date"] == pd.Timestamp("2023-01-01")].iloc[0]
        # Monthly value should override (comes last in expansion)
        assert row[col] == pytest.approx(2.0)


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
            """,
        )
        write_tsv(
            tmp_path,
            "b.tsv",
            """
            geo\\time\t2023M02
            EU27_2020\t20
            """,
        )

        df = em.merge_wide(["a.tsv", "b.tsv"])
        assert "a" in df.columns
        assert "b" in df.columns
        assert len(df) >= 31 + 28  # monthly expansions

    def test_merge_wide_no_valid_series(self, tmp_path, monkeypatch):
        monkeypatch.setattr(em, "RAW_DIR", tmp_path)
        with pytest.raises(ValueError):
            em.merge_wide(["missing.tsv"])

    def test_merge_wide_outer_join_partial_overlap(self, tmp_path, monkeypatch):
        """
        Outer merge should preserve dates that exist in only one of the series
        and produce NaN for the missing column.
        """
        monkeypatch.setattr(em, "RAW_DIR", tmp_path)

        write_tsv(
            tmp_path,
            "a.tsv",
            """
            geo\\time\t2023M01
            EU27_2020\t10
            """,
        )
        write_tsv(
            tmp_path,
            "b.tsv",
            """
            geo\\time\t2023M02
            EU27_2020\t20
            """,
        )

        df = em.merge_wide(["a.tsv", "b.tsv"])

        assert "a" in df.columns
        assert "b" in df.columns

        jan_date = pd.Timestamp("2023-01-15")
        feb_date = pd.Timestamp("2023-02-15")

        row_jan = df[df["date"] == jan_date].iloc[0]
        row_feb = df[df["date"] == feb_date].iloc[0]

        # January only in series a
        assert not pd.isna(row_jan["a"])
        assert pd.isna(row_jan["b"])

        # February only in series b
        assert pd.isna(row_feb["a"])
        assert not pd.isna(row_feb["b"])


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
            """,
        )

        monkeypatch.setattr(em, "FILES", ["demo.tsv"])

        caplog.clear()
        em.save()

        assert out_file.exists()
        df = pd.read_csv(out_file)
        assert "demo" in df.columns

    def test_save_creates_parent_directory(self, tmp_path, monkeypatch):
        """save() must create parent directories for OUT_PATH."""
        monkeypatch.setattr(em, "RAW_DIR", tmp_path)

        nested_out = tmp_path / "deep" / "nested" / "euro_merged.csv"
        monkeypatch.setattr(em, "OUT_PATH", nested_out)

        write_tsv(
            tmp_path,
            "demo.tsv",
            """
            geo\\time\t2023M01
            EU27_2020\t10
            """,
        )
        monkeypatch.setattr(em, "FILES", ["demo.tsv"])

        em.save()

        assert nested_out.exists()
        df = pd.read_csv(nested_out)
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

    def test_apply_overrides_cli_precedence_over_env(self, tmp_path, monkeypatch):
        """CLI arguments must override environment variables."""
        # Env defaults
        monkeypatch.setenv(em.ENV_EUROSTAT_RAW_DIR, str(tmp_path / "raw_env"))
        monkeypatch.setenv(em.ENV_EUROSTAT_OUT, str(tmp_path / "out_env.csv"))
        monkeypatch.setenv(em.ENV_EUROSTAT_FILES, "env1.tsv,env2.tsv")

        # CLI args (with extra whitespace to test stripping)
        class FakeArgs:
            raw_dir = f"  {tmp_path / 'raw_cli'}  "
            out = f"  {tmp_path / 'out_cli.csv'}  "
            files = ["cli1.tsv", "cli2.tsv"]

        monkeypatch.setattr(em, "parse_args", lambda: FakeArgs())

        em.apply_overrides()

        assert em.RAW_DIR == (tmp_path / "raw_cli").resolve()
        assert em.OUT_PATH == (tmp_path / "out_cli.csv").resolve()
        assert em.FILES == ["cli1.tsv", "cli2.tsv"]
