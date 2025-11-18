import sys
from pathlib import Path
import pandas as pd
import pytest

from forexalt.data_ingestion import fred_pipeline as mod



# Helpers for fake responses
class _FakeResp:
    def __init__(self, payload: dict, status=200):
        self._payload = payload
        self.status_code = status

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


def _sample_payload(vals):
    """Create a minimal FRED-style observation payload."""
    return {"observations": [{"date": d, "value": v} for d, v in vals]}


# Tests
def test_series_paths_builds_expected_csv_path(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(mod, "DATA_RAW", tmp_path, raising=True)
    p = mod.series_paths("FEDFUNDS", out_dir=tmp_path)
    assert p.csv == tmp_path / "fred_FEDFUNDS.csv"


def test_normalize_rows_transforms_dot_and_empty():
    payload = _sample_payload([
        ("2015-01-02", "1.23"),
        ("2015-01-05", "."),
        ("2015-01-06", "")
    ])

    rows = mod.normalize_rows(payload)
    assert rows == [
        ("2015-01-02", "1.23"),
        ("2015-01-05", ""),
        ("2015-01-06", "")
    ]


def test__read_last_csv_date(tmp_path: Path):
    p = tmp_path / "f.csv"
    p.write_text("date,val\n2024-01-01,1\n2024-01-03,2\n", encoding="utf-8")

    out = mod._read_last_csv_date(p)
    assert str(out.date()) == "2024-01-03"


def test__read_last_csv_date_missing(tmp_path: Path):
    p = tmp_path / "missing.csv"
    assert mod._read_last_csv_date(p) is None


def test_write_csv_incremental_create_and_append(tmp_path: Path):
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


def test_fetch_series_payload(monkeypatch):
    payload = _sample_payload([("2015-01-02", "1.0")])

    def fake_get(url, params=None, timeout=None):
        assert params["series_id"] == "FEDFUNDS"
        assert params["file_type"] == "json"
        return _FakeResp(payload)

    monkeypatch.setattr(mod.requests, "get", fake_get)
    monkeypatch.setattr(mod, "FRED_API_KEY", "abc123", raising=True)

    out = mod.fetch_series_payload("FEDFUNDS")
    assert out == payload


def test_collect_all_partial_failure(tmp_path: Path, monkeypatch, caplog):
    monkeypatch.setattr(mod, "DATA_RAW", tmp_path, raising=True)

    monkeypatch.setattr(mod, "FRED_SERIES", {
        "OK1": "OK1",
        "BAD": "BAD",
        "OK2": "OK2"
    }, raising=True)

    def fake_fetch(series_id, start=...):
        if series_id == "BAD":
            raise mod.requests.RequestException("simulated error")
        return _sample_payload([("2015-01-02", "1.0")])

    monkeypatch.setattr(mod, "fetch_series_payload", fake_fetch, raising=True)

    with caplog.at_level("INFO"):
        mod.collect_all(series=mod.FRED_SERIES, start="2015-01-01", out_dir=tmp_path)

    assert (tmp_path / "fred_OK1.csv").exists()
    assert (tmp_path / "fred_OK2.csv").exists()
    assert "FAIL BAD" in caplog.text
    assert "errors" in caplog.text.lower()


def test_parse_args_defaults(monkeypatch):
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
