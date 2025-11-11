# ============================================================
# Merge and process Eurostat raw TSV datasets into a single
# wide-format CSV for the ForeXalt project.
# Handles geo filtering, date normalization, and value cleaning.
# ============================================================

from __future__ import annotations

import argparse
import logging
import os
import re
from functools import reduce
from pathlib import Path

import pandas as pd

BASE: Path = Path(__file__).resolve().parents[2]
RAW_DIR: Path = BASE / "data" / "raw"
OUT_PATH: Path = BASE / "data" / "processed" / "euro_merged.csv"
OUT_PATH.parent.mkdir(parents=True, exist_ok=True)

FILES: list[str] = [
    "prc_hicp_manr.tsv",
    "tec00001.tsv",
    "irt_lt_mcby_m.tsv",
    "irt_st_m.tsv",
    "sts_inpr_m.tsv",
    "sts_trtu_m.tsv",
    "tps00203.tsv",
]

PREFERRED_GEOS: list[str] = ["EU27_2020"]


def col_name_from(path: str) -> str:
    """Extract the base column name from a TSV file path.

    Args:
        path (str): File path or name (e.g. 'prc_hicp_manr.tsv').

    Returns:
        str: Base name used as column identifier.
    """
    fname = path.replace("\\", "/").split("/")[-1]
    if "." in fname:
        base, ext = fname.rsplit(".", 1)
        if ext.lower() in {"tsv", "csv", "txt", "gz"}:
            fname = base
    return fname.split(".")[-1]


def _parse_date_label(lbl: str) -> str | None:
    """Normalize Eurostat-style date labels to ISO format.

    Args:
        lbl (str): Raw Eurostat date label (e.g. '2020M05', '2021Q2').

    Returns:
        Optional[str]: Normalized date string (YYYY or YYYY-MM), or None if invalid.
    """
    s = lbl.strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        return s
    if re.fullmatch(r"\d{4}-\d{2}", s):
        return s
    if re.fullmatch(r"\d{4}M\d{2}", s):
        return f"{s[:4]}-{s[-2:]}"
    if re.fullmatch(r"\d{4}Q[1-4]", s):
        q = int(s[-1])
        month = {1: "01", 2: "04", 3: "07", 4: "10"}[q]
        return f"{s[:4]}-{month}"
    if re.fullmatch(r"\d{4}", s):
        return s
    return None


def _clean_value(v: str) -> float | None:
    """Convert Eurostat textual values to floats.

    Args:
        v (str): Raw Eurostat cell value (e.g. '1.23', ':', '3,45 p').

    Returns:
        Optional[float]: Numeric value, or None if missing or invalid.
    """
    if v is None:
        return None
    s = str(v).strip()
    if s == ":" or s == "":
        return None
    token = s.split()[0].replace(",", ".")
    return pd.to_numeric(token, errors="coerce")


def _pick_geo_row(df: pd.DataFrame) -> pd.Series:
    """Pick a single preferred geography row."""
    key_col = df.columns[0]
    for g in PREFERRED_GEOS:
        hit = df[df[key_col].astype(str).str.contains(rf"\b{re.escape(g)}\b", na=False)]
        if not hit.empty:
            return hit.iloc[0]
    date_cols = df.columns[1:]
    mask = df[date_cols].apply(lambda row: row.astype(str).str.strip().ne(":").any(), axis=1)
    fallback = df[mask]
    return (fallback if not fallback.empty else df).iloc[0]


