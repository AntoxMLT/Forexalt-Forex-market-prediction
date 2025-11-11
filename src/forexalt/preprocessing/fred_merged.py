# ============================================================
# Merge and process FRED (Federal Reserve) raw CSV datasets
# into a single wide-format daily table for the ForeXalt project.
# Expands monthly, quarterly, and annual series to daily frequency.
# ============================================================

from __future__ import annotations

import argparse
import logging
import os
from functools import reduce
from pathlib import Path

import pandas as pd

BASE: Path = Path(__file__).resolve().parents[2]
RAW_DIR: Path = BASE / "data" / "raw"
OUT_PATH: Path = BASE / "data" / "processed" / "fred_merged.csv"
OUT_PATH.parent.mkdir(parents=True, exist_ok=True)

FILES: list[str] = [
    "fred_UNRATE.csv",
    "fred_USSLIND.csv",
    "fred_VIXCLS.csv",
    "fred_TOTBKCR.csv",
    "fred_T10Y3M.csv",
    "fred_T10Y2Y.csv",
    "fred_SP500.csv",
    "fred_RSAFS.csv",
    "fred_PCOPPUSDM.csv",
    "fred_PCEPILFE.csv",
    "fred_PCEPI.csv",
    "fred_PAYEMS.csv",
    "fred_M2SL.csv",
    "fred_JTSJOL.csv",
    "fred_INDPRO.csv",
    "fred_ICSA.csv",
    "fred_GDPC1.csv",
    "fred_GDP.csv",
    "fred_FEDFUNDS.csv",
    "fred_DTWEXBGS.csv",
    "fred_DTWEXAFEGS.csv",
    "fred_DGS10.csv",
    "fred_DGS5.csv",
    "fred_DGS2.csv",
    "fred_DGS1.csv",
    "fred_DFF.csv",
    "fred_DEXUSUK.csv",
    "fred_DEXUSEU.csv",
    "fred_DEXJPUS.csv",
    "fred_DCOILWTICO.csv",
    "fred_DCOILBRENTEU.csv",
    "fred_CPILFESL.csv",
    "fred_CPIAUCSL.csv",
]


def col_name_from(filename: str) -> str:
    """Return the cleaned column name derived from a FRED filename.

    Args:
        filename (str): CSV filename (e.g. 'fred_UNRATE.csv').

    Returns:
        str: Series name (e.g. 'UNRATE').
    """
    stem = Path(filename).stem
    return stem.split("fred_", 1)[1] if "fred_" in stem else stem


