import sys
from pathlib import Path

import pandas as pd
import pytest

from forexalt.data_ingestion import fred_pipeline as mod

# Helpers for fake responses


class _FakeResp:
    """Simple fake Response-like object for FRED HTTP calls."""

    def __init__(self, payload: dict, status: int = 200):
        self._payload = payload
        self.status_code = status

    def json(self) -> dict:
        return self._payload

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


def _sample_payload(vals: list[tuple[str, str]]) -> dict:
    """Create a minimal FRED-style observation payload."""
    return {"observations": [{"date": d, "value": v} for d, v in vals]}


# Tests for environment helpers and schedule detection


class TestEnvAndScheduleHelpers:
    def test_running_in_gitlab_schedule_true(self, monkeypatch):
        """_running_in_gitlab_schedule() should return True when CI_PIPELINE_SOURCE is 'schedule'."""
        monkeypatch.setenv("CI_PIPELINE_SOURCE", "schedule")
        assert mod._running_in_gitlab_schedule() is True

    def test_running_in_gitlab_schedule_false(self, monkeypatch):
        """_running_in_gitlab_schedule() should return False otherwise."""
        monkeypatch.setenv("CI_PIPELINE_SOURCE", "push")
        assert mod._running_in_gitlab_schedule() is False

    def test_env_or_returns_first_non_empty(self, monkeypatch):
        """_env_or should return the first non-empty environment variable."""
        monkeypatch.delenv("VAR1", raising=False)
        monkeypatch.setenv("VAR1", "   ")
        monkeypatch.setenv("VAR2", "  value2 ")
        monkeypatch.delenv("VAR3", raising=False)

        out = mod._env_or("default", "VAR1", "VAR2", "VAR3")
        assert out == "value2"

    def test_env_or_falls_back_to_default(self, monkeypatch):
        """_env_or should fall back to default when no non-empty env var is found."""
        monkeypatch.delenv("VARX", raising=False)
        monkeypatch.delenv("VARY", raising=False)

        out = mod._env_or("fallback", "VARX", "VARY")
        assert out == "fallback"


# Tests for series paths


class TestSeriesPaths:
    def test_series_paths_builds_expected_csv_path(self, tmp_path: Path, monkeypatch):
        """series_paths() should build the expected CSV path."""
        monkeypatch.setattr(mod, "DATA_RAW", tmp_path, raising=True)
        paths = mod.series_paths("FEDFUNDS", out_dir=tmp_path)
        assert paths.csv == tmp_path / "fred_FEDFUNDS.csv"


# Tests for observation normalization


class TestNormalizeRows:
    def test_normalize_rows_transforms_dot_and_empty(self):
        """normalize_rows() should convert '.', '' and None to empty strings."""
        payload = _sample_payload(
            [
                ("2015-01-02", "1.23"),
                ("2015-01-05", "."),
                ("2015-01-06", ""),
            ]
        )

        rows = mod.normalize_rows(payload)
        assert rows == [
            ("2015-01-02", "1.23"),
            ("2015-01-05", ""),
            ("2015-01-06", ""),
        ]


# Tests for reading last CSV date


class TestReadLastCsvDate:
    def test_read_last_csv_date(self, tmp_path: Path):
        """_read_last_csv_date() returns the last valid date in a CSV file."""
        path = tmp_path / "f.csv"
        path.write_text("date,val\n2024-01-01,1\n2024-01-03,2\n", encoding="utf-8")

        out = mod._read_last_csv_date(path)
        assert str(out.date()) == "2024-01-03"

    def test_read_last_csv_date_missing(self, tmp_path: Path):
        """_read_last_csv_date() returns None when file is missing."""
        path = tmp_path / "missing.csv"
        assert mod._read_last_csv_date(path) is None

    def test_read_last_csv_date_corrupted_file_returns_none(self, tmp_path: Path):
        """If CSV contains invalid dates, _read_last_csv_date should return None instead of raising."""
        path = tmp_path / "bad.csv"
        path.write_text("date,val\nnot-a-date,1\n", encoding="utf-8")

        out = mod._read_last_csv_date(path)
        assert out is None


# Tests for incremental CSV writing


