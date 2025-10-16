# tests/ingest/test_fred_ingest.py
"""
Simple, community-style pytest suite for your FRED ingest script.

Covers:
- fetch_series_payload: happy path & missing API key
- write_raw_and_csv: writes JSON (timestamped) + normalized CSV
- build_merged_daily: merges per-series CSVs into a business-day frame
- run_once: partial failure does not stop other series; merged is built
- _next_run_time: scheduling rule (before/after 23:00 Europe/Paris)
- parse_args: CLI flags
- run_daily_forever(run_now=True): immediate run triggers once and stops

All external effects (network, sleep, signals) are monkeypatched.
"""

from __future__ import annotations

import io
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
import sys
import json
import csv
import types
import requests
import pytest
import pandas as pd

# Adjust this import to your actual module path:
from data_ingestion import fred_pipeline as mod


# ---------------------------------------------------------------------------
# fetch_series_payload
# ---------------------------------------------------------------------------

def test_fetch_series_payload_happy(monkeypatch):
    """
    It should call FRED endpoint with params and return JSON payload.
    """
    sample = {"observations": [{"date": "2015-01-02", "value": "1.23"}]}

    class Resp:
        def __init__(self, data):
            self._data = data
            self.status_code = 200
        def raise_for_status(self): return None
        def json(self): return self._data

    def fake_get(url, params=None, timeout=None):
        # Basic contract check
        assert url == mod.FRED_BASE_URL
        assert "series_id" in params and "api_key" in params
        return Resp(sample)

    monkeypatch.setattr(mod, "FRED_API_KEY", "test_key")
    monkeypatch.setattr(requests, "get", fake_get)

    out = mod.fetch_series_payload("FEDFUNDS", start="2015-01-01")
    assert out == sample


def test_fetch_series_payload_no_api_key(monkeypatch):
    """
    It should raise RuntimeError when no FRED API key is configured.
    """
    monkeypatch.setattr(mod, "FRED_API_KEY", "")
    with pytest.raises(RuntimeError):
        mod.fetch_series_payload("FEDFUNDS", start="2015-01-01")


# ---------------------------------------------------------------------------
# write_raw_and_csv
# ---------------------------------------------------------------------------

def test_write_raw_and_csv_writes_files(monkeypatch, tmp_path: Path):
    """
    It should write a timestamped raw JSON and a normalized CSV ('.' -> empty).
    """
    monkeypatch.setattr(mod, "RAW_DIR", tmp_path)

    payload = {
        "observations": [
            {"date": "2015-01-02", "value": "1.23"},
            {"date": "2015-01-05", "value": "."},  # becomes empty cell
        ]
    }

    mod.write_raw_and_csv("FEDFUNDS", payload)

    # Check a CSV with expected name and contents exists
    csv_path = tmp_path / "fred_FEDFUNDS.csv"
    assert csv_path.exists()
    rows = list(csv.reader(csv_path.open(encoding="utf-8")))
    assert rows[0] == ["date", "FEDFUNDS"]
    assert rows[1] == ["2015-01-02", "1.23"]
    assert rows[2] == ["2015-01-05", ""]  # '.' -> empty

    # Raw JSON file should also exist (timestamped name, hard to predict)
    candidates = list(tmp_path.glob("fred_FEDFUNDS_*.json"))
    assert len(candidates) >= 1
    data = json.load(candidates[0].open(encoding="utf-8"))
    assert "observations" in data


# ---------------------------------------------------------------------------
# build_merged_daily
# ---------------------------------------------------------------------------

def test_build_merged_daily_merges_series(monkeypatch, tmp_path: Path):
    """
    It should merge per-series CSVs onto business days with forward fill.
    """
    monkeypatch.setattr(mod, "RAW_DIR", tmp_path)

    # Prepare two series CSVs
    s1 = tmp_path / "fred_FEDFUNDS.csv"
    s1.write_text("date,FEDFUNDS\n2015-01-02,1.0\n2015-01-05,1.1\n", encoding="utf-8")

    s2 = tmp_path / "fred_DGS10.csv"
    s2.write_text("date,DGS10\n2015-01-02,2.0\n", encoding="utf-8")  # missing 2015-01-05 -> should ffill

    out = mod.build_merged_daily(["FEDFUNDS", "DGS10"], start="2015-01-02")
    assert out == tmp_path / "fred_merged_daily.csv"
    assert out.exists()

    df = pd.read_csv(out, parse_dates=["date"]).set_index("date")
    # We expect at least business days 2015-01-02 and 2015-01-05
    assert "FEDFUNDS" in df.columns and "DGS10" in df.columns
    assert float(df.loc[pd.Timestamp("2015-01-02"), "DGS10"]) == 2.0
    # Forward-filled for 2015-01-05
    assert float(df.loc[pd.Timestamp("2015-01-05"), "DGS10"]) == 2.0


