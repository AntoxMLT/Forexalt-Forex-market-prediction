# ============================================================
# Download and update macroeconomic datasets from EUROSTAT API
# for the ForeXalt project. Handles data extraction, decompression,
# and storage in the raw database folder (/data/raw).
# ============================================================

from __future__ import annotations

import argparse
import gzip
import logging
import os
import re
import sys
import time
from dataclasses import dataclass
from datetime import datetime
from io import BytesIO
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from requests import Response

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)

START_YEAR = int(os.getenv("EUROSTAT_START_YEAR", "2015"))
PARIS_TZ = ZoneInfo("Europe/Paris")
TODAY = datetime.now(PARIS_TZ)

URL_BASE = "https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/{code}"
URL_WITH_PERIOD = URL_BASE + "?format=TSV&compressed=true"
URL_NO_PERIOD = URL_BASE + "?format=TSV&compressed=true"

_default_datasets = [
    "prc_hicp_manr",
    "tec00001",
    "sts_inpr_m",
    "sts_trtu_m",
    "irt_st_m",
    "irt_lt_mcby_m",
    "tps00203",
]
_env_ds = os.getenv("EUROSTAT_DATASETS", "").strip()
DATASETS: list[str] = (
    [s.strip() for s in _env_ds.split(",") if s.strip()] if _env_ds else _default_datasets
)

ALLOW_NO_PERIOD_RETRY = {"prc_hicp_manr"}

DEFAULT_TIMEOUT = 120
MAX_RETRIES = 3
RETRY_BACKOFF_SECONDS = 1.5

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("eurostat_ingest_ci")


@dataclass(frozen=True)
class TsvResult:
    """Represents a successfully written TSV path."""

    tsv_path: Path


def _http_get(url: str, timeout: int = DEFAULT_TIMEOUT) -> Response:
    resp = requests.get(url, stream=False, timeout=timeout)
    resp.raise_for_status()
    return resp


def _retrying_get(url: str) -> Response:
    last_exc: Exception | None = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            return _http_get(url)
        except (requests.HTTPError, requests.RequestException) as exc:
            last_exc = exc
            logger.warning("GET failed (%s/%s) for %s: %s", attempt, MAX_RETRIES, url, exc)
            if attempt < MAX_RETRIES:
                time.sleep(RETRY_BACKOFF_SECONDS * attempt)
    if last_exc is not None:
        raise last_exc
    raise RuntimeError("Unexpected state: no exception captured but retry failed")


def _is_gzip(data: bytes) -> bool:
    return len(data) >= 2 and data[0] == 0x1F and data[1] == 0x8B


def _gunzip_to_text(data: bytes) -> str:
    with gzip.GzipFile(fileobj=BytesIO(data)) as gz:
        return gz.read().decode("utf-8", errors="replace")


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        f.write(text)


def _half_year_windows(year: int) -> list[tuple[str, str]]:
    return [(f"{year}-01", f"{year}-06"), (f"{year}-07", f"{year}-12")]


def _quarter_windows(year: int) -> list[tuple[str, str]]:
    return [
        (f"{year}-01", f"{year}-03"),
        (f"{year}-04", f"{year}-06"),
        (f"{year}-07", f"{year}-09"),
        (f"{year}-10", f"{year}-12"),
    ]


def _month_windows(year: int) -> list[tuple[str, str]]:
    return [(f"{year}-{m:02d}", f"{year}-{m:02d}") for m in range(1, 13)]


def _build_url(code: str, start: str | None, end: str | None) -> str:
    if start is None and end is None:
        return URL_NO_PERIOD.format(code=code)
    url = URL_WITH_PERIOD.format(code=code)
    if start:
        url += f"&startPeriod={start}"
    if end:
        url += f"&endPeriod={end}"
    return url


