# ============================================================
# Download and update macroeconomic datasets from the FRED API
# and store them incrementally in the raw data folder
# for the ForeXalt project.
# ============================================================

from __future__ import annotations

import argparse
import csv
import logging
import os
import sys
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd
import requests

# -------------------- Default Configuration --------------------
DEFAULT_FRED_API_KEY: str = "c81fda5ad6e456e7f9a0de1cef1f4bd0"

PROJECT_ROOT: Path = Path(__file__).resolve().parents[2]
RAW_DIR: Path = PROJECT_ROOT / "data" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)

FRED_API_KEY: str = os.getenv("FRED_API_KEY", DEFAULT_FRED_API_KEY)
FRED_BASE_URL: str = "https://api.stlouisfed.org/fred/series/observations"

DEFAULT_START_DATE: str = "2015-01-01"
HTTP_TIMEOUT_SECONDS: int = 60

SERIES: dict[str, str] = {  # Interest rates (policy & curve)
    "FEDFUNDS": "FEDFUNDS",
    "DFF": "DFF",
    "DGS1": "DGS1",
    "DGS2": "DGS2",
    "DGS5": "DGS5",
    "DGS10": "DGS10",
    "T10Y2Y": "T10Y2Y",
    "T10Y3M": "T10Y3M",
    # Inflation
    "CPIAUCSL": "CPIAUCSL",
    "CPILFESL": "CPILFESL",
    "PCEPI": "PCEPI",
    "PCEPILFE": "PCEPILFE",
    # Growth & activity
    "GDPC1": "GDPC1",
    "GDP": "GDP",
    "INDPRO": "INDPRO",
    "RSAFS": "RSAFS",
    # Labor market
    "UNRATE": "UNRATE",
    "PAYEMS": "PAYEMS",
    "ICSA": "ICSA",
    "JTSJOL": "JTSJOL",
    # Money & credit
    "M2SL": "M2SL",
    "TOTBKCR": "TOTBKCR",
    "USSLIND": "USSLIND",
    # Markets & sentiment
    "SP500": "SP500",
    "VIXCLS": "VIXCLS",
    # Commodities / ToT proxies
    "DCOILWTICO": "DCOILWTICO",
    "DCOILBRENTEU": "DCOILBRENTEU",
    "PCOPPUSDM": "PCOPPUSDM",
    # Dollar indexes & FX
    "DTWEXBGS": "DTWEXBGS",
    "DTWEXAFEGS": "DTWEXAFEGS",
    "DEXUSEU": "DEXUSEU",
    "DEXUSUK": "DEXUSUK",
    "DEXJPUS": "DEXJPUS",
}

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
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


def series_paths(logical_name: str, out_dir: Path = RAW_DIR) -> SeriesFilePaths:
    """Return the CSV path for a series."""
    return SeriesFilePaths(csv=out_dir / f"fred_{logical_name}.csv")


def fetch_series_payload(series_id: str, start: str = DEFAULT_START_DATE) -> Mapping[str, Any]:
    """Call FRED and return the JSON payload."""
    if not FRED_API_KEY or FRED_API_KEY.strip() == "":
        raise RuntimeError(
            "FRED API key is not configured. Set DEFAULT_FRED_API_KEY or export FRED_API_KEY."
        )
    params: dict[str, str] = {
        "series_id": series_id,
        "api_key": FRED_API_KEY,
        "file_type": "json",
        "observation_start": start,
    }
    resp = requests.get(FRED_BASE_URL, params=params, timeout=HTTP_TIMEOUT_SECONDS)
    resp.raise_for_status()
    return resp.json()


def normalize_rows(payload: Mapping[str, Any]) -> list[tuple[str, str]]:
    """Turn FRED observations into [(date, value_str)]."""
    rows: list[tuple[str, str]] = []
    for obs in payload.get("observations", []):
        date_str: str = str(obs.get("date", ""))
        raw: str | None = obs.get("value", "")
        value: str = "" if raw in (None, ".", "") else str(raw)
        rows.append((date_str, value))
    return rows


def _read_last_csv_date(path: Path) -> pd.Timestamp | None:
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


def write_csv_incremental(
    logical_name: str,
    rows: list[tuple[str, str]],
    out_dir: Path = RAW_DIR,
) -> tuple[Path, int]:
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

    new_rows: list[tuple[str, str]] = []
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