def read_series_tsv(tsv_name: str) -> pd.DataFrame:
    """Read and transform a Eurostat TSV file into a daily time series.

    The function:
      - detects date columns (YYYY, YYYYQx, YYYYMmm, etc.),
      - selects the preferred geography (EU27_2020 by default),
      - cleans values (ignores ':' placeholders),
      - expands annual and monthly values to daily frequency.

    Args:
        tsv_name (str): TSV filename inside the data/raw directory.

    Returns:
        pd.DataFrame: DataFrame with columns ['date', <series_name>].
    """
    path = RAW_DIR / tsv_name
    col_value = col_name_from(tsv_name)

    if not path.exists():
        logging.warning("Missing file (skipped): %s", tsv_name)
        return pd.DataFrame(columns=["date", col_value])

    df = pd.read_csv(path, sep="\t", dtype=str)
    df.columns = [c.strip() for c in df.columns]

    if df.empty or df.shape[1] < 2:
        logging.warning("Empty or malformed TSV (skipped): %s", tsv_name)
        return pd.DataFrame(columns=["date", col_value])

    key_col = df.columns[0]
    df[key_col] = df[key_col].astype(str)

    time_cols = [
        c
        for c in df.columns[1:]
        if re.fullmatch(r"\d{4}(-\d{2}(-\d{2})?|Q[1-4]|M\d{2})", c) or re.fullmatch(r"\d{4}", c)
    ]

    if not time_cols:
        logging.warning("No time-like columns in %s -> %s", tsv_name, df.columns.tolist())
        return pd.DataFrame(columns=["date", col_value])

    def extract_geo(cell: str) -> str:
        s = str(cell)
        parts = [p.strip() for p in s.split(",")]
        return parts[-1] if parts else s

    df["_geo"] = df[key_col].map(extract_geo)

    chosen = None
    for g in PREFERRED_GEOS:
        hit = df[df["_geo"] == g]
        if not hit.empty:
            chosen = hit.iloc[0]
            break
    if chosen is None:

        def _count_values(row):
            return sum(1 for c in time_cols if (str(row[c]).strip() not in {":", "", "None"}))

        df["_count"] = df.apply(_count_values, axis=1)
        if df["_count"].max() == 0:
            logging.warning("All values are ':' in %s; returning empty series", tsv_name)
            return pd.DataFrame(columns=["date", col_value])
        chosen = df.sort_values("_count", ascending=False).iloc[0]

    tmp = pd.DataFrame({"label": time_cols})
    tmp["raw"] = [chosen.get(c, None) for c in time_cols]
    tmp["date"] = tmp["label"].map(_parse_date_label)
    tmp["value"] = tmp["raw"].map(_clean_value)

    tmp = tmp.dropna(subset=["date"])
    is_year = tmp["date"].astype(str).str.fullmatch(r"\d{4}", na=False)
    is_month = tmp["date"].astype(str).str.fullmatch(r"\d{4}-\d{2}", na=False)
    is_day = tmp["date"].astype(str).str.fullmatch(r"\d{4}-\d{2}-\d{2}", na=False)

    expanded = []

    daily = tmp[is_day].copy()
    if not daily.empty:
        daily["date"] = pd.to_datetime(daily["date"], errors="coerce")
        daily = daily.dropna(subset=["date"])
        expanded.append(daily[["date", "value"]])

    monthly = tmp[is_month].copy()
    for _, row in monthly.iterrows():
        dm, v = row["date"], row["value"]
        start = pd.to_datetime(f"{dm}-01", errors="coerce")
        if pd.isna(start):
            continue
        end = start + pd.offsets.MonthEnd(0)
        days = pd.date_range(start, end, freq="D")
        expanded.append(pd.DataFrame({"date": days, "value": v}))

    yearly = tmp[is_year].copy()
    for _, row in yearly.iterrows():
        y, v = row["date"], row["value"]
        start = pd.to_datetime(f"{y}-01-01")
        end = pd.to_datetime(f"{y}-12-31")
        days = pd.date_range(start, end, freq="D")
        expanded.append(pd.DataFrame({"date": days, "value": v}))
    if not expanded:
        logging.warning("No expandable points in %s for chosen geo -> empty series", tsv_name)
        return pd.DataFrame(columns=["date", col_value])
    series = pd.concat(expanded, ignore_index=True)
    series["date"] = pd.to_datetime(series["date"], errors="coerce")
    series = series.dropna(subset=["date"])
    series = (
        series.groupby("date", as_index=False, sort=True)
        .agg(value=("value", "last"))
        .rename(columns={"value": col_value})
    )
    return series


def merge_wide(files: list[str]) -> pd.DataFrame:
    """Merge all Eurostat series into a single wide-format DataFrame.

    Args:
        files (List[str]): List of TSV filenames to merge.

    Returns:
        pd.DataFrame: Merged wide-format DataFrame indexed by date.
    """
    frames = [read_series_tsv(name) for name in files]
    frames = [f for f in frames if not f.empty]
    if not frames:
        raise ValueError("No valid series found. Check FILES and data/raw.")
    wide = reduce(lambda left, right: pd.merge(left, right, on="date", how="outer"), frames)
    return wide.sort_values("date")


def save() -> None:
    """Merge Eurostat TSVs into a wide CSV."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    logging.info("Merging %d TSV files from %s", len(FILES), RAW_DIR)
    for i, name in enumerate(FILES, start=1):
        logging.info("[%02d] %s", i, name)

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    wide = merge_wide(FILES)
    wide.to_csv(OUT_PATH, index=False, encoding="utf-8")
    logging.info("Wrote CSV: %s", OUT_PATH)


def _parse_args() -> argparse.Namespace:
    """Parse CLI arguments for Eurostat merge script."""
    parser = argparse.ArgumentParser(description="Eurostat merge pipeline (for CI schedules).")
    parser.add_argument(
        "--raw-dir", default=os.getenv("EUROSTAT_RAW_DIR", ""), help="Override RAW_DIR path"
    )
    parser.add_argument(
        "--out", default=os.getenv("EUROSTAT_OUT", ""), help="Override OUT_PATH path"
    )
    parser.add_argument(
        "--files",
        nargs="*",
        default=[],
        help="Override FILES (space-separated). Example: --files a.tsv b.tsv",
    )
    return parser.parse_args()


def _apply_env_overrides() -> None:
    """Apply environment variable and CLI overrides for Eurostat paths."""
    global RAW_DIR, OUT_PATH, FILES
    args = _parse_args()

    raw_dir = args.raw_dir.strip() or os.getenv("EUROSTAT_RAW_DIR", "").strip()
    if raw_dir:
        RAW_DIR = Path(raw_dir).expanduser().resolve()

    out_path = args.out.strip() or os.getenv("EUROSTAT_OUT", "").strip()
    if out_path:
        OUT_PATH = Path(out_path).expanduser().resolve()

    files = args.files or []
    if not files:
        env_files = os.getenv("EUROSTAT_FILES", "").strip()
        if env_files:
            files = [f.strip() for f in env_files.split(",") if f.strip()]
    if files:
        FILES = files


def main() -> None:
    _apply_env_overrides()
    save()


if __name__ == "__main__":
    main()
