from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

from forexalt.preprocessing import euro_fred_merged


def _write_csv(path: Path, rows):
    """Utility helper to write a small CSV from a list of dicts."""
    path.parent.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(rows)
    df.to_csv(path, index=False)


class TestMergeFinal:
    """Tests for the core merge_final function."""

    def test_euro_fred_merge_end_to_end(self, tmp_path: Path):
        """Basic integration test on a small, regular dataset."""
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

        euro_fred_merged.merge_final(euro_csv, fred_csv, out_csv)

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

    def test_min_date_filter_is_respected(self, tmp_path: Path, monkeypatch):
        """Rows before FRED_MERGE_MIN_DATE should be filtered out."""
        proc = tmp_path / "data" / "processed"
        proc.mkdir(parents=True, exist_ok=True)

        euro_csv = proc / "euro_merged.csv"
        fred_csv = proc / "fred_merged.csv"
        out_csv = proc / "euro_fred_final.csv"

        _write_csv(
            euro_csv,
            [
                {"date": "2010-01-01", "eu": 1.0},
                {"date": "2015-01-01", "eu": 2.0},
            ],
        )

        _write_csv(
            fred_csv,
            [
                {"date": "2010-01-01", "fr": 10.0},
                {"date": "2016-01-01", "fr": 30.0},
            ],
        )

        # Force a specific minimum date for this test
        min_date = pd.Timestamp("2015-01-01")
        monkeypatch.setattr(euro_fred_merged, "FRED_MERGE_MIN_DATE", min_date)

        euro_fred_merged.merge_final(euro_csv, fred_csv, out_csv)

        df = pd.read_csv(out_csv, parse_dates=["date"])

        # All dates in the final dataset must be >= min_date
        assert not (df["date"] < min_date).any()
        assert list(df["date"].dt.strftime("%Y-%m-%d")) == [
            "2015-01-01",
            "2016-01-01",
        ]

    def test_handles_empty_euro_or_fred(self, tmp_path: Path):
        """Outer merge should still work when one side is empty."""
        proc = tmp_path / "data" / "processed"
        proc.mkdir(parents=True, exist_ok=True)

        euro_csv = proc / "euro_merged.csv"
        fred_csv = proc / "fred_merged.csv"
        out_csv = proc / "euro_fred_final.csv"

        # Create an empty euro CSV with proper columns but no rows
        euro_df = pd.DataFrame(columns=["date", "eu"])
        euro_df.to_csv(euro_csv, index=False)

        # Non-empty fred
        _write_csv(
            fred_csv,
            [
                {"date": "2015-01-01", "fr": 10.0},
                {"date": "2015-01-02", "fr": 20.0},
            ],
        )

        euro_fred_merged.merge_final(euro_csv, fred_csv, out_csv)

        df = pd.read_csv(out_csv, parse_dates=["date"]).sort_values("date")

        # All FRED dates should be present
        assert list(df["date"].dt.strftime("%Y-%m-%d")) == [
            "2015-01-01",
            "2015-01-02",
        ]

        # Column from the empty dataset should exist and be all NaN
        assert "eu" in df.columns
        assert df["eu"].isna().all()

        # FRED values should be preserved
        assert df["fr"].tolist() == [10.0, 20.0]

    def test_output_directory_is_created(self, tmp_path: Path):
        """merge_final must create parent directories for the output file."""
        proc = tmp_path / "data" / "processed"
        proc.mkdir(parents=True, exist_ok=True)

        euro_csv = proc / "euro_merged.csv"
        fred_csv = proc / "fred_merged.csv"

        # Nested, non-existent directory for output
        out_csv = tmp_path / "deep" / "nested" / "euro_fred_final.csv"

        _write_csv(
            euro_csv,
            [
                {"date": "2015-01-01", "eu": 1.0},
            ],
        )
        _write_csv(
            fred_csv,
            [
                {"date": "2015-01-01", "fr": 10.0},
            ],
        )

        euro_fred_merged.merge_final(euro_csv, fred_csv, out_csv)

        assert out_csv.exists()
        df = pd.read_csv(out_csv, parse_dates=["date"])
        assert len(df) == 1


class TestCliAndOverrides:
    """Tests for _apply_overrides and CLI / env wiring."""

    def test_apply_overrides_uses_defaults_when_args_empty(self, tmp_path: Path, monkeypatch):
        """If CLI args are empty, constants must be used as defaults."""
        euro_default = tmp_path / "defaults" / "euro_merged.csv"
        fred_default = tmp_path / "defaults" / "fred_merged.csv"
        out_default = tmp_path / "defaults" / "euro_fred_final.csv"

        monkeypatch.setattr(euro_fred_merged, "EUROSTAT_MERGED_OUT", euro_default)
        monkeypatch.setattr(euro_fred_merged, "FRED_MERGED_OUT", fred_default)
        monkeypatch.setattr(euro_fred_merged, "EURO_FRED_FINAL", out_default)

        def fake_parse_args():
            # Simulate no CLI override and no env-based default
            return SimpleNamespace(euro="", fred="", out="")

        monkeypatch.setattr(euro_fred_merged, "_parse_args", fake_parse_args)

        euro_path, fred_path, out_path = euro_fred_merged._apply_overrides()

        assert euro_path == euro_default
        assert fred_path == fred_default
        assert out_path == out_default

    def test_apply_overrides_prefers_cli_over_defaults(self, tmp_path: Path, monkeypatch):
        """If CLI args are provided, they must override the constants."""
        cli_euro = tmp_path / "cli" / "euro.csv"
        cli_fred = tmp_path / "cli" / "fred.csv"
        cli_out = tmp_path / "cli" / "out.csv"

        def fake_parse_args():
            # Simulate explicit CLI arguments
            return SimpleNamespace(
                euro=str(cli_euro),
                fred=str(cli_fred),
                out=str(cli_out),
            )

        monkeypatch.setattr(euro_fred_merged, "_parse_args", fake_parse_args)

        # Constants should be ignored when CLI args are non-empty
        monkeypatch.setattr(
            euro_fred_merged,
            "EUROSTAT_MERGED_OUT",
            tmp_path / "defaults" / "euro_merged.csv",
        )
        monkeypatch.setattr(
            euro_fred_merged,
            "FRED_MERGED_OUT",
            tmp_path / "defaults" / "fred_merged.csv",
        )
        monkeypatch.setattr(
            euro_fred_merged,
            "EURO_FRED_FINAL",
            tmp_path / "defaults" / "euro_fred_final.csv",
        )

        euro_path, fred_path, out_path = euro_fred_merged._apply_overrides()

        assert euro_path == cli_euro.resolve()
        assert fred_path == cli_fred.resolve()
        assert out_path == cli_out.resolve()
