import argparse
import gzip
import logging
import re
import sys
import time
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

import requests
from requests import Response

from forexalt.config.constants import (
    ALLOW_NO_PERIOD_RETRY,
    DEFAULT_TIMEOUT,
    EUROSTAT_DATASETS,
    EUROSTAT_URL_NO_PERIOD,
    EUROSTAT_URL_WITH_PERIOD,
    MAX_RETRIES,
    RETRY_BACKOFF_SECONDS,
    START_YEAR,
    TODAY,
)
from forexalt.config.paths import DATA_RAW

logger = logging.getLogger("eurostat_ingest")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)


# ---- Dataclasses ----
@dataclass(frozen=True)
class TsvResult:
    """Represents a successfully produced TSV file."""

    tsv_path: Path


# ---- HTTP utilities ----
def _http_get(url: str, timeout: int = DEFAULT_TIMEOUT) -> Response:
    """Send a GET request and raise an error on failure."""
    resp = requests.get(url, timeout=timeout)
    resp.raise_for_status()
    return resp


def _retrying_get(url: str) -> Response:
    """Retry HTTP GET several times with exponential backoff."""
    last_exc = None

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            return _http_get(url)
        except (requests.HTTPError, requests.RequestException) as exc:
            last_exc = exc
            logger.warning(
                "GET failed (%s/%s) for %s: %s",
                attempt,
                MAX_RETRIES,
                url,
                exc,
            )
            if attempt < MAX_RETRIES:
                time.sleep(RETRY_BACKOFF_SECONDS * attempt)

    raise last_exc or RuntimeError("Unexpected retry state")


# ---- Gzip utilities ----
def _is_gzip(data: bytes) -> bool:
    """Return True if payload begins with gzip signature bytes."""
    return data.startswith(b"\x1f\x8b")


def _gunzip_to_text(data: bytes) -> str:
    """Decode gzip-compressed Eurostat payload."""
    with gzip.GzipFile(fileobj=BytesIO(data)) as gz:
        return gz.read().decode("utf-8", errors="replace")