def read_series(csv_name: str) -> pd.DataFrame:
    """Read and normalize a FRED CSV file into a daily time series.

    Handles different time granularities (daily, weekly, monthly, annual)
    and expands non-daily series to daily frequency by replication.

    Args:
        csv_name (str): Filename of the FRED CSV to read.

    Returns:
        pd.DataFrame: DataFrame with columns ['date', <series_name>].
    """
    path = RAW_DIR / csv_name
    if not path.exists():
        logging.warning("Missing file (skipped): %s", csv_name)
        return pd.DataFrame(columns=["date", col_name_from(csv_name)])
    df = pd.read_csv(path, usecols=[0, 1], header=0, names=["date", "value"])
    df["date"] = df["date"].astype(str)
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    df = df.dropna(subset=["date"])

    col = col_name_from(csv_name)

    daily_like = df[df["date"].str.len() == 10].copy()
    monthly = df[df["date"].str.len() == 7].copy()
    annual = df[df["date"].str.len() == 4].copy()

    expanded_parts: list[pd.DataFrame] = []

    if not daily_like.empty:
        daily_like["date"] = pd.to_datetime(daily_like["date"], errors="coerce")
        daily_like = daily_like.dropna(subset=["date"]).sort_values("date")
        gaps = daily_like["date"].diff().dt.days.dropna()
        median_gap = gaps.median() if not gaps.empty else None
        all_day_is_first = (daily_like["date"].dt.day == 1).all()
        is_monthly_encoded = all_day_is_first and median_gap is not None and 28 <= median_gap <= 31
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
        else:
            all_jan1 = ((daily_like["date"].dt.month == 1) & (daily_like["date"].dt.day == 1)).all()
            is_annual_encoded = all_jan1 and median_gap is not None and median_gap >= 360
            if is_annual_encoded:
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
                is_weekly = same_weekday and median_gap is not None and 5 <= median_gap <= 9
                if is_weekly:
                    weekly_expanded = []
                    for d, v in zip(daily_like["date"], daily_like["value"], strict=False):
                        week_start = d - pd.to_timedelta(d.weekday(), unit="D")
                        week_end = week_start + pd.Timedelta(days=6)
                        rng = pd.date_range(week_start, week_end, freq="D")
                        weekly_expanded.append(pd.DataFrame({"date": rng, "value": v}))
                    expanded_parts.append(
                        pd.concat(weekly_expanded, ignore_index=True)
                        if weekly_expanded
                        else pd.DataFrame(columns=["date", "value"])
                    )
                else:
                    s = daily_like.set_index("date").sort_index()
                    full = s.reindex(pd.date_range(s.index.min(), s.index.max(), freq="D"))
                    full.index.name = "date"
                    is_weekend = full.index.weekday >= 5
                    ff = full.ffill()
                    mask = is_weekend & full["value"].isna()
                    full.loc[mask, "value"] = ff.loc[mask, "value"]
                    expanded_parts.append(full.reset_index())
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
    if not annual.empty:
        expanded_y = []
        for y, v in zip(annual["date"], annual["value"], strict=False):
            start = pd.to_datetime(f"{y}-01-01", errors="coerce")
            if pd.isna(start):
                continue
            end = pd.to_datetime(f"{y}-12-31", errors="coerce")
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
    """Merge multiple FRED series side-by-side using an outer join on 'date'.

    Args:
        files (List[str]): List of FRED CSV filenames.

    Returns:
        pd.DataFrame: Wide-format DataFrame (one column per series).
    """
    frames = [read_series(name) for name in files]
    frames = [f for f in frames if not f.empty]
    if not frames:
        raise ValueError("No valid series found. Check FILES and data/raw.")
    wide = reduce(lambda left, right: pd.merge(left, right, on="date", how="outer"), frames)
    return wide.sort_values("date")


def save() -> None:
    """Merge listed CSVs into a wide daily table and write the output CSV."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    logging.info("Merging %d files from %s", len(FILES), RAW_DIR)
    for i, name in enumerate(FILES, start=1):
        logging.info("[%02d] %s", i, name)

    wide = merge_wide(FILES)
    wide = wide[wide["date"] >= "2015-01-01"]
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    wide.to_csv(OUT_PATH, index=False)
    logging.info("Wrote: %s", OUT_PATH)


def _parse_args() -> argparse.Namespace:
    """Parse CLI arguments and environment variable overrides."""
    p = argparse.ArgumentParser(description="FRED merge (schedule-friendly).")
    p.add_argument(
        "--raw-dir", default=os.getenv("FRED_MERGE_RAW_DIR", ""), help="Override RAW_DIR"
    )
    p.add_argument("--out", default=os.getenv("FRED_MERGE_OUT", ""), help="Override OUT_PATH")
    p.add_argument(
        "--files",
        nargs="*",
        default=[],
        help="Override FILES list (space-separated); otherwise use FRED_MERGE_FILES env (comma-separated).",
    )
    return p.parse_args()


def _apply_overrides() -> None:
    """Apply CLI or environment overrides to paths and file list."""
    global RAW_DIR, OUT_PATH, FILES
    args = _parse_args()

    raw_dir = args.raw_dir.strip() or os.getenv("FRED_MERGE_RAW_DIR", "").strip()
    if raw_dir:
        RAW_DIR = Path(raw_dir).expanduser().resolve()

    out_path = args.out.strip() or os.getenv("FRED_MERGE_OUT", "").strip()
    if out_path:
        OUT_PATH = Path(out_path).expanduser().resolve()

    files_cli = args.files or []
    if not files_cli:
        env_files = os.getenv("FRED_MERGE_FILES", "").strip()
        if env_files:
            files_cli = [s.strip() for s in env_files.split(",") if s.strip()]
    if files_cli:
        FILES = files_cli


def main() -> None:
    _apply_overrides()
    save()


if __name__ == "__main__":
    main()
