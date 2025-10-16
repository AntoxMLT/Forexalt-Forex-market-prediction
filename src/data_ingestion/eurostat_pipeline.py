#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Eurostat raw ingestion (TSV only).

Overview
--------
- Downloads Eurostat datasets via the SDMX 2.1 TSV endpoint (compressed).
- Decompresses in-memory and writes **TSV only** into data/raw (no JSON sidecars).
- Idempotent: reruns overwrite the same <code>.tsv file.
- No transformations: this is a pure "bronze layer" ingestion.

Run
---
    # Exécuter une fois (comme aujourd'hui):
    poetry run python "src/ingest/eurostat_ingest.py"

    # Mode planifié interne (tous les jours à 23:00 Europe/Paris) :
    poetry run python "src/ingest/eurostat_ingest.py" --daily

    # Lancer tout de suite puis basculer en planification quotidienne :
    poetry run python "src/ingest/eurostat_ingest.py" --daily --run-now
"""

from __future__ import annotations

import argparse
import gzip
import logging
import shutil
import sys
import time
import signal
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo  # stdlib (Python 3.9+)

import requests
from requests import Response

# =============================================================================
# Config
# =============================================================================

# Project root = parent of "src"
PROJECT_ROOT: Path = Path(__file__).resolve().parents[2]
RAW_DIR: Path = PROJECT_ROOT / "data" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)

# Eurostat SDMX TSV endpoint (gzipped)
EUROSTAT_SDMX_TSV_URL: str = (
    "https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/{code}?format=TSV&compressed=true"
)

# Datasets to fetch (add/remove as needed)
DATASETS: List[str] = [
    "prc_hicp_manr",
    "tec00001",
    "teiis080",
    "teiis200",
    "teimf040",
    "teimf050",
    "tps00203",
]

# Networking
DEFAULT_TIMEOUT: int = 120
MAX_RETRIES: int = 3
RETRY_BACKOFF_SECONDS: float = 1.5

# Scheduling
PARIS_TZ = ZoneInfo("Europe/Paris")
DAILY_HOUR = 23
DAILY_MINUTE = 0
DAILY_SECOND = 0

# =============================================================================
# Logging
# =============================================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("eurostat_ingest")

# =============================================================================
# Types
# =============================================================================

@dataclass(frozen=True)
class TsvResult:
    """Result path for the written TSV file."""
    tsv_path: Path

# =============================================================================
# HTTP helpers
# =============================================================================

def _http_get(url: str, timeout: int = DEFAULT_TIMEOUT) -> Response:
    """HTTP GET with basic error handling and timeouts."""
    resp: Response = requests.get(url, stream=True, timeout=timeout)
    resp.raise_for_status()
    return resp

def _retrying_get(url: str) -> Response:
    """GET with simple retry/backoff."""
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

# =============================================================================
# Core
# =============================================================================

def fetch_eurostat_tsv(code: str) -> TsvResult:
    """
    Download <code> as gzipped TSV from Eurostat, decompress in memory,
    and write **TSV only** to data/raw/<code>.tsv.
    """
    url = EUROSTAT_SDMX_TSV_URL.format(code=code)
    out = RAW_DIR / f"{code}.tsv"

    logger.info("Downloading %s from %s", code, url)
    resp = _retrying_get(url)

    # Decompress gzip stream in-memory and write TSV
    with gzip.GzipFile(fileobj=resp.raw) as gz, open(out, "wb") as f_out:
        shutil.copyfileobj(gz, f_out)

    logger.info("Wrote %s", out)
    return TsvResult(tsv_path=out)

def run_once() -> None:
    """Fetch all configured Eurostat datasets to TSV files (TSV only)."""
    any_fail = False
    for code in DATASETS:
        try:
            fetch_eurostat_tsv(code)
        except Exception as e:
            any_fail = True
            logger.error("FAIL %s: %s", code, e)
    if any_fail:
        logger.warning("Ingestion finished with errors")
    else:
        logger.info("Ingestion finished successfully")

# =============================================================================
# Internal scheduler (no external deps)
# =============================================================================

_STOP = False

def _handle_stop(signum, frame):
    global _STOP
    logger.info("Received signal %s, stopping after current cycle...", signum)
    _STOP = True

def _next_run_time(now: datetime) -> datetime:
    """Return the next daily run datetime at 23:00 Europe/Paris (aware)."""
    assert now.tzinfo is not None
    candidate = now.replace(hour=DAILY_HOUR, minute=DAILY_MINUTE, second=DAILY_SECOND, microsecond=0)
    if now >= candidate:
        candidate = (candidate + timedelta(days=1)).replace(
            hour=DAILY_HOUR, minute=DAILY_MINUTE, second=DAILY_SECOND, microsecond=0
        )
    # `candidate` is already timezone-aware (same tz as `now`)
    return candidate

def run_daily_forever(run_now: bool = False) -> None:
    """
    Keep the process alive and run the ingestion every day at 23:00 Europe/Paris.
    Optionally run immediately once before scheduling.
    """
    # Attach signal handlers for graceful shutdown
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
        # Log a friendly ETA (minutes) and exact local timestamp
        logger.info("Next run scheduled at %s (in ~%.1f minutes)", nxt.isoformat(), sleep_sec / 60.0)

        # Sleep in small chunks so we can react to signals
        remaining = sleep_sec
        step = 5.0  # seconds
        while remaining > 0 and not _STOP:
            t = min(step, remaining)
            time.sleep(t)
            remaining -= t

        if _STOP:
            break

        logger.info("Scheduler tick: running ingestion at %s", datetime.now(PARIS_TZ).isoformat())
        run_once()

    logger.info("Scheduler stopped cleanly.")

# =============================================================================
# CLI
# =============================================================================

def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Eurostat TSV ingest (with optional daily scheduler).")
    p.add_argument(
        "--daily",
        action="store_true",
        help="Run as an internal scheduler that triggers every day at 23:00 Europe/Paris.",
    )
    p.add_argument(
        "--run-now",
        action="store_true",
        help="When used with --daily, run once immediately, then schedule daily runs.",
    )
    return p.parse_args()

def main() -> None:
    args = parse_args()
    if args.daily:
        run_daily_forever(run_now=args.run_now)
    else:
        run_once()

if __name__ == "__main__":
    main()
