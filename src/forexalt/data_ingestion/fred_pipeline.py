"""
Incremental FRED data ingestion pipeline.

Downloads macroeconomic time-series from the FRED API and stores them
incrementally as CSV files in the raw data folder.

This script relies entirely on configuration values from:
    - forexalt.config.paths
    - forexalt.config.constants
"""
import argparse
import csv
import logging
import sys
from collections.abc import Mapping, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, Mapping, Optional, Tuple, List
import os

import pandas as pd
import requests

from forexalt.config.paths import DATA_RAW
from forexalt.config.constants import (
    FRED_API_KEY,
    FRED_BASE_URL,
    FRED_SERIES,
    FRED_DEFAULT_START_DATE,
    FRED_HTTP_TIMEOUT,
)

from typing import Any, Dict, Iterable, Mapping, Optional, Tuple, List


logging.basicConfig( level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],)
logger = logging.getLogger("fred_pipeline")

def _running_in_gitlab_schedule() -> bool:
    """True si le pipeline a été déclenché par un Schedule GitLab."""
    return os.getenv("CI_PIPELINE_SOURCE") == "schedule"

def _env_or(default: str, *keys: str) -> str:
    """Retourne la première variable d'env non vide parmi keys, sinon default."""
    for k in keys:
        v = os.getenv(k)
        if v and v.strip():
            return v.strip()
    return default

@dataclass(frozen=True)
class SeriesFilePaths:
    """Paths for one series CSV."""
    csv: Path

def series_paths(logical_name: str, out_dir: Path = DATA_RAW) -> SeriesFilePaths:
    """Return the CSV path for a series."""
    return SeriesFilePaths(csv=out_dir / f"fred_{logical_name}.csv")


def fetch_series_payload(series_id: str, start: str = FRED_DEFAULT_START_DATE) -> Mapping[str, Any]:
    """Call FRED and return the JSON payload."""
    if not FRED_API_KEY or FRED_API_KEY.strip() == "":
        raise RuntimeError(
            "FRED API key is not configured. Set DEFAULT_FRED_API_KEY or export FRED_API_KEY.")
    params: Dict[str, str] = {"series_id": series_id,
        "api_key": FRED_API_KEY,
        "file_type": "json",
        "observation_start": start,}
    resp = requests.get(FRED_BASE_URL, params=params, timeout=FRED_HTTP_TIMEOUT)
    resp.raise_for_status()
    return resp.json()


def normalize_rows(payload: Mapping[str, Any]) -> List[Tuple[str, str]]:
    """Turn FRED observations into [(date, value_str)]."""
    rows: List[Tuple[str, str]] = []
    for obs in payload.get("observations", []):
        date_str: str = str(obs.get("date", ""))
        raw: Optional[str] = obs.get("value", "")
        value: str = "" if raw in (None, ".", "") else str(raw)
        rows.append((date_str, value))
    return rows


def _read_last_csv_date(path: Path) -> Optional[pd.Timestamp]:
    """Return the last date present in an existing CSV."""
    if not path.exists():
        return None
    try:
        df = pd.read_csv(path, usecols=[0], parse_dates=[0])
        if df.empty:
            return None
        return pd.to_datetime(df.iloc[-1, 0])
    except Exception:
        return None


def write_csv_incremental(logical_name: str,
    rows: List[Tuple[str, str]],
    out_dir: Path = DATA_RAW,) -> Tuple[Path, int]:
    """Create or append only new dates to the series CSV.
    Returns (csv_path, added_rows_count).
    """
    paths = series_paths(logical_name, out_dir=out_dir)
    csv_path = paths.csv
    csv_path.parent.mkdir(parents=True, exist_ok=True)

    if not csv_path.exists():
        with csv_path.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["date", logical_name])
            w.writerows(rows)
        return csv_path, len(rows)

    last = _read_last_csv_date(csv_path)
    if last is None:
        with csv_path.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["date", logical_name])
            w.writerows(rows)
        return csv_path, len(rows)

    new_rows: List[Tuple[str, str]] = []
    for d, v in rows:
        try:
            ts = pd.to_datetime(d)
        except (ValueError, TypeError) as exc:
            logger.debug("Skip invalid date %r: %s", d, exc)
            continue
        if ts > last:
            new_rows.append((d, v))
    if not new_rows:
        return csv_path, 0
    with csv_path.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerows(new_rows)
    return csv_path, len(new_rows)


