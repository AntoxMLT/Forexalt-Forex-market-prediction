# tests/data_ingestion/test_eurostat_pipeline.py
"""
Balanced (simple + targeted) test suite for eurostat_pipeline.

No external fixtures required (self-contained helpers).
"""

from __future__ import annotations

import io
import gzip
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path
import sys
import requests
import pytest

# Grâce à pytest.ini (pythonpath = src), on peut importer directement :
# Adapte si ton chemin/module diffère.
from data_ingestion import eurostat_pipeline as mod


# -----------------------------------------------------------------------------
# Self-contained helpers (no pytest fixtures)
# -----------------------------------------------------------------------------

def _gz_bytes(payload: bytes) -> io.BytesIO:
    """Return an in-memory GZIP stream for the given payload."""
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb") as gz:
        gz.write(payload)
    buf.seek(0)
    return buf


class _FakeResp:
    """Minimal Response-like object with .raw and .raise_for_status()."""
    def __init__(self, raw: io.BytesIO, raise_http: bool = False):
        self.raw = raw
        self._raise_http = raise_http
        self.status_code = 200

    def raise_for_status(self):
        if self._raise_http:
            raise requests.HTTPError("HTTP error (simulated)")


# -----------------------------------------------------------------------------
# 1) fetch_eurostat_tsv: happy path
# -----------------------------------------------------------------------------
def test_fetch_writes_tsv(monkeypatch, tmp_path: Path):
    """It should download gzipped TSV, decompress it, and write a .tsv file."""
    # Arrange
    monkeypatch.setattr(mod, "RAW_DIR", tmp_path)
    payload = b"a\tb\n1\t2\n"

    def fake_get(url, stream=True, timeout=...):
        assert "format=TSV" in url and "compressed=true" in url
        return _FakeResp(_gz_bytes(payload))

    monkeypatch.setattr(requests, "get", fake_get)

    # Act
    result = mod.fetch_eurostat_tsv("demo")

    # Assert
    expected = tmp_path / "demo.tsv"
    assert result.tsv_path == expected
    assert expected.exists()
    assert expected.read_bytes() == payload


# -----------------------------------------------------------------------------
# 2) run_once: partial failure should not block others
# -----------------------------------------------------------------------------
def test_run_once_partial_failure(monkeypatch, tmp_path: Path):
    """It should continue processing other datasets even if one fails."""
    # Arrange
    monkeypatch.setattr(mod, "RAW_DIR", tmp_path)
    monkeypatch.setattr(mod, "DATASETS", ["ok", "fail", "ok2"])

    def fake_get(url, stream=True, timeout=...):
        if "/fail?" in url:
            raise requests.RequestException("network down (simulated)")
        return _FakeResp(_gz_bytes(b"x\ty\n7\t8\n"))

    monkeypatch.setattr(requests, "get", fake_get)

    # Act
    mod.run_once()

    # Assert
    assert (tmp_path / "ok.tsv").exists()
    assert (tmp_path / "ok2.tsv").exists()
    assert not (tmp_path / "fail.tsv").exists()


# -----------------------------------------------------------------------------
# 3) _next_run_time: before 23:00 -> today; after -> next day
# -----------------------------------------------------------------------------
def test_next_run_time_rules():
    """It should return today 23:00 if before slot; otherwise next day 23:00."""
    tz = ZoneInfo("Europe/Paris")
    before = datetime(2025, 1, 1, 10, 0, 0, tzinfo=tz)
    after = datetime(2025, 1, 1, 23, 30, 0, tzinfo=tz)

    nxt1 = mod._next_run_time(before)
    nxt2 = mod._next_run_time(after)

    assert nxt1.date() == before.date()
    assert (nxt1.hour, nxt1.minute, nxt1.second) == (mod.DAILY_HOUR, mod.DAILY_MINUTE, mod.DAILY_SECOND)
    assert nxt1 > before

    assert nxt2.date() == (after + timedelta(days=1)).date()
    assert (nxt2.hour, nxt2.minute, nxt2.second) == (mod.DAILY_HOUR, mod.DAILY_MINUTE, mod.DAILY_SECOND)


# -----------------------------------------------------------------------------
# 4) parse_args: CLI parsing
# -----------------------------------------------------------------------------
def test_parse_args(monkeypatch):
    """It should parse --daily and --run-now flags correctly."""
    monkeypatch.setattr(sys, "argv", ["prog"])
    ns = mod.parse_args()
    assert ns.daily is False and ns.run_now is False

    monkeypatch.setattr(sys, "argv", ["prog", "--daily"])
    ns = mod.parse_args()
    assert ns.daily is True and ns.run_now is False

    monkeypatch.setattr(sys, "argv", ["prog", "--daily", "--run-now"])
    ns = mod.parse_args()
    assert ns.daily is True and ns.run_now is True


# -----------------------------------------------------------------------------
# +A) _retrying_get: transient error then success
# -----------------------------------------------------------------------------
def test_retrying_get_transient_then_ok(monkeypatch):
    """It should retry after a transient error and succeed on the next attempt."""
    calls = {"n": 0}

    class Resp:
        def __init__(self):
            self.raw = io.BytesIO(b"")
        def raise_for_status(self):
            return None

    def fake_get(url, stream=True, timeout=...):
        calls["n"] += 1
        if calls["n"] == 1:
            raise requests.RequestException("temporary outage (simulated)")
        return Resp()

    monkeypatch.setattr(mod.requests, "get", fake_get)
    monkeypatch.setattr(mod, "RETRY_BACKOFF_SECONDS", 0)

    resp = mod._retrying_get("http://example")
    assert calls["n"] == 2
    assert hasattr(resp, "raw")


# -----------------------------------------------------------------------------
# +B) run_daily_forever(run_now=True): immediate run triggers once
# -----------------------------------------------------------------------------
def test_scheduler_run_now_triggers_once(monkeypatch):
    """It should run immediately when run_now=True, then stop cleanly."""
    calls = {"runs": 0}

    def fake_run_once():
        calls["runs"] += 1
        monkeypatch.setattr(mod, "_STOP", True)  # stop after first run

    # neutralize sleeping and signals
    monkeypatch.setattr(mod, "time", type("T", (), {"sleep": staticmethod(lambda *_: None)}))
    monkeypatch.setattr(mod.signal, "signal", lambda *_: None)

    monkeypatch.setattr(mod, "run_once", fake_run_once)
    monkeypatch.setattr(mod, "_STOP", False)

    mod.run_daily_forever(run_now=True)
    assert calls["runs"] >= 1