# ---------------------------------------------------------------------------
# run_once (partial failure)
# ---------------------------------------------------------------------------

def test_run_once_partial_failure(monkeypatch, tmp_path: Path):
    """
    One series failing should not block others; merged is still attempted.
    """
    monkeypatch.setattr(mod, "RAW_DIR", tmp_path)
    monkeypatch.setattr(mod, "FRED_API_KEY", "test_key")
    monkeypatch.setattr(mod, "SERIES", {"OK1": "OK1", "FAILME": "FAILME", "OK2": "OK2"})

    sample_payload = {"observations": [{"date": "2015-01-02", "value": "1"}]}

    def fake_fetch(series_id, start=...):
        if series_id == "FAILME":
            raise requests.RequestException("network down (simulated)")
        return sample_payload

    monkeypatch.setattr(mod, "fetch_series_payload", fake_fetch)

    # Let write_raw_and_csv and build_merged_daily run normally on tmp_path
    mod.run_once()

    # OK series CSVs should exist; failed one should not
    assert (tmp_path / "fred_OK1.csv").exists()
    assert (tmp_path / "fred_OK2.csv").exists()
    assert not (tmp_path / "fred_FAILME.csv").exists()

    # Merged file should exist (even if missing some series)
    assert (tmp_path / "fred_merged_daily.csv").exists()


# ---------------------------------------------------------------------------
# _next_run_time
# ---------------------------------------------------------------------------

def test_next_run_time_rules():
    """
    Before the 23:00 slot -> today 23:00; after -> next day 23:00.
    """
    tz = ZoneInfo("Europe/Paris")
    before = datetime(2025, 1, 1, 10, 0, 0, tzinfo=tz)
    after = datetime(2025, 1, 1, 23, 30, 0, tzinfo=tz)

    nxt1 = mod._next_run_time(before)
    assert nxt1.date() == before.date()
    assert (nxt1.hour, nxt1.minute, nxt1.second) == (mod.DAILY_HOUR, mod.DAILY_MINUTE, mod.DAILY_SECOND)
    assert nxt1 > before

    nxt2 = mod._next_run_time(after)
    assert nxt2.date() == (after + timedelta(days=1)).date()
    assert (nxt2.hour, nxt2.minute, nxt2.second) == (mod.DAILY_HOUR, mod.DAILY_MINUTE, mod.DAILY_SECOND)


# ---------------------------------------------------------------------------
# parse_args
# ---------------------------------------------------------------------------

def test_parse_args(monkeypatch):
    """
    It should parse --daily and --run-now flags correctly.
    """
    monkeypatch.setattr(sys, "argv", ["prog"])
    ns = mod.parse_args()
    assert ns.daily is False and ns.run_now is False

    monkeypatch.setattr(sys, "argv", ["prog", "--daily"])
    ns = mod.parse_args()
    assert ns.daily is True and ns.run_now is False

    monkeypatch.setattr(sys, "argv", ["prog", "--daily", "--run-now"])
    ns = mod.parse_args()
    assert ns.daily is True and ns.run_now is True


# ---------------------------------------------------------------------------
# run_daily_forever (run_now)
# ---------------------------------------------------------------------------

def test_scheduler_run_now_triggers_once(monkeypatch):
    """
    It should run immediately when run_now=True, then stop cleanly.
    """
    calls = {"runs": 0}

    def fake_run_once():
        calls["runs"] += 1
        # stop right after first run
        monkeypatch.setattr(mod, "_STOP", True)

    # neutralize sleep and signals
    monkeypatch.setattr(mod, "time", types.SimpleNamespace(sleep=lambda *_: None))
    monkeypatch.setattr(mod.signal, "signal", lambda *_: None)

    monkeypatch.setattr(mod, "run_once", fake_run_once)
    monkeypatch.setattr(mod, "_STOP", False)

    mod.run_daily_forever(run_now=True)
    assert calls["runs"] >= 1