def collect_all(series: Mapping[str, str] = FRED_SERIES,
    start: str = FRED_DEFAULT_START_DATE,
    out_dir: Path = DATA_RAW,) -> None:
    """Fetch each configured series and upsert its CSV."""
    any_fail = False

    try:
        key = os.getenv("FRED_API_KEY")
        if key:
            masked = f"{key[:4]}{'*' * (len(key) - 8)}{key[-4:]}" if len(key) > 8 else "*" * len(key)
            logger.info("FRED_API_KEY present (masked): %s", masked)
        else:
            logger.warning("FRED_API_KEY not set – some FRED requests may be skipped.")
    except Exception as exc:
        logger.debug("Unable to log masked API key: %s", exc)

    for logical_name, series_id in series.items():
        try:
            payload = fetch_series_payload(series_id, start=start)
            rows = normalize_rows(payload)
            path, added = write_csv_incremental(logical_name, rows, out_dir=out_dir)
            logger.info("OK %s (%s) — %s (+%d rows)", logical_name, series_id, path, added)
        except Exception as exc:
            any_fail = True
            logger.error("FAIL %s (%s): %s", logical_name, series_id, exc)

    if any_fail:
        logger.warning("Collection finished with errors.")
    else:
        logger.info("Collection finished successfully.")


def parse_args() -> argparse.Namespace:
    """CLI arguments (one-shot only; pas de scheduler local)."""
    parser = argparse.ArgumentParser(
        description="FRED pipeline (CSV-only, incremental) — GitLab CI Schedules one-shot run."
    )
    parser.add_argument(
        "--start",
        default=FRED_DEFAULT_START_DATE,
        help="Start date (YYYY-MM-DD).",
    )
    parser.add_argument(
        "--out",
        default=str(DATA_RAW),
        help=f"Output directory for CSVs. Default: {DATA_RAW}",
    )
    parser.add_argument(
        "--series",
        nargs="*",
        default=[],
        help="Subset of logical series to collect (default: all).",
    )
    return parser.parse_args()


def _select_series(all_series: Mapping[str, str], wanted: Iterable[str]) -> Dict[str, str]:
    """Filter series by logical names, ignore unknown ones."""
    wanted_list = list(wanted)
    if not wanted_list:
        return dict(all_series)
    missing = [name for name in wanted_list if name not in all_series]
    if missing:
        logger.warning("Unknown series ignored: %s", ", ".join(missing))
    return {k: v for k, v in all_series.items() if k in wanted_list}


def main() -> None:
    """Entrypoint — always a single run. GitLab CI handles the schedule."""
    args = parse_args()
    out_dir = Path(args.out).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    if _running_in_gitlab_schedule():
        logger.info(
            "Detected GitLab scheduled pipeline (branch=%s, id=%s).",
            os.getenv("CI_COMMIT_BRANCH", "?"),
            os.getenv("CI_PIPELINE_ID", "?"),
        )
        if not args.series:
            env_series = _env_or("", "FRED_SERIES")
            if env_series:
                args.series = [s.strip() for s in env_series.split(",") if s.strip()]
        if args.start == FRED_DEFAULT_START_DATE:
            args.start = _env_or(args.start, "FRED_START_DATE")
        if str(out_dir) == str(DATA_RAW):
            out_dir = Path(_env_or(str(out_dir), "FRED_OUT_DIR")).expanduser().resolve()
            out_dir.mkdir(parents=True, exist_ok=True)

    selected = _select_series(FRED_SERIES, args.series)
    logger.info("Starting one-shot collection (start=%s, out=%s).", args.start, out_dir)
    collect_all(series=selected, start=args.start, out_dir=out_dir)

if __name__ == "__main__":
    main()
