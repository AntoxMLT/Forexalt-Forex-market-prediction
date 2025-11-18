"""
Merge and normalize FRED raw CSV datasets into a single wide daily table.

This module:
- Reads individual FRED series from the raw data directory.
- Expands annual, quarterly, monthly, weekly series to daily frequency.
- Fills weekend gaps for daily-like series when appropriate.
- Merges all series side-by-side into a single CSV.

Configuration defaults come from:
    - forexalt.config.paths
    - forexalt.config.constants

Command-line and environment variables can override:
    - raw directory
    - output path
    - list of files to merge
"""

from __future__ import annotations

import argparse
import logging
import os
from functools import reduce
from pathlib import Path
from typing import List

import pandas as pd

from forexalt.config.paths import DATA_RAW, DATA_PROCESSED
from forexalt.config.constants import (
    FRED_MERGE_OUT_NAME,
    FRED_MERGE_MIN_DATE,
    FRED_MERGE_FILES,
    ENV_FRED_MERGE_RAW_DIR,
    ENV_FRED_MERGE_OUT,
    ENV_FRED_MERGE_FILES,
)

logger = logging.getLogger("fred_merge")

# -------------------------------------------------------------------
# Module-level defaults (overridable by CLI / env)
# -------------------------------------------------------------------
RAW_DIR: Path = DATA_RAW
OUT_PATH: Path = DATA_PROCESSED / FRED_MERGE_OUT_NAME
OUT_PATH.parent.mkdir(parents=True, exist_ok=True)

FILES: List[str] = list(FRED_MERGE_FILES)


# -------------------------------------------------------------------
# Helpers
# -------------------------------------------------------------------
def col_name_from(filename: str) -> str:
    """
    Return a cleaned column name derived from a FRED filename.

    Examples
    --------
    "fred_UNRATE.csv" -> "UNRATE"
    "UNRATE.csv"      -> "UNRATE"
    """
    stem = Path(filename).stem
    return stem.split("fred_", 1)[1] if "fred_" in stem else stem


