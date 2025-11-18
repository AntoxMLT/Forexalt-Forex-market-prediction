# -------------------------------------------------------------
# Merge and process Eurostat raw TSV datasets into a single
# wide-format CSV for the ForeXalt project.
# Handles geo filtering, date normalization, and value cleaning.
# -------------------------------------------------------------

import argparse
import logging
import os
import re
from functools import reduce
from pathlib import Path
from typing import Optional

import pandas as pd

from forexalt.config.paths import DATA_RAW, DATA_PROCESSED
from forexalt.config.constants import (
    EUROSTAT_MERGE_DEFAULT_FILES,
    EUROSTAT_MERGE_OUT_NAME,
    EUROSTAT_MERGE_PREFERRED_GEOS,
    ENV_EUROSTAT_RAW_DIR,
    ENV_EUROSTAT_OUT,
    ENV_EUROSTAT_FILES,
)

logger = logging.getLogger("eurostat_merge")

# Module-level defaults (mutable by CLI/env overrides)

RAW_DIR: Path = DATA_RAW
OUT_PATH: Path = DATA_PROCESSED / EUROSTAT_MERGE_OUT_NAME
FILES: list[str] = list(EUROSTAT_MERGE_DEFAULT_FILES)


# Helpers

def col_name_from(path: str) -> str:
    """Return the base column name extracted from a TSV filename."""
    fname = path.replace("\\", "/").split("/")[-1]
    if "." in fname:
        fname = fname.rsplit(".", 1)[0]
    return fname


def parse_date_label(label: str) -> Optional[str]:
    """Normalize Eurostat date labels to ISO formats (YYYY, YYYY-MM, YYYY-MM-DD)."""
    s = label.strip()

    # Already ISO-like
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        return s
    if re.fullmatch(r"\d{4}-\d{2}", s):
        return s

    # YYYY + "Mxx"
    if re.fullmatch(r"\d{4}M\d{2}", s):
        return f"{s[:4]}-{s[-2:]}"

    # Quarterly YYYYQn → month start
    if re.fullmatch(r"\d{4}Q[1-4]", s):
        q = int(s[-1])
        month = {1: "01", 2: "04", 3: "07", 4: "10"}[q]
        return f"{s[:4]}-{month}"

    # YYYY
    if re.fullmatch(r"\d{4}", s):
        return s

    return None


def clean_value(raw: str) -> Optional[float]:
    """Convert Eurostat raw values to floats, ignoring ':' placeholders."""
    if raw is None:
        return None
    s = str(raw).strip()
    if s == ":" or s == "":
        return None

    token = s.split()[0].replace(",", ".")  # remove flags like "p", "e", etc.
    return pd.to_numeric(token, errors="coerce")


def select_geo_row(df: pd.DataFrame, time_cols: list[str]) -> Optional[pd.Series]:
    """Return a single row matching preferred geos, or best non-empty row."""
    key_col = df.columns[0]

    # Extract GEO (Eurostat puts geo as the last comma-separated field)
    def extract_geo(cell: str) -> str:
        parts = str(cell).split(",")
        return parts[-1].strip()

    df["_geo"] = df[key_col].map(extract_geo)

    # Try preferred geos
    for g in EUROSTAT_MERGE_PREFERRED_GEOS:
        hit = df[df["_geo"] == g]
        if not hit.empty:
            return hit.iloc[0]

    # Fallback: row with most non-missing values
    def count_valid(row):
        return sum(1 for c in time_cols if str(row[c]).strip() not in {":", ""})

    df["_count"] = df.apply(count_valid, axis=1)
    if df["_count"].max() == 0:
        return None

    return df.sort_values("_count", ascending=False).iloc[0]


# Core reading logic