def _write_text(path: Path, text: str) -> None:
    """Write plain text to file and ensure parent folder exists."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


# ---- Period utilities ----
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


# ---- Eurostat download helpers ----
def _build_url(code: str, start: str | None, end: str | None) -> str:
    """Build Eurostat SDMX URL."""
    if start is None and end is None:
        return EUROSTAT_URL_NO_PERIOD.format(code=code)

    url = EUROSTAT_URL_WITH_PERIOD.format(code=code)
    if start:
        url += f"&startPeriod={start}"
    if end:
        url += f"&endPeriod={end}"
    return url


def _download_sdmx(code: str, start: str | None, end: str | None) -> bytes:
    """Download an SDMX gzip blob for a given period."""
    url = _build_url(code, start, end)
    label = f"{start or ''}..{end or ''}".strip(".")
    logger.info("Downloading %s [%s] from %s", code, label, url)
    return _retrying_get(url).content


# ---- TSV parsing & merging ----
def _normalize_time(raw: str) -> str:
    """Normalize Eurostat times (YYYY, YYYY-MM, YYYYQx, YYYYMx)."""
    if re.fullmatch(r"\d{4}$", raw):
        return raw
    if re.fullmatch(r"\d{4}-\d{2}$", raw):
        return raw
    if re.fullmatch(r"\d{4}M\d{2}$", raw):  # monthly
        return f"{raw[:4]}-{raw[-2:]}"
    if re.fullmatch(r"\d{4}Q[1-4]$", raw):  # quarterly
        mapping = {"1": "01", "2": "04", "3": "07", "4": "10"}
        return f"{raw[:4]}-{mapping[raw[-1]]}"
    return raw


def _parse_wide(tsv_text: str) -> tuple[str, list[str], dict[str, dict[str, str]]]:
    """Parse a Eurostat WIDE TSV block."""
    lines = tsv_text.splitlines()
    if not lines:
        return "", [], {}

    header = lines[0].split("\t")
    key_header = header[0]
    time_cols = [_normalize_time(c.strip()) for c in header[1:]]

    rows: dict[str, dict[str, str]] = {}
    for line in lines[1:]:
        if not line:
            continue
        cells = line.split("\t")
        key = cells[0].strip()
        values = cells[1:]
        row = rows.setdefault(key, {})
        for t, v in zip(time_cols, values, strict=False):
            row[t] = v.strip()

    return key_header, time_cols, rows


def _time_key(t: str) -> tuple[int, int]:
    """Sorting key for time columns."""
    if "-" in t:
        y, m = t.split("-")
        return int(y), int(m)
    return int(t), 0


def _merge_wide(chunks: list[str]) -> str:
    """Merge multiple Eurostat WIDE TSV fragments."""
    key_header_global = None
    all_times = set()
    rows_global: dict[str, dict[str, str]] = {}

    for txt in chunks:
        key_header, times, rows = _parse_wide(txt)
        if key_header and key_header_global is None:
            key_header_global = key_header

        all_times.update(times)

        for k, kv in rows.items():
            rows_global.setdefault(k, {}).update(kv)

    if key_header_global is None:
        raise RuntimeError("No TSV header found in chunks.")

    times_sorted = sorted(all_times, key=_time_key)

    out = ["\t".join([key_header_global] + times_sorted)]
    for key in sorted(rows_global):
        row = [rows_global[key].get(t, ":") for t in times_sorted]
        out.append("\t".join([key] + row))

    return "\n".join(out) + "\n"


# ----- Recursive fetch for large datasets ----
def _collect_texts_for_year(code: str, year: int) -> list[str]:
    """Try year → half-year → quarter → month until a valid gzip is found."""
    texts: list[str] = []

    # Try the full year
    data = _download_sdmx(code, f"{year}-01", f"{year}-12")
    if _is_gzip(data):
        return [_gunzip_to_text(data)]

    logger.warning("Non-gzip for %s in %s — trying halves", code, year)

    # Split in halves → quarters → months
    for hs, he in _half_year_windows(year):
        d = _download_sdmx(code, hs, he)
        if _is_gzip(d):
            texts.append(_gunzip_to_text(d))
            continue

        logger.warning("Non-gzip for %s in %s [%s..%s] — trying quarters", code, year, hs, he)

        for qs, qe in [w for w in _quarter_windows(year) if hs <= w[0] and w[1] <= he]:
            dq = _download_sdmx(code, qs, qe)
            if _is_gzip(dq):
                texts.append(_gunzip_to_text(dq))
                continue

            logger.warning(
                "Non-gzip for %s in %s [%s..%s] — trying months",
                code,
                year,
                qs,
                qe,
            )

            for ms, me in [w for w in _month_windows(year) if qs <= w[0] and w[1] <= qe]:
                dm = _download_sdmx(code, ms, me)
                if not _is_gzip(dm):
                    preview = dm[:400].decode(errors="replace")
                    raise RuntimeError(
                        f"Response not gzipped for {code} [{ms}..{me}] (preview: {preview})"
                    )
                texts.append(_gunzip_to_text(dm))

    return texts


def _fetch_recursive_wide(code: str, out_path: Path) -> None:
    """Fetch a large dataset piecewise and merge all chunks in WIDE format."""
    chunks: list[str] = []

    # Past years
    for year in range(START_YEAR, TODAY.year):
        chunks.extend(_collect_texts_for_year(code, year))

    # Current year
    cur_start = f"{TODAY.year}-01"
    data = _download_sdmx(code, cur_start, None)
    if _is_gzip(data):
        chunks.append(_gunzip_to_text(data))
    else:
        logger.warning("Non-gzip for %s in current year — splitting further", code)
        chunks.extend(_collect_texts_for_year(code, TODAY.year))

    final = _merge_wide(chunks)
    _write_text(out_path, final)


# ---- Public entrypoint ----
def fetch_eurostat_tsv(code: str) -> TsvResult:
    """Download and store Eurostat TSV for a given code."""
    out_path = DATA_RAW / f"{code}.tsv"

    # Heavy recursive datasets
    if code in {"sts_inpr_m", "sts_trtu_m"}:
        _fetch_recursive_wide(code, out_path)
        logger.info("Wrote %s", out_path)
        return TsvResult(out_path)

    # Standard one-shot mode
    url = _build_url(code, f"{START_YEAR}-01", None)
    logger.info("Downloading %s from %s", code, url)

    try:
        data = _retrying_get(url).content
        if not _is_gzip(data):
            raise RuntimeError("Response not gzipped (startPeriod)")
        _write_text(out_path, _gunzip_to_text(data))
        return TsvResult(out_path)

    except Exception as exc:
        logger.warning("With startPeriod failed for %s: %s", code, exc)
        if code not in ALLOW_NO_PERIOD_RETRY:
            raise ValueError(f"Retry without startPeriod is forbidden for {code}") from exc

    # Retry without period
    url2 = _build_url(code, None, None)
    logger.info("Retry without startPeriod → %s", url2)
    data2 = _retrying_get(url2).content
    if not _is_gzip(data2):
        raise RuntimeError("Response not gzipped (no-period)")
    _write_text(out_path, _gunzip_to_text(data2))
    return TsvResult(out_path)


# ---- CLI ----
def run_once() -> None:
    """Run full ingestion on all configured datasets."""
    logger.info(
        "Starting Eurostat ingestion (datasets=%s, start_year=%s)",
        ",".join(EUROSTAT_DATASETS),
        START_YEAR,
    )

    errors = False
    for code in EUROSTAT_DATASETS:
        try:
            fetch_eurostat_tsv(code)
        except Exception as exc:
            errors = True
            logger.error("FAIL %s: %s", code, exc)

    if errors:
        logger.warning("Ingestion finished with errors")
    else:
        logger.info("Ingestion finished successfully")


def parse_args() -> argparse.Namespace:
    """Parse CLI arguments (no flags for now)."""
    return argparse.ArgumentParser(description="Eurostat TSV ingestion script.").parse_args()


def main() -> None:
    parse_args()
    run_once()


if __name__ == "__main__":
    main()