def read_series(csv_name: str) -> pd.DataFrame:
    """
    Read and normalize a FRED CSV file into a daily time series.

    This function:
    - reads a two-column CSV (date, value),
    - parses the date,
    - infers the frequency (annual, monthly, weekly, daily),
    - expands non-daily observations to daily frequency by replication,
    - fills weekend gaps when appropriate.

    Parameters
    ----------
    csv_name :
        Filename of the FRED CSV to read (relative to RAW_DIR).

    Returns
    -------
    pandas.DataFrame
        DataFrame with columns ["date", <series_name>].
        If the file does not exist or contains no valid data,
        returns an empty DataFrame with appropriate columns.
    """
    path = RAW_DIR / csv_name
    col = col_name_from(csv_name)

    if not path.exists():
        logger.warning("Missing file (skipped): %s", csv_name)
        return pd.DataFrame(columns=["date", col])

    df = pd.read_csv(path, usecols=[0, 1], header=0, names=["date", "value"])
    df["date"] = df["date"].astype(str)
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    df = df.dropna(subset=["date"])

    if df.empty:
        return pd.DataFrame(columns=["date", col])

    # Split by date string length to detect granularity
    daily_like = df[df["date"].str.len() == 10].copy()
    monthly = df[df["date"].str.len() == 7].copy()
    annual = df[df["date"].str.len() == 4].copy()

    expanded_parts: list[pd.DataFrame] = []

    # ----- Daily-like block (can encode several frequencies) -----
    if not daily_like.empty:
        daily_like["date"] = pd.to_datetime(daily_like["date"], errors="coerce")
        daily_like = daily_like.dropna(subset=["date"]).sort_values("date")

        gaps = daily_like["date"].diff().dt.days.dropna()
        median_gap = gaps.median() if not gaps.empty else None

        all_day_is_first = (daily_like["date"].dt.day == 1).all()
        all_jan1 = (
            (daily_like["date"].dt.month == 1)
            & (daily_like["date"].dt.day == 1)
        ).all()

        # Monthly encoded as one value on the first of each month
        is_monthly_encoded = (
            all_day_is_first
            and median_gap is not None
            and 28 <= median_gap <= 31
        )

        # Annual encoded as one value on 1 January each year
        is_annual_encoded = (
            all_jan1
            and median_gap is not None
            and median_gap >= 360
        )

        if is_monthly_encoded:
            expanded_m = []
            for d, v in zip(daily_like["date"], daily_like["value"], strict=False):
                start = d.replace(day=1)
                end = start + pd.offsets.MonthEnd(0)
                days = pd.date_range(start, end, freq="D")
                expanded_m.append(pd.DataFrame({"date": days, "value": v}))
            expanded_parts.append(
                pd.concat(expanded_m, ignore_index=True)
                if expanded_m
                else pd.DataFrame(columns=["date", "value"])
            )

        elif is_annual_encoded:
            expanded_y = []
            for d, v in zip(daily_like["date"], daily_like["value"], strict=False):
                start = d.replace(month=1, day=1)
                end = d.replace(month=12, day=31)
                days = pd.date_range(start, end, freq="D")
                expanded_y.append(pd.DataFrame({"date": days, "value": v}))
            expanded_parts.append(
                pd.concat(expanded_y, ignore_index=True)
                if expanded_y
                else pd.DataFrame(columns=["date", "value"])
            )

        else:
            same_weekday = daily_like["date"].dt.dayofweek.nunique() == 1
            is_weekly = (
                same_weekday
                and median_gap is not None
                and 5 <= median_gap <= 9
            )

            if is_weekly:
                weekly_expanded = []
                for d, v in zip(daily_like["date"], daily_like["value"], strict=False):
                    week_start = d - pd.to_timedelta(d.weekday(), unit="D")
                    week_end = week_start + pd.Timedelta(days=6)
                    rng = pd.date_range(week_start, week_end, freq="D")
                    weekly_expanded.append(
                        pd.DataFrame({"date": rng, "value": v})
                    )
                expanded_parts.append(
                    pd.concat(weekly_expanded, ignore_index=True)
                    if weekly_expanded
                    else pd.DataFrame(columns=["date", "value"])
                )
            else:
                # True daily series: fill only weekend gaps from previous values
                s = daily_like.set_index("date").sort_index()
                full = s.reindex(
                    pd.date_range(s.index.min(), s.index.max(), freq="D")
                )
                full.index.name = "date"

                is_weekend = full.index.weekday >= 5
                forward_filled = full.ffill()
                mask = is_weekend & full["value"].isna()
                full.loc[mask, "value"] = forward_filled.loc[mask, "value"]

                expanded_parts.append(full.reset_index())

    # ----- Monthly YYYY-MM -----
    if not monthly.empty:
        expanded_m = []
        for dm, v in zip(monthly["date"], monthly["value"], strict=False):
            start = pd.to_datetime(f"{dm}-01", errors="coerce")
            if pd.isna(start):
                continue
            days = pd.date_range(start, start + pd.offsets.MonthEnd(0), freq="D")
            expanded_m.append(pd.DataFrame({"date": days, "value": v}))
        expanded_parts.append(
            pd.concat(expanded_m, ignore_index=True)
            if expanded_m
            else pd.DataFrame(columns=["date", "value"])
        )

    # ----- Annual YYYY -----
    if not annual.empty:
        expanded_y = []
        for year, v in zip(annual["date"], annual["value"], strict=False):
            start = pd.to_datetime(f"{year}-01-01", errors="coerce")
            if pd.isna(start):
                continue
            end = pd.to_datetime(f"{year}-12-31", errors="coerce")
            days = pd.date_range(start, end, freq="D")
            expanded_y.append(pd.DataFrame({"date": days, "value": v}))
        expanded_parts.append(
            pd.concat(expanded_y, ignore_index=True)
            if expanded_y
            else pd.DataFrame(columns=["date", "value"])
        )

    if not expanded_parts:
        return pd.DataFrame(columns=["date", col])

    series = pd.concat(expanded_parts, ignore_index=True)
    series = (
        series.dropna(subset=["date"])
        .groupby("date", as_index=False, sort=True)
        .agg(value=("value", "last"))
        .rename(columns={"value": col})
    )
    return series