def _download_sdmx(code: str, start: str | None, end: str | None) -> bytes:
    url = _build_url(code, start, end)
    label = f"{start or ''}..{end or ''}".strip(".")
    logger.info("Downloading %s [%s] from %s", code, label, url)
    return _retrying_get(url).content


def _parse_wide(tsv_text: str) -> tuple[str, list[str], dict[str, dict[str, str]]]:
    """
    Returns: (key_header, time_cols, rows_map)
      - key_header: first column header (e.g. "s_adj,unit,nace_r2,geo\\time")
      - time_cols : list of time column names in this chunk
      - rows_map  : key -> { time -> cell_text }
    """
    lines = tsv_text.splitlines()
    if not lines:
        return "", [], {}

    header_cells = lines[0].split("\t")
    key_header = header_cells[0]
    time_cols = header_cells[1:]

    rows_map: dict[str, dict[str, str]] = {}
    for line in lines[1:]:
        if not line:
            continue
        cells = line.split("\t")
        key = cells[0]
        values = cells[1:]
        row = rows_map.setdefault(key, {})
        for t, val in zip(time_cols, values, strict=False):
            row[t] = val
    return key_header, time_cols, rows_map


def _normalize_time(s: str) -> str:
    s = s.strip()
    if re.fullmatch(r"\d{4}$", s):
        return s
    if re.fullmatch(r"\d{4}-\d{2}$", s):
        return s
    if re.fullmatch(r"\d{4}M\d{2}$", s):
        return f"{s[:4]}-{s[-2:]}"
    if re.fullmatch(r"\d{4}Q[1-4]$", s):
        q = int(s[-1])
        month = {1: "01", 2: "04", 3: "07", 4: "10"}[q]
        return f"{s[:4]}-{month}"
    return s


def _time_key(t: str) -> tuple[int, int]:
    """Sort helper: 'YYYY' → (YYYY, 0), 'YYYY-MM' → (YYYY, MM)."""
    if "-" in t:
        y, m = t.split("-")
        return (int(y), int(m))
    return (int(t), 0)


def _merge_wide(chunks: list[str]) -> str:
    """
    Merge multiple Eurostat-wide TSV chunks:
      - union of all time columns,
      - accumulate cells per row key,
      - write with sorted time columns.
    """
    key_header_global: str | None = None
    all_times: set[str] = set()
    rows_global: dict[str, dict[str, str]] = {}

    for txt in chunks:
        key_header, times, rows = _parse_wide(txt)
        if key_header and key_header_global is None:
            key_header_global = key_header
        all_times.update(times)
        for k, kv in rows.items():
            tgt = rows_global.setdefault(k, {})
            tgt.update(kv)

    if key_header_global is None:
        raise RuntimeError("No header found while merging chunks.")

    times_sorted = sorted(all_times, key=_time_key)

    out_lines: list[str] = []
    out_lines.append("\t".join([key_header_global] + times_sorted))
    for key in sorted(rows_global.keys()):
        row_cells = [rows_global[key].get(t, ":") for t in times_sorted]
        out_lines.append("\t".join([key] + row_cells))

    return "\n".join(out_lines) + "\n"


def _collect_texts_for_year(code: str, year: int) -> list[str]:
    """
    Try year → half → quarter → month until we get gzipped TSV(s).
    Returns a list of TSV texts for that year.
    """
    texts: list[str] = []

    data = _download_sdmx(code, f"{year}-01", f"{year}-12")
    if _is_gzip(data):
        texts.append(_gunzip_to_text(data))
        return texts

    logger.warning("Non-gzip for %s in %s — trying half-years", code, year)

    for hs, he in _half_year_windows(year):
        d = _download_sdmx(code, hs, he)
        if _is_gzip(d):
            texts.append(_gunzip_to_text(d))
            continue

        logger.warning("Non-gzip for %s in %s [%s..%s] — trying quarters", code, year, hs, he)

        for qs, qe in [w for w in _quarter_windows(year) if w[0] >= hs and w[1] <= he]:
            dq = _download_sdmx(code, qs, qe)
            if _is_gzip(dq):
                texts.append(_gunzip_to_text(dq))
                continue

            logger.warning("Non-gzip for %s in %s [%s..%s] — trying months", code, year, qs, qe)
            for ms, me in [w for w in _month_windows(year) if qs <= w[0] <= w[1] <= qe]:
                dm = _download_sdmx(code, ms, me)
                if not _is_gzip(dm):
                    preview = dm[:400].decode(errors="replace")
                    raise RuntimeError(
                        f"Response not gzipped for {code} [{ms}..{me}] (preview): {preview}"
                    )
                texts.append(_gunzip_to_text(dm))

    return texts


