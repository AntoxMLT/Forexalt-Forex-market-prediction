import gzip
import sys
import types
from io import BytesIO

import pytest

from forexalt.data_ingestion import eurostat_pipeline as mod

# ---- Helpers ----


def _gz_bytes(data: bytes) -> bytes:
    """Return gzipped payload."""
    buf = BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb") as gz:
        gz.write(data)
    return buf.getvalue()


class _FakeResp:
    """Simple fake Response."""

    def __init__(self, content: bytes, status: int = 200):
        self.content = content
        self.status_code = status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise mod.requests.HTTPError(f"HTTP {self.status_code}")


# ---- Normalize time ----


class TestNormalizeTime:
    def test_year(self):
        assert mod._normalize_time("2024") == "2024"

    def test_year_month(self):
        assert mod._normalize_time("2024-03") == "2024-03"

    def test_monthly(self):
        assert mod._normalize_time("2024M03") == "2024-03"

    def test_quarter(self):
        assert mod._normalize_time("2024Q2") == "2024-04"

    def test_invalid(self):
        assert mod._normalize_time("weird") == "weird"


# ---- Parse WIDE TSV ----


class TestParseWide:
    def test_parse_basic(self):
        tsv = "geo\\time\t2024-01\t2024-02\nFR\t1\t2\nDE\t3\t4\n"
        header, times, rows = mod._parse_wide(tsv)

        assert header == "geo\\time"
        assert times == ["2024-01", "2024-02"]
        assert rows == {
            "FR": {"2024-01": "1", "2024-02": "2"},
            "DE": {"2024-01": "3", "2024-02": "4"},
        }

    def test_parse_empty(self):
        header, times, rows = mod._parse_wide("")
        assert header == ""
        assert times == []
        assert rows == {}

    def test_parse_missing_values(self):
        tsv = "geo\\time\t2024-01\t2024-02\nFR\t1\t:\n"
        _, _, rows = mod._parse_wide(tsv)
        assert rows["FR"]["2024-02"] == ":"


# ---- Merge WIDE ----


class TestMergeWide:
    def test_merge_two_chunks(self):
        t1 = "geo\\time\t2024-01\nFR\t1\n"
        t2 = "geo\\time\t2024-02\nFR\t2\n"

        merged = mod._merge_wide([t1, t2])
        lines = merged.strip().split("\n")

        assert lines[0] == "geo\\time\t2024-01\t2024-02"
        assert lines[1] == "FR\t1\t2"

    def test_merge_missing(self):
        t1 = "geo\\time\t2024-01\nFR\t1\n"
        t2 = "geo\\time\t2024-02\nFR\t:\n"

        merged = mod._merge_wide([t1, t2])
        assert "FR\t1\t:" in merged


# ---- Gzip helpers ----


class TestGzipHelpers:
    def test_is_gzip_true(self):
        data = _gz_bytes(b"hello")
        assert mod._is_gzip(data) is True

    def test_is_gzip_false(self):
        assert mod._is_gzip(b"hello") is False

    def test_gunzip(self):
        txt = "hello world"
        gz = _gz_bytes(txt.encode())
        assert mod._gunzip_to_text(gz) == txt


# ---- Retry logic ----


class TestRetryingGet:
    def test_retry_transient_then_ok(self, monkeypatch):
        calls = {"n": 0}

        def fake_http_get(url, timeout=None):
            calls["n"] += 1
            if calls["n"] < 3:
                raise mod.requests.RequestException("fail")
            return _FakeResp(_gz_bytes(b"ok"))

        monkeypatch.setattr(mod, "_http_get", fake_http_get)
        monkeypatch.setattr(mod, "time", types.SimpleNamespace(sleep=lambda *_: None))

        resp = mod._retrying_get("http://test")
        assert isinstance(resp, _FakeResp)
        assert calls["n"] == 3


# ---- fetch_eurostat_tsv — standard mode ----


class TestFetchEurostatTsv:
    def test_fetch_standard(self, monkeypatch, tmp_path):
        monkeypatch.setattr(mod, "DATA_RAW", tmp_path)

        payload = b"a\tb\n1\t2\n"

        def fake_get(url, timeout=None):
            return _FakeResp(_gz_bytes(payload))

        monkeypatch.setattr(mod.requests, "get", fake_get)

        result = mod.fetch_eurostat_tsv("demo")
        out = tmp_path / "demo.tsv"

        assert result.tsv_path == out
        assert out.exists()
        assert out.read_text() == payload.decode()

    def test_retry_without_period_allowed(self, monkeypatch, tmp_path):
        monkeypatch.setattr(mod, "DATA_RAW", tmp_path)

        calls = {"n": 0}

        def fake_get(url, timeout=None):
            calls["n"] += 1
            if "startPeriod" in url:
                raise mod.requests.RequestException("fail start")
            return _FakeResp(_gz_bytes(b"a\t2024-01\nFR\t1\n"))

        monkeypatch.setattr(mod.requests, "get", fake_get)

        code = next(iter(mod.ALLOW_NO_PERIOD_RETRY))
        result = mod.fetch_eurostat_tsv(code)

        assert result.tsv_path.exists()
        assert calls["n"] == mod.MAX_RETRIES + 1

    def test_retry_without_period_forbidden(self, monkeypatch, tmp_path):
        monkeypatch.setattr(mod, "DATA_RAW", tmp_path)

        def fake_get(url, timeout=None):
            raise mod.requests.RequestException("fail always")

        monkeypatch.setattr(mod.requests, "get", fake_get)

        forbidden_code = "tec00001"  # always present but NOT allowed
        assert forbidden_code not in mod.ALLOW_NO_PERIOD_RETRY

        with pytest.raises(ValueError):
            mod.fetch_eurostat_tsv(forbidden_code)


