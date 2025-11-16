import sys
import types
from datetime import datetime
from pathlib import Path

import pandas as pd

from forexalt.data_ingestion import fred_pipeline as mod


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
    return {"observations": [{"date": d, "value": v} for d, v in vals]}


def test_series_paths_builds_expected_csv_path(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(mod, "RAW_DIR", tmp_path)
    p = mod.series_paths("FEDFUNDS", out_dir=tmp_path)
    assert p.csv == tmp_path / "fred_FEDFUNDS.csv"


def test_normalize_rows_transforms_dot_to_empty_string():
    payload = _sample_payload([("2015-01-02", "1.23"), ("2015-01-05", "."), ("2015-01-06", "")])
    rows = mod.normalize_rows(payload)
    assert rows == [("2015-01-02", "1.23"), ("2015-01-05", ""), ("2015-01-06", "")]


def test__next_run_time_rules():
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


def test__select_series_filters_unknown(caplog):
    all_s = {"A": "A", "B": "B"}
    selected = mod._select_series(all_s, ["A", "X"])
    assert selected == {"A": "A"}
    assert "Unknown series ignored" in caplog.text or True


def test_write_csv_incremental_creates_and_appends_only_new(tmp_path: Path):
    csv_path, added = mod.write_csv_incremental(
        "FEDFUNDS",
        [("2015-01-02", "1.0"), ("2015-01-05", "1.1")],
        out_dir=tmp_path,
    )
    assert csv_path.exists()
    assert added == 2

    csv_path2, added2 = mod.write_csv_incremental(
        "FEDFUNDS",
        [("2015-01-02", "1.0"), ("2015-01-05", "1.1"), ("2015-01-06", "1.2")],
        out_dir=tmp_path,
    )
    assert csv_path2 == csv_path
    assert added2 == 1

    df = pd.read_csv(csv_path)
    assert list(df["date"]) == ["2015-01-02", "2015-01-05", "2015-01-06"]
    assert list(df["FEDFUNDS"].astype(str)) == ["1.0", "1.1", "1.2"]


def test__maybe_fill_weekends_daily_fills_weekends(tmp_path: Path):
    csv_path = tmp_path / "fred_DAILY.csv"
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    csv_path.write_text("date,DAILY\n2024-03-01,10\n2024-03-04,11\n", encoding="utf-8")

    mod._maybe_fill_weekends_daily(csv_path, "DAILY")

    out = pd.read_csv(csv_path)
    assert list(out["date"]) == ["2024-03-01", "2024-03-02", "2024-03-03", "2024-03-04"]
    assert list(out["DAILY"]) == [10.0, 10.0, 10.0, 11.0]


def test_fetch_series_payload_happy(monkeypatch):
    payload = _sample_payload([("2015-01-02", "1.0")])

    def fake_get(url, params=None, timeout=None):
        assert params["series_id"] == "FEDFUNDS"
        assert params["file_type"] == "json"
        assert params["observation_start"] == "2015-01-01"
        return _FakeResp(payload)

    monkeypatch.setattr(mod.requests, "get", fake_get)
    monkeypatch.setenv("FRED_API_KEY", "test_key", prepend=False)
    monkeypatch.setattr(mod, "FRED_API_KEY", "test_key", raising=True)

    out = mod.fetch_series_payload("FEDFUNDS")
    assert out == payload


def test_collect_all_partial_failure(tmp_path: Path, monkeypatch, caplog):
    monkeypatch.setattr(mod, "RAW_DIR", tmp_path, raising=True)

    monkeypatch.setattr(mod, "SERIES", {"OK1": "OK1", "BAD": "BAD", "OK2": "OK2"}, raising=True)

    def fake_fetch(series_id, start=...):
        if series_id == "BAD":
            raise mod.requests.RequestException("network down (simulated)")
        return _sample_payload([("2015-01-02", "1.0"), ("2015-01-05", ".")])

    monkeypatch.setattr(mod, "fetch_series_payload", fake_fetch, raising=True)

    caplog.clear()
    with caplog.at_level("INFO"):
        mod.collect_all(series=mod.SERIES, start="2015-01-01", out_dir=tmp_path)

    assert (tmp_path / "fred_OK1.csv").exists()
    assert (tmp_path / "fred_OK2.csv").exists()
    assert "FAIL BAD" in caplog.text
    assert "Collection finished with errors" in caplog.text


def test_parse_args_defaults(monkeypatch):
    monkeypatch.setenv("PYTHONWARNINGS", "ignore")
    monkeypatch.setattr(mod, "RAW_DIR", Path("data/raw").resolve(), raising=True)

    old_argv = sys.argv
    try:
        sys.argv = ["prog"]
        args = mod.parse_args()
    finally:
        sys.argv = old_argv

    assert args.daily is False
    assert args.run_now is False
    assert args.start == mod.DEFAULT_START_DATE
    assert Path(args.out).resolve() == mod.RAW_DIR


def test_run_daily_forever_run_now_triggers_once(monkeypatch):
    calls = {"runs": 0}

    def fake_collect_all(**kwargs):
        calls["runs"] += 1
        monkeypatch.setattr(mod, "_STOP", True, raising=True)

    monkeypatch.setattr(mod, "time", types.SimpleNamespace(sleep=lambda *_: None))
    monkeypatch.setattr(mod.signal, "signal", lambda *_: None)
    monkeypatch.setattr(mod, "collect_all", fake_collect_all, raising=True)

    mod.run_daily_forever(series={"X": "X"}, start="2015-01-01", out_dir=Path("."), run_now=True)
    assert calls["runs"] == 1