def merge_wide(files: list[str]) -> pd.DataFrame:
    """
    Merge multiple FRED series side-by-side using an outer join on 'date'.

    Parameters
    ----------
    files :
        List of FRED CSV filenames.

    Returns
    -------
    pandas.DataFrame
        Wide-format DataFrame (one column per series).

    Raises
    ------
    ValueError
        If no valid series could be loaded.
    """
    frames = [read_series(name) for name in files]
    frames = [f for f in frames if not f.empty]

    if not frames:
        raise ValueError("No valid series found. Check FRED_MERGE_FILES and RAW_DIR.")

    wide = reduce(
        lambda left, right: pd.merge(left, right, on="date", how="outer"),
        frames,
    )
    return wide.sort_values("date")


def save() -> None:
    """
    Merge configured FRED CSVs into a wide daily table and write the output CSV.
    """
    logger.info("Merging %d FRED files from %s", len(FILES), RAW_DIR)
    for idx, name in enumerate(FILES, start=1):
        logger.info("[%02d] %s", idx, name)

    wide = merge_wide(FILES)
    wide = wide[wide["date"] >= FRED_MERGE_MIN_DATE]

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    wide.to_csv(OUT_PATH, index=False)

    logger.info("FRED merged dataset written to %s", OUT_PATH)


# -------------------------------------------------------------------
# CLI and overrides
# -------------------------------------------------------------------
def _parse_args() -> argparse.Namespace:
    """
    Parse CLI arguments and environment variable overrides.

    Environment variables:
        - ENV_FRED_MERGE_RAW_DIR
        - ENV_FRED_MERGE_OUT
        - ENV_FRED_MERGE_FILES
    """
    parser = argparse.ArgumentParser(
        description="Merge FRED raw CSVs into a single daily wide table."
    )
    parser.add_argument(
        "--raw-dir",
        default=os.getenv(ENV_FRED_MERGE_RAW_DIR, ""),
        help="Override raw directory (default: DATA_RAW).",
    )
    parser.add_argument(
        "--out",
        default=os.getenv(ENV_FRED_MERGE_OUT, ""),
        help=(
            "Override output CSV path "
            "(default: DATA_PROCESSED / FRED_MERGE_OUT_NAME)."
        ),
    )
    parser.add_argument(
        "--files",
        nargs="*",
        default=[],
        help=(
            "Override list of files to merge (space-separated). "
            "If omitted, ENV_FRED_MERGE_FILES can be used as a "
            "comma-separated list."
        ),
    )
    return parser.parse_args()


def _apply_overrides() -> None:
    """
    Apply CLI and environment overrides to RAW_DIR, OUT_PATH, and FILES.
    """
    global RAW_DIR, OUT_PATH, FILES

    args = _parse_args()

    raw_dir = args.raw_dir.strip() or os.getenv(ENV_FRED_MERGE_RAW_DIR, "").strip()
    if raw_dir:
        RAW_DIR = Path(raw_dir).expanduser().resolve()
        logger.info("Override RAW_DIR → %s", RAW_DIR)

    out_path = args.out.strip() or os.getenv(ENV_FRED_MERGE_OUT, "").strip()
    if out_path:
        OUT_PATH = Path(out_path).expanduser().resolve()
        logger.info("Override OUT_PATH → %s", OUT_PATH)

    files_cli = args.files or []
    if not files_cli:
        env_files = os.getenv(ENV_FRED_MERGE_FILES, "").strip()
        if env_files:
            files_cli = [s.strip() for s in env_files.split(",") if s.strip()]
    if files_cli:
        FILES = files_cli
        logger.info("Override FILES → %d entries", len(FILES))


def main() -> None:
    """CLI entrypoint."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    _apply_overrides()
    save()


if __name__ == "__main__":
    main()