# ---- Heavy recursive fetch ----


class TestHeavyRecursiveFetch:
    def test_heavy_dataset_triggers_recursive(self, monkeypatch, tmp_path):
        monkeypatch.setattr(mod, "DATA_RAW", tmp_path)

        calls = {"n": 0}

        def fake_rec(code, out_path):
            calls["n"] += 1
            out_path.write_text("OK")

        monkeypatch.setattr(mod, "_fetch_recursive_wide", fake_rec)

        result = mod.fetch_eurostat_tsv("sts_inpr_m")

        assert calls["n"] == 1
        assert result.tsv_path.exists()


# ---- run_once() ----


class TestRunOnce:
    def test_run_once_partial_failure(self, monkeypatch, tmp_path, caplog):
        monkeypatch.setattr(mod, "DATA_RAW", tmp_path)
        monkeypatch.setattr(mod, "EUROSTAT_DATASETS", ["ok", "fail", "ok2"])

        def fake_get(url, timeout=None):
            if "/fail?" in url:
                raise mod.requests.RequestException("network fail")
            return _FakeResp(_gz_bytes(b"a\t2024-01\nFR\t1\n"))

        monkeypatch.setattr(mod.requests, "get", fake_get)

        caplog.clear()
        with caplog.at_level("INFO"):
            mod.run_once()

        # Written
        assert (tmp_path / "ok.tsv").exists()
        assert (tmp_path / "ok2.tsv").exists()

        # Errors logged
        assert "FAIL fail" in caplog.text
        assert "errors" in caplog.text.lower()


# ---- parse_args() ----


class TestParseArgs:
    def test_parse_args_no_flags(self):
        old = sys.argv
        try:
            sys.argv = ["prog"]  # no CLI flags
            args = mod.parse_args()
            # The script currently has no flags → ensure no crash
            assert args is not None
        finally:
            sys.argv = old


# ---- Period windows ----


class TestPeriodWindows:
    def test_half_year_windows(self):
        wins = mod._half_year_windows(2024)
        assert wins == [("2024-01", "2024-06"), ("2024-07", "2024-12")]

    def test_quarter_windows(self):
        wins = mod._quarter_windows(2024)
        assert wins == [
            ("2024-01", "2024-03"),
            ("2024-04", "2024-06"),
            ("2024-07", "2024-09"),
            ("2024-10", "2024-12"),
        ]

    def test_month_windows(self):
        wins = mod._month_windows(2024)
        assert len(wins) == 12
        assert wins[0] == ("2024-01", "2024-01")
        assert wins[-1] == ("2024-12", "2024-12")


# ---- Build URL ----


class TestBuildUrl:
    def test_build_url_with_period(self):
        url = mod._build_url("demo", "2020-01", "2020-12")
        assert "demo" in url
        assert "startPeriod=2020-01" in url
        assert "endPeriod=2020-12" in url

    def test_build_url_no_period(self):
        url = mod._build_url("demo", None, None)
        # Doit utiliser EUROSTAT_URL_NO_PERIOD
        assert "startPeriod" not in url
        assert "endPeriod" not in url
        assert "demo" in url


# ---- Retry logic ----


class TestRetryingGetAdditional:
    ...

    def test_retry_all_fail_raises(self, monkeypatch):
        def fake_http_get(url, timeout=None):
            raise mod.requests.RequestException("always fail")

        monkeypatch.setattr(mod, "_http_get", fake_http_get)
        monkeypatch.setattr(mod, "time", types.SimpleNamespace(sleep=lambda *_: None))

        with pytest.raises(mod.requests.RequestException):
            mod._retrying_get("http://example.com")


# ---- Collect texts ----


class TestHeavyRecursiveCollect:
    def test_collect_texts_for_year_full_year_gzip(self, monkeypatch):
        def fake_download(code, start, end):
            return _gz_bytes(b"TSV_DATA")

        monkeypatch.setattr(mod, "_download_sdmx", fake_download)
        texts = mod._collect_texts_for_year("demo", 2024)

        assert texts == ["TSV_DATA"]


# ---- Fetch recursive ----


class TestFetchRecursiveWide:
    def test_fetch_recursive_wide_writes_merged_tsv(self, monkeypatch, tmp_path):
        monkeypatch.setattr(mod, "START_YEAR", 2024)
        monkeypatch.setattr(mod, "TODAY", mod.TODAY.replace(year=2024))

        def fake_collect(code, year):
            assert code == "demo"
            return ["geo\\time\t2024-01\nFR\t1\n", "geo\\time\t2024-02\nFR\t2\n"]

        def fake_download(code, start, end):
            return b""  # not gzip

        monkeypatch.setattr(mod, "_collect_texts_for_year", fake_collect)
        monkeypatch.setattr(mod, "_download_sdmx", fake_download)
        monkeypatch.setattr(mod, "_is_gzip", lambda data: data.startswith(b"\x1f\x8b"))

        out_path = tmp_path / "demo.tsv"
        mod._fetch_recursive_wide("demo", out_path)

        assert out_path.exists()
        content = out_path.read_text()
        assert "2024-01" in content
        assert "2024-02" in content
        assert "FR\t1\t2" in content
