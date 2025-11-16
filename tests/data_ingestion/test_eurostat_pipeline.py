import gzip
import sys
import types
from datetime import datetime
from io import BytesIO
from pathlib import Path

import pytest

from forexalt.data_ingestion import eurostat_pipeline as mod


def _gz_bytes(text: bytes) -> bytes:
    buf = BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb") as gz:
        gz.write(text)
    return buf.getvalue()


class _FakeResp:
    def __init__(self, content: bytes, status=200):
        self.content = content
        self.status_code = status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise mod.requests.HTTPError(f"HTTP {self.status_code}")


def test_fetch_writes_tsv(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """It should download gzipped TSV, decompress it, and write a .tsv file."""
    monkeypatch.setattr(mod, "RAW_DIR", tmp_path, raising=True)
    payload = b"a\tb\n1\t2\n"

    def fake_get(url: str, *args, **kwargs):
        assert "format=TSV" in url and "compressed=true" in url
        return _FakeResp(_gz_bytes(payload))

    monkeypatch.setattr(mod.requests, "get", fake_get, raising=True)

    result = mod.fetch_eurostat_tsv("demo")
    out = tmp_path / "demo.tsv"
    assert result.tsv_path == out and out.exists()
    assert out.read_text(encoding="utf-8") == payload.decode("utf-8")


def test_run_once_partial_failure(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, caplog) -> None:
    monkeypatch.setattr(mod, "RAW_DIR", tmp_path, raising=True)
    monkeypatch.setattr(mod, "DATASETS", ["ok", "fail", "ok2"], raising=True)

    def fake_get(url: str, *args, **kwargs):
        if "/fail?" in url:
            raise mod.requests.RequestException("network down (simulated)")
        return _FakeResp(_gz_bytes(b"k\t2024-01\nFR\t1\n"))

    monkeypatch.setattr(mod.requests, "get", fake_get, raising=True)

    caplog.clear()
    with caplog.at_level("INFO"):
        mod.run_once()

    assert (tmp_path / "ok.tsv").exists()
    assert (tmp_path / "ok2.tsv").exists()
    assert "FAIL fail" in caplog.text
    assert "Ingestion finished with errors" in caplog.text


def test_next_run_time_rules():
    """Before 23:00 -> same day 23:00; after 23:00 -> next day 23:00 (Europe/Paris)."""
    tz = mod.PARIS_TZ
    now = datetime(2025, 3, 10, 22, 59, 59, tzinfo=tz)
    nxt = mod._next_run_time(now)
    assert nxt == datetime(
        2025, 3, 10, mod.DAILY_HOUR, mod.DAILY_MINUTE, mod.DAILY_SECOND, tzinfo=tz
    )

    now2 = datetime(2025, 3, 10, 23, 0, 1, tzinfo=tz)
    nxt2 = mod._next_run_time(now2)
    assert nxt2 == datetime(
        2025, 3, 11, mod.DAILY_HOUR, mod.DAILY_MINUTE, mod.DAILY_SECOND, tzinfo=tz
    )


def test_parse_args():
    old_argv = sys.argv
    try:
        sys.argv = ["prog"]  # pas d’arguments pytest
        args = mod.parse_args()
        assert args.daily is False
        assert args.run_now is False
    finally:
        sys.argv = old_argv


def test_retrying_get_transient_then_ok(monkeypatch: pytest.MonkeyPatch):
    """_retrying_get should retry after failures and succeed."""
    calls = {"n": 0}

    def fake_http_get(url: str, timeout=...):
        calls["n"] += 1
        if calls["n"] < 3:
            raise mod.requests.RequestException("temporary glitch")
        return _FakeResp(_gz_bytes(b"a\\tb\\n1\\t2\\n"))

    monkeypatch.setattr(mod, "_http_get", fake_http_get, raising=True)
    monkeypatch.setattr(mod, "time", types.SimpleNamespace(sleep=lambda *_: None))

    resp = mod._retrying_get("http://example")
    assert isinstance(resp, _FakeResp)
    assert calls["n"] == 3


def test_scheduler_run_now_triggers_once(monkeypatch: pytest.MonkeyPatch):
    """When run_now=True, it should run once and stop cleanly."""
    calls = {"runs": 0}

    def fake_run_once():
        calls["runs"] += 1
        monkeypatch.setattr(mod, "_STOP", True, raising=True)

    monkeypatch.setattr(mod, "time", types.SimpleNamespace(sleep=lambda *_: None))
    monkeypatch.setattr(mod.signal, "signal", lambda *_: None)
    monkeypatch.setattr(mod, "run_once", fake_run_once, raising=True)

    mod.run_daily_forever(run_now=True)
    assert calls["runs"] == 1