def read_series_tsv(tsv_name: str) -> pd.DataFrame:
    """Load and normalize a Eurostat TSV file into a daily time series."""
    path = RAW_DIR / tsv_name
    col = col_name_from(tsv_name)

    if not path.exists():
        logger.warning("Missing file (skipped): %s", tsv_name)
        return pd.DataFrame(columns=["date", col])

    df = pd.read_csv(path, sep="\t", dtype=str)
    df.columns = [c.strip() for c in df.columns]

    if df.empty or df.shape[1] < 2:
        logger.warning("Malformed TSV (skipped): %s", tsv_name)
        return pd.DataFrame(columns=["date", col])

    key_col = df.columns[0]

    # Identify columns containing time labels
    time_cols = [
        c
        for c in df.columns[1:]
        if re.fullmatch(r"\d{4}(-\d{2}(-\d{2})?|Q[1-4]|M\d{2})", c)
        or re.fullmatch(r"\d{4}", c)
    ]

    if not time_cols:
        logger.warning("No time-like columns in %s", tsv_name)
        return pd.DataFrame(columns=["date", col])

    # Pick geographic row
    selected = select_geo_row(df, time_cols)
    if selected is None:
        logger.warning("No valid geography data in %s", tsv_name)
        return pd.DataFrame(columns=["date", col])

    # Build tidy table
    tmp = pd.DataFrame({"label": time_cols})
    tmp["raw"] = [selected.get(c) for c in time_cols]
    tmp["date"] = tmp["label"].map(parse_date_label)
    tmp["value"] = tmp["raw"].map(clean_value)
    tmp = tmp.dropna(subset=["date"])

    # Expand to daily
    expanded = []

    # Daily values
    daily_mask = tmp["date"].str.fullmatch(r"\d{4}-\d{2}-\d{2}")
    daily = tmp[daily_mask].copy()
    if not daily.empty:
        daily["date"] = pd.to_datetime(daily["date"])
        expanded.append(daily[["date", "value"]])

    # Monthly values
    monthly_mask = tmp["date"].str.fullmatch(r"\d{4}-\d{2}")
    for _, row in tmp[monthly_mask].iterrows():
        start = pd.to_datetime(f"{row['date']}-01", errors="coerce")
        if pd.isna(start):
            continue
        end = start + pd.offsets.MonthEnd(0)
        rng = pd.date_range(start, end, freq="D")
        expanded.append(pd.DataFrame({"date": rng, "value": row["value"]}))

    # Yearly values
    yearly_mask = tmp["date"].str.fullmatch(r"\d{4}")
    for _, row in tmp[yearly_mask].iterrows():
        y = row["date"]
        start = pd.to_datetime(f"{y}-01-01")
        end = pd.to_datetime(f"{y}-12-31")
        rng = pd.date_range(start, end, freq="D")
        expanded.append(pd.DataFrame({"date": rng, "value": row["value"]}))

    if not expanded:
        return pd.DataFrame(columns=["date", col])

    series = pd.concat(expanded, ignore_index=True)
    series = (
        series.dropna(subset=["date"])
        .groupby("date", as_index=False)
        .agg(value=("value", "last"))
        .rename(columns={"value": col})
    )
    return series


# Merge and save

def merge_wide(files: list[str]) -> pd.DataFrame:
    """Merge multiple Eurostat series via outer join on 'date'."""
    frames = [read_series_tsv(f) for f in files]
    frames = [f for f in frames if not f.empty]
    if not frames:
        raise ValueError("No valid Eurostat series found.")
    wide = reduce(lambda l, r: pd.merge(l, r, on="date", how="outer"), frames)
    return wide.sort_values("date")


def save() -> None:
    """Merge all Eurostat series and write the final CSV."""
    logger.info("Merging %d Eurostat files from %s", len(FILES), RAW_DIR)
    for idx, name in enumerate(FILES, start=1):
        logger.info("[%02d] %s", idx, name)

    wide = merge_wide(FILES)

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    wide.to_csv(OUT_PATH, index=False, encoding="utf-8")

    logger.info("Eurostat merged dataset written to %s", OUT_PATH)


# CLI override logic

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Eurostat merge pipeline.")
    parser.add_argument("--raw-dir", default=os.getenv(ENV_EUROSTAT_RAW_DIR, ""))
    parser.add_argument("--out", default=os.getenv(ENV_EUROSTAT_OUT, ""))
    parser.add_argument("--files", nargs="*", default=[])
    return parser.parse_args()


def apply_overrides() -> None:
    global RAW_DIR, OUT_PATH, FILES
    args = parse_args()

    raw_dir = args.raw_dir.strip() or os.getenv(ENV_EUROSTAT_RAW_DIR, "").strip()
    if raw_dir:
        RAW_DIR = Path(raw_dir).expanduser().resolve()
        logger.info("Override RAW_DIR → %s", RAW_DIR)

    out_path = args.out.strip() or os.getenv(ENV_EUROSTAT_OUT, "").strip()
    if out_path:
        OUT_PATH = Path(out_path).expanduser().resolve()
        logger.info("Override OUT_PATH → %s", OUT_PATH)

    file_list = args.files or []
    if not file_list:
        env_files = os.getenv(ENV_EUROSTAT_FILES, "").strip()
        if env_files:
            file_list = [f.strip() for f in env_files.split(",") if f.strip()]
    if file_list:
        FILES = file_list
        logger.info("Override FILES → %d entries", len(FILES))


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    apply_overrides()
    save()


if __name__ == "__main__":
    main()