class TestWriteCsvIncremental:
    def test_write_csv_incremental_create_and_append(self, tmp_path: Path):
        """write_csv_incremental() should create then append only new dates."""
        # Create new file
        csv_path, added = mod.write_csv_incremental(
            "FEDFUNDS",
            [("2015-01-02", "1.0"), ("2015-01-05", "1.1")],
            out_dir=tmp_path,
        )
        assert csv_path.exists()
        assert added == 2

        # Append only new rows
        _, added2 = mod.write_csv_incremental(
            "FEDFUNDS",
            [
                ("2015-01-02", "1.0"),
                ("2015-01-05", "1.1"),
                ("2015-01-06", "1.2"),
            ],
            out_dir=tmp_path,
        )
        assert added2 == 1

        df = pd.read_csv(csv_path)
        assert list(df["date"]) == ["2015-01-02", "2015-01-05", "2015-01-06"]
        assert list(df["FEDFUNDS"].astype(str)) == ["1.0", "1.1", "1.2"]

    def test_write_csv_incremental_no_new_rows(self, tmp_path: Path):
        """write_csv_incremental() should return (path, 0) when there are no new dates."""
        csv_path, added = mod.write_csv_incremental(
            "SERIES",
            [("2015-01-01", "1.0"), ("2015-01-02", "2.0")],
            out_dir=tmp_path,
        )
        assert added == 2

        _, added2 = mod.write_csv_incremental(
            "SERIES",
            [("2015-01-01", "1.0"), ("2015-01-02", "2.0")],
            out_dir=tmp_path,
        )
        assert added2 == 0

        df = pd.read_csv(csv_path)
        assert list(df["date"]) == ["2015-01-01", "2015-01-02"]

    def test_write_csv_incremental_skips_invalid_dates(self, tmp_path: Path):
        """
        Rows with invalid dates should be skipped and not break the incremental append.
        Valid dates after the last one should still be appended.
        """
        csv_path, added = mod.write_csv_incremental(
            "SERIES",
            [("2015-01-01", "1.0")],
            out_dir=tmp_path,
        )
        assert added == 1

        _, added2 = mod.write_csv_incremental(
            "SERIES",
            [
                ("not-a-date", "999"),  # invalid, should be skipped
                ("2015-01-02", "2.0"),  # valid and after last date
            ],
            out_dir=tmp_path,
        )
        assert added2 == 1

        df = pd.read_csv(csv_path)
        assert list(df["date"]) == ["2015-01-01", "2015-01-02"]
        assert list(df["SERIES"].astype(str)) == ["1.0", "2.0"]


# Tests for fetch_series_payload


class TestFetchSeriesPayload:
    def test_fetch_series_payload(self, monkeypatch):
        """fetch_series_payload() should build correct params and return JSON payload."""
        payload = _sample_payload([("2015-01-02", "1.0")])

        def fake_get(url, params=None, timeout=None):
            assert params["series_id"] == "FEDFUNDS"
            assert params["file_type"] == "json"
            return _FakeResp(payload)

        monkeypatch.setattr(mod.requests, "get", fake_get)
        monkeypatch.setattr(mod, "FRED_API_KEY", "abc123", raising=True)

        out = mod.fetch_series_payload("FEDFUNDS")
        assert out == payload

    def test_fetch_series_payload_raises_when_api_key_missing(self, monkeypatch):
        """fetch_series_payload() should raise when FRED_API_KEY is not configured."""
        monkeypatch.setattr(mod, "FRED_API_KEY", "", raising=True)

        with pytest.raises(RuntimeError):
            mod.fetch_series_payload("FEDFUNDS")


# Tests for collect_all


class TestCollectAll:
    def test_collect_all_partial_failure(self, tmp_path: Path, monkeypatch, caplog):
        """
        collect_all() should continue processing other series when one fails
        and log an error summary at the end.
        """
        monkeypatch.setattr(mod, "DATA_RAW", tmp_path, raising=True)
        monkeypatch.setattr(
            mod,
            "FRED_SERIES",
            {"OK1": "OK1", "BAD": "BAD", "OK2": "OK2"},
            raising=True,
        )

        def fake_fetch(series_id, start=...):
            if series_id == "BAD":
                raise mod.requests.RequestException("simulated error")
            return _sample_payload([("2015-01-02", "1.0")])

        monkeypatch.setattr(mod, "fetch_series_payload", fake_fetch, raising=True)

        caplog.clear()
        with caplog.at_level("INFO"):
            mod.collect_all(series=mod.FRED_SERIES, start="2015-01-01", out_dir=tmp_path)

        assert (tmp_path / "fred_OK1.csv").exists()
        assert (tmp_path / "fred_OK2.csv").exists()
        assert "FAIL BAD" in caplog.text
        assert "errors" in caplog.text.lower()