def _fetch_recursive_wide(code: str, out_path: Path) -> None:
    """
    Fetch a heavy dataset (year → half → quarter → month) and merge in WIDE format.
    """
    chunks: list[str] = []
    for year in range(START_YEAR, TODAY.year):
        chunks.extend(_collect_texts_for_year(code, year))

    cur_start = f"{TODAY.year}-01"
    data = _download_sdmx(code, cur_start, None)
    if _is_gzip(data):
        chunks.append(_gunzip_to_text(data))
    else:
        logger.warning("Non-gzip for %s in current year — splitting within current year", code)
        chunks.extend(_collect_texts_for_year(code, TODAY.year))

    final_text = _merge_wide(chunks)
    _write_text(out_path, final_text)


def fetch_eurostat_tsv(code: str) -> TsvResult:
    """
    Download gzipped TSV for `code`, write `<code>.tsv`.

    - Heavy datasets (sts_inpr_m, sts_trtu_m): recursive split + WIDE merge.
    - Others: single-shot (startPeriod START_YEAR); optional no-period retry.
    """
    out_path = RAW_DIR / f"{code}.tsv"

    if code in {"sts_inpr_m", "sts_trtu_m"}:
        _fetch_recursive_wide(code, out_path)
        logger.info("Wrote %s", out_path)
        return TsvResult(tsv_path=out_path)

    url = _build_url(code, f"{START_YEAR}-01", None)
    logger.info("Downloading %s from %s", code, url)
    try:
        data = _retrying_get(url).content
        if not _is_gzip(data):
            raise RuntimeError(
                f"Response not gzipped for {code} (preview): {data[:400].decode(errors='replace')}"
            )
        _write_text(out_path, _gunzip_to_text(data))
        logger.info("Wrote %s", out_path)
        return TsvResult(tsv_path=out_path)
    except Exception as exc:
        logger.warning("With startPeriod failed for %s: %s", code, exc)
        if code not in ALLOW_NO_PERIOD_RETRY:
            raise

    url2 = _build_url(code, None, None)
    logger.info("Retry without startPeriod → %s", url2)
    data2 = _retrying_get(url2).content
    if not _is_gzip(data2):
        raise RuntimeError(
            f"Response not gzipped (no-period) for {code} (preview): {data2[:400].decode(errors='replace')}"
        )
    _write_text(out_path, _gunzip_to_text(data2))
    logger.info("Wrote %s", out_path)
    return TsvResult(tsv_path=out_path)


def run_once() -> None:
    had_errors = False
    logger.info(
        "Starting Eurostat ingestion (datasets=%s, start_year=%s)", ",".join(DATASETS), START_YEAR
    )
    for code in DATASETS:
        try:
            fetch_eurostat_tsv(code)
        except Exception as exc:
            had_errors = True
            logger.error("FAIL %s: %s", code, exc)
    if had_errors:
        logger.warning("Ingestion finished with errors")
    else:
        logger.info("Ingestion finished successfully")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Eurostat TSV ingest — one-shot (GitLab CI Schedules)."
    )
    return parser.parse_args()


def main() -> None:
    _ = parse_args()
    run_once()


if __name__ == "__main__":
    main()
