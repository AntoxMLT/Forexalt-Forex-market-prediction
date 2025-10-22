"""
Very simple test for src/main.py:
- ensures eurostat.run_once is called before fred.collect_all
"""

from __future__ import annotations
import pytest
import main as entry 


def test_main_calls_eurostat_then_fred(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []

    def fake_eurostat_run_once() -> None:
        calls.append("eurostat")

    def fake_fred_collect_all(**kwargs) -> None:
        calls.append("fred")

    monkeypatch.setattr(entry.eurostat, "run_once", fake_eurostat_run_once, raising=True)
    monkeypatch.setattr(entry.fred, "collect_all", fake_fred_collect_all, raising=True)

    entry.main()

    assert calls == ["eurostat", "fred"]