def _maybe_fill_weekends_daily(csv_path: Path, logical_name: str) -> None:
    """
    If the series is daily (not ~1-3 days and several weekdays),
    add lines for Saturday/Sunday by copying the value from Friday.
    Do not touch the missing working days.
    """
    if not csv_path.exists():
        return

    try:
        df = pd.read_csv(csv_path, usecols=[0, 1], header=0, names=["date", logical_name])
    except Exception:
        return

    daily_mask = df["date"].astype(str).str.len() == 10
    df_daily = df[daily_mask].copy()
    if df_daily.empty:
        return

    df_daily["date"] = pd.to_datetime(df_daily["date"], errors="coerce")
    df_daily = df_daily.dropna(subset=["date"]).sort_values("date")
    if df_daily.empty:
        return

    gaps = df_daily["date"].diff().dt.days.dropna()
    median_gap = gaps.median() if not gaps.empty else None
    multi_weekdays = df_daily["date"].dt.dayofweek.nunique() > 1
    is_daily = median_gap is not None and median_gap <= 3 and multi_weekdays
    if not is_daily:
        return

    s = df_daily.set_index("date").sort_index()
    s[logical_name] = pd.to_numeric(s[logical_name], errors="coerce")

    full_idx = pd.date_range(s.index.min(), s.index.max(), freq="D")
    full = s.reindex(full_idx)
    ff = full.ffill()

    weekend_idx = full_idx[full_idx.weekday >= 5]
    weekend_df = ff.loc[weekend_idx, [logical_name]].reset_index().rename(columns={"index": "date"})
    original_dates = set(df_daily["date"].dt.date.tolist())
    weekend_df = weekend_df[~weekend_df["date"].dt.date.isin(original_dates)]

    if weekend_df.empty:
        return

    out = pd.concat(
        [df_daily[["date", logical_name]], weekend_df[["date", logical_name]]],
        ignore_index=True,
    ).sort_values("date")

    out["date"] = out["date"].dt.strftime("%Y-%m-%d")
    out.to_csv(csv_path, index=False)


def collect_all(
    series: Mapping[str, str] = SERIES,
    start: str = DEFAULT_START_DATE,
    out_dir: Path = RAW_DIR,
) -> None:
    """Fetch each configured series and upsert its CSV."""
    any_fail = False

    try:
        key = os.getenv("FRED_API_KEY")
        if key:
            masked = (
                f"{key[:4]}{'*' * (len(key) - 8)}{key[-4:]}" if len(key) > 8 else "*" * len(key)
            )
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
            if logical_name not in ["DEXUSEU"]:
                _maybe_fill_weekends_daily(path, logical_name)
            else:
                logger.info(f"Skipping weekend fill for {logical_name}")
            logger.info("OK %s (%s) — %s (+%d rows)", logical_name, series_id, path, added)
        except Exception as exc:
            any_fail = True
            logger.error("FAIL %s (%s): %s", logical_name, series_id, exc)

    if any_fail:
        logger.warning("Collection finished with errors.")
    else:
        logger.info("Collection finished successfully.")


# -------------------- CLI --------------------
def parse_args() -> argparse.Namespace:
    """CLI arguments (one-shot only; pas de scheduler local)."""
    parser = argparse.ArgumentParser(
        description="FRED pipeline (CSV-only, incremental) — GitLab CI Schedules one-shot run."
    )
    parser.add_argument(
        "--start",
        default=DEFAULT_START_DATE,
        help="Start date (YYYY-MM-DD).",
    )
    parser.add_argument(
        "--out",
        default=str(RAW_DIR),
        help=f"Output directory for CSVs. Default: {RAW_DIR}",
    )
    parser.add_argument(
        "--series",
        nargs="*",
        default=[],
        help="Subset of logical series to collect (default: all).",
    )
    return parser.parse_args()


def _select_series(all_series: Mapping[str, str], wanted: Iterable[str]) -> dict[str, str]:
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

    # Overrides pratiques en CI via variables d'env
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
        if args.start == DEFAULT_START_DATE:
            args.start = _env_or(args.start, "FRED_START_DATE")
        if str(out_dir) == str(RAW_DIR):
            out_dir = Path(_env_or(str(out_dir), "FRED_OUT_DIR")).expanduser().resolve()
            out_dir.mkdir(parents=True, exist_ok=True)

    selected = _select_series(SERIES, args.series)

    # Run unique
    logger.info("Starting one-shot collection (start=%s, out=%s).", args.start, out_dir)
    collect_all(series=selected, start=args.start, out_dir=out_dir)


if __name__ == "__main__":
    main()
