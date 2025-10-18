"""
Eurostat raw ingestion (TSV only).

- Downloads datasets from Eurostat's SDMX 2.1 TSV endpoint (compressed).
- Decompresses in memory and writes a single <code>.tsv into data/raw.
- Idempotent: each run overwrites the same TSV file.
- No transforms: this is a bronze/raw ingestion.
"""

from __future__ import annotations

import argparse
import gzip
import logging
import shutil
import signal
import sys
import time
from contextlib import ExitStack
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, List

from zoneinfo import ZoneInfo  # stdlib (Python 3.9+)

import requests
from requests import Response

PROJECT_ROOT: Path = Path(__file__).resolve().parents[2]
RAW_DIR: Path = PROJECT_ROOT / "data" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)

EUROSTAT_SDMX_TSV_URL: str = (
    "https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/{code}?format=TSV&compressed=true"
)


DATASETS: List[str] = [
    "prc_hicp_manr",
    "tec00001",
    "teiis080",
    "teiis200",
    "teimf040",
    "teimf050",
    "tps00203",
]

DEFAULT_TIMEOUT: int = 120
MAX_RETRIES: int = 3
RETRY_BACKOFF_SECONDS: float = 1.5

PARIS_TZ: ZoneInfo = ZoneInfo("Europe/Paris")
DAILY_HOUR: int = 23
DAILY_MINUTE: int = 0
DAILY_SECOND: int = 0


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("eurostat_ingest")


@dataclass(frozen=True)
class TsvResult:
    """Path to the written TSV file."""
    tsv_path: Path


def _http_get(url: str, timeout: int = DEFAULT_TIMEOUT) -> Response:
    """Perform a GET request with streaming and raise on error."""
    resp: Response = requests.get(url, stream=True, timeout=timeout)
    resp.raise_for_status()
    return resp


def _retrying_get(url: str) -> Response:
    """GET with simple retry/backoff for transient errors."""
    last_exc: Optional[Exception] = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            return _http_get(url)
        except (requests.HTTPError, requests.RequestException) as exc:
            last_exc = exc
            logger.warning("GET failed (%s/%s) for %s: %s", attempt, MAX_RETRIES, url, exc)
            if attempt < MAX_RETRIES:
                time.sleep(RETRY_BACKOFF_SECONDS * attempt)
    assert last_exc is not None
    raise last_exc


def fetch_eurostat_tsv(code: str) -> TsvResult:
    """Download a gzipped TSV for `code`, decompress, and write `<code>.tsv`."""
    url: str = EUROSTAT_SDMX_TSV_URL.format(code=code)
    out_path: Path = RAW_DIR / f"{code}.tsv"

    logger.info("Downloading %s from %s", code, url)
    resp: Response = _retrying_get(url)

    with ExitStack() as stack:
        stack.enter_context(resp)
        with gzip.GzipFile(fileobj=resp.raw) as gz, out_path.open("wb") as f_out:
            shutil.copyfileobj(gz, f_out)

    logger.info("Wrote %s", out_path)
    return TsvResult(tsv_path=out_path)


def run_once() -> None:
    """Fetch all configured datasets and write TSV files."""
    any_fail: bool = False
    for code in DATASETS:
        try:
            fetch_eurostat_tsv(code)
        except Exception as exc: 
            any_fail = True
            logger.error("FAIL %s: %s", code, exc)

    if any_fail:
        logger.warning("Ingestion finished with errors")
    else:
        logger.info("Ingestion finished successfully")


_STOP: bool = False


def _handle_stop(signum: int, _frame: Optional[object]) -> None:
    """Stop the loop cleanly after the current cycle."""
    global _STOP
    logger.info("Received signal %s; stopping after current cycle.", signum)
    _STOP = True


def _next_run_time(now: datetime) -> datetime:
    """Return the next daily run at 23:00 Europe/Paris (timezone-aware)."""
    assert now.tzinfo is not None
    candidate = now.replace(hour=DAILY_HOUR, minute=DAILY_MINUTE, second=DAILY_SECOND, microsecond=0)
    if now >= candidate:
        candidate = (candidate + timedelta(days=1)).replace(
            hour=DAILY_HOUR, minute=DAILY_MINUTE, second=DAILY_SECOND, microsecond=0
        )
    return candidate


def run_daily_forever(run_now: bool = False) -> None:
    """Run once now (optional), then every day at 23:00 Europe/Paris."""
    signal.signal(signal.SIGINT, _handle_stop)
    signal.signal(signal.SIGTERM, _handle_stop)

    if run_now:
        logger.info("Running immediately (--run-now)")
        run_once()
        if _STOP:
            return

    while not _STOP:
        now = datetime.now(PARIS_TZ)
        nxt = _next_run_time(now)
        sleep_sec = (nxt - now).total_seconds()
        logger.info("Next run at %s (in ~%.1f minutes)", nxt.isoformat(), sleep_sec / 60.0)

        remaining = sleep_sec
        step = 5.0
        while remaining > 0 and not _STOP:
            t = min(step, remaining)
            time.sleep(t)
            remaining -= t

        if _STOP:
            break

        logger.info("Scheduler tick at %s — starting ingestion.", datetime.now(PARIS_TZ).isoformat())
        run_once()

    logger.info("Scheduler stopped cleanly.")

def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description="Eurostat TSV ingest (with optional daily scheduler).")
    parser.add_argument(
        "--daily",
        action="store_true",
        help="Run every day at 23:00 Europe/Paris.",
    )
    parser.add_argument(
        "--run-now",
        action="store_true",
        help="With --daily, run once immediately before scheduling.",
    )
    return parser.parse_args()


def main() -> None:
    """CLI entrypoint."""
    args = parse_args()
    if args.daily:
        run_daily_forever(run_now=args.run_now)
    else:
        run_once()


if __name__ == "__main__":
    main()
