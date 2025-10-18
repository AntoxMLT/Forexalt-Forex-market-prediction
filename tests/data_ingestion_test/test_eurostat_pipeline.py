"""
Balanced (simple + targeted) test suite for eurostat_pipeline.

This suite is self-contained (no external fixtures). It mocks HTTP calls and
filesystem writes to validate behavior:
- Gzipped TSV is downloaded, decompressed in memory, and written as .tsv
- Batch continues on individual dataset failures
- Daily scheduler timing logic (23:00 Europe/Paris)
- CLI flags parsing
- Simple retry/backoff on transient HTTP errors
"""

from __future__ import annotations

import io
import gzip
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path
import sys
from typing import Any, Dict

import requests
import pytest

from data_ingestion import eurostat_pipeline as mod


def _gz_bytes(payload: bytes) -> io.BytesIO:
    """Return a BytesIO positioned at start that contains a gzipped `payload`."""
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb") as gz:
        gz.write(payload)
    buf.seek(0)
    return buf


class _FakeResp:
    """Minimal Response-like object compatible with ExitStack.enter_context.

    Provides:
    - .raw: binary stream like requests.Response.raw
    - .raise_for_status(): optional injection of HTTPError
    - context manager protocol (__enter__/__exit__) so the code can manage it
    """

    def __init__(self, raw: io.BytesIO, raise_http: bool = False) -> None:
        self.raw = raw
        self._raise_http = raise_http
        self.status_code = 200

    # requests-like API
    def raise_for_status(self) -> None:
        if self._raise_http:
            raise requests.HTTPError("HTTP error (simulated)")

    # context manager API used by ExitStack.enter_context(resp)
    def __enter__(self) -> "_FakeResp":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        # nothing special to close in this fake object
        return False


def test_fetch_writes_tsv(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """It should download gzipped TSV, decompress it, and write a .tsv file."""
    monkeypatch.setattr(mod, "RAW_DIR", tmp_path, raising=True)
    payload = b"a\tb\n1\t2\n"

    def fake_get(url: str, *args: Any, **kwargs: Dict[str, Any]) -> _FakeResp:
        assert "format=TSV" in url and "compressed=true" in url
        return _FakeResp(_gz_bytes(payload))

    monkeypatch.setattr(mod.requests, "get", fake_get, raising=True)

    result = mod.fetch_eurostat_tsv("demo")

    expected = tmp_path / "demo.tsv"
    assert result.tsv_path == expected
    assert expected.exists()
    assert expected.read_bytes() == payload


def test_run_once_partial_failure(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """It should continue processing other datasets even if one fails."""
    monkeypatch.setattr(mod, "RAW_DIR", tmp_path, raising=True)
    monkeypatch.setattr(mod, "DATASETS", ["ok", "fail", "ok2"], raising=True)

    def fake_get(url: str, *args: Any, **kwargs: Dict[str, Any]) -> _FakeResp:
        if "/fail?" in url:
            # Simulate a network error for a single dataset
            raise requests.RequestException("network down (simulated)")
        return _FakeResp(_gz_bytes(b"x\ty\n7\t8\n"))

    monkeypatch.setattr(mod.requests, "get", fake_get, raising=True)

    mod.run_once()

    assert (tmp_path / "ok.tsv").exists()
    assert (tmp_path / "ok2.tsv").exists()
    assert not (tmp_path / "fail.tsv").exists()


def test_next_run_time_rules() -> None:
    """It should return today 23:00 if before slot; otherwise next day 23:00."""
    tz = ZoneInfo("Europe/Paris")
    before = datetime(2025, 1, 1, 10, 0, 0, tzinfo=tz)
    after = datetime(2025, 1, 1, 23, 30, 0, tzinfo=tz)

    nxt1 = mod._next_run_time(before)
    nxt2 = mod._next_run_time(after)

    assert nxt1.date() == before.date()
    assert (nxt1.hour, nxt1.minute, nxt1.second) == (
        mod.DAILY_HOUR,
        mod.DAILY_MINUTE,
        mod.DAILY_SECOND,
    )
    assert nxt1 > before

    assert nxt2.date() == (after + timedelta(days=1)).date()
    assert (nxt2.hour, nxt2.minute, nxt2.second) == (
        mod.DAILY_HOUR,
        mod.DAILY_MINUTE,
        mod.DAILY_SECOND,
    )


def test_parse_args(monkeypatch: pytest.MonkeyPatch) -> None:
    """It should parse --daily and --run-now flags correctly."""
    monkeypatch.setattr(sys, "argv", ["prog"], raising=True)
    ns = mod.parse_args()
    assert ns.daily is False and ns.run_now is False

    monkeypatch.setattr(sys, "argv", ["prog", "--daily"], raising=True)
    ns = mod.parse_args()
    assert ns.daily is True and ns.run_now is False

    monkeypatch.setattr(sys, "argv", ["prog", "--daily", "--run-now"], raising=True)
    ns = mod.parse_args()
    assert ns.daily is True and ns.run_now is True


def test_retrying_get_transient_then_ok(monkeypatch: pytest.MonkeyPatch) -> None:
    """It should retry on a transient error and succeed on the next attempt."""
    calls = {"n": 0}

    class Resp:
        def __init__(self) -> None:
            self.raw = io.BytesIO(b"")

        def raise_for_status(self) -> None:
            return None

        def __enter__(self) -> "Resp":
            return self

        def __exit__(self, exc_type, exc, tb) -> None:
            return False

    def fake_get(url: str, *args: Any, **kwargs: Dict[str, Any]):
        calls["n"] += 1
        if calls["n"] == 1:
            raise requests.RequestException("temporary outage (simulated)")
        
        return Resp()

    
    monkeypatch.setattr(mod.requests, "get", fake_get, raising=True)
    monkeypatch.setattr(mod, "RETRY_BACKOFF_SECONDS", 0.0, raising=True)

    resp = mod._retrying_get("http://example")
    assert calls["n"] == 2
    assert hasattr(resp, "raw")


def test_scheduler_run_now_triggers_once(monkeypatch: pytest.MonkeyPatch) -> None:
    """It should run immediately when run_now=True, then stop cleanly."""
    calls = {"runs": 0}

    def fake_run_once() -> None:
        calls["runs"] += 1
        monkeypatch.setattr(mod, "_STOP", True, raising=True)

    monkeypatch.setattr(mod, "time", type("T", (), {"sleep": staticmethod(lambda *_: None)}), raising=True)
    monkeypatch.setattr(mod.signal, "signal", lambda *_: None, raising=False)

    monkeypatch.setattr(mod, "run_once", fake_run_once, raising=True)
    monkeypatch.setattr(mod, "_STOP", False, raising=True)

    mod.run_daily_forever(run_now=True)
    assert calls["runs"] >= 1