# Tests for _select_series


class TestSelectSeries:
    def test_select_series_empty_wanted_returns_all(self):
        """_select_series() should return all series when 'wanted' is empty."""
        all_series = {"A": "ID_A", "B": "ID_B"}
        selected = mod._select_series(all_series, [])
        assert selected == all_series

    def test_select_series_filters_and_logs_unknown(self, caplog):
        """_select_series() should keep only known names and log unknown ones."""
        all_series = {"A": "ID_A", "B": "ID_B"}

        caplog.clear()
        with caplog.at_level("WARNING"):
            selected = mod._select_series(all_series, ["A", "C"])

        assert selected == {"A": "ID_A"}
        assert "Unknown series ignored" in caplog.text


# Tests for CLI and main()


class TestParseArgs:
    def test_parse_args_defaults(self, monkeypatch):
        """parse_args() should provide defaults consistent with the module config."""
        monkeypatch.setattr(mod, "DATA_RAW", Path("data/raw").resolve(), raising=True)

        old_argv = sys.argv
        try:
            sys.argv = ["prog"]
            args = mod.parse_args()
        finally:
            sys.argv = old_argv

        assert args.start == mod.FRED_DEFAULT_START_DATE
        assert Path(args.out).resolve() == mod.DATA_RAW
        assert args.series == []


class TestMain:
    def test_main_non_schedule_invokes_collect_all(self, tmp_path: Path, monkeypatch):
        """
        In non-schedule mode, main() should:
        - use parse_args(),
        - ensure the output directory exists,
        - call collect_all() with the selected series and CLI start.
        """
        monkeypatch.setattr(mod, "FRED_SERIES", {"X": "ID_X", "Y": "ID_Y"}, raising=True)

        class FakeArgs:
            start = "2010-01-01"
            out = str(tmp_path)
            series = ["X"]

        monkeypatch.setattr(mod, "parse_args", lambda: FakeArgs(), raising=True)
        monkeypatch.setattr(mod, "_running_in_gitlab_schedule", lambda: False, raising=True)

        called: dict[str, object] = {}

        def fake_collect_all(series, start, out_dir):
            called["series"] = series
            called["start"] = start
            called["out_dir"] = out_dir

        monkeypatch.setattr(mod, "collect_all", fake_collect_all, raising=True)

        mod.main()

        assert tmp_path.exists()
        assert called["series"] == {"X": "ID_X"}
        assert called["start"] == "2010-01-01"
        assert called["out_dir"] == tmp_path

    def test_main_gitlab_schedule_uses_env_overrides(self, tmp_path: Path, monkeypatch):
        """
        In GitLab schedule mode, main() should use environment overrides
        for series, start date, and output directory when applicable.
        """
        monkeypatch.setattr(
            mod,
            "FRED_SERIES",
            {"S1": "ID_S1", "S2": "ID_S2", "S3": "ID_S3"},
            raising=True,
        )

        monkeypatch.setattr(mod, "DATA_RAW", tmp_path / "raw_default", raising=True)

        class FakeArgs:
            start = mod.FRED_DEFAULT_START_DATE
            out = str(mod.DATA_RAW)
            series: list[str] = []

        monkeypatch.setattr(mod, "parse_args", lambda: FakeArgs(), raising=True)
        monkeypatch.setattr(mod, "_running_in_gitlab_schedule", lambda: True, raising=True)

        override_out = tmp_path / "env_out"
        monkeypatch.setenv("FRED_SERIES", "S1, S3 , UNKNOWN")
        monkeypatch.setenv("FRED_START_DATE", "1999-12-31")
        monkeypatch.setenv("FRED_OUT_DIR", str(override_out))

        called: dict[str, object] = {}

        def fake_collect_all(series, start, out_dir):
            called["series"] = series
            called["start"] = start
            called["out_dir"] = out_dir

        monkeypatch.setattr(mod, "collect_all", fake_collect_all, raising=True)

        mod.main()

        assert override_out.exists()
        assert called["out_dir"] == override_out
        assert called["start"] == "1999-12-31"
        assert called["series"] == {"S1": "ID_S1", "S3": "ID_S3"}
