from __future__ import annotations
import argparse
import logging
import os
import re
from functools import reduce
from pathlib import Path
from typing import List, Optional
import pandas as pd

BASE: Path = Path(__file__).resolve().parents[2]
RAW_DIR: Path = BASE / "data" / "raw"
OUT_PATH: Path = BASE / "data" / "processed" / "euro_merged.csv"
OUT_PATH.parent.mkdir(parents=True, exist_ok=True)

FILES: List[str] = ["prc_hicp_manr.tsv",
    "tec00001.tsv",
    "irt_lt_mcby_m.tsv",
    "irt_st_m.tsv",
    "sts_inpr_m.tsv",
    "sts_trtu_m.tsv",
    "tps00203.tsv",]

PREFERRED_GEOS: List[str] = ["EU27_2020", "EA20", "EA19", "EU28", "FR"]

def col_name_from(path: str) -> str:
    """Extract base name from file path."""
    fname = path.replace("\\", "/").split("/")[-1]
    if "." in fname:
        base, ext = fname.rsplit(".", 1)
        if ext.lower() in {"tsv", "csv", "txt", "gz"}:
            fname = base
    return fname.split(".")[-1]

def _parse_date_label(lbl: str) -> Optional[str]:
    """Normalize Eurostat date headers."""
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
        return f"{s}-01"
    return None

def _clean_value(v: str) -> Optional[float]:
    """Convert Eurostat values to floats."""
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
        hit = df[df[key_col].astype(str).str.contains(fr"\b{re.escape(g)}\b", na=False)]
        if not hit.empty:
            return hit.iloc[0]
    date_cols = df.columns[1:]
    mask = df[date_cols].apply(lambda row: row.astype(str).str.strip().ne(":").any(), axis=1)
    fallback = df[mask]
    return (fallback if not fallback.empty else df).iloc[0]

def read_series_tsv(tsv_name: str) -> pd.DataFrame:
    """Read a TSV and return a daily time series for one geo."""
    path = RAW_DIR / tsv_name
    if not path.exists():
        logging.warning("Missing file (skipped): %s", tsv_name)
        return pd.DataFrame(columns=["date", col_name_from(tsv_name)])

    df = pd.read_csv(path, sep="\t", dtype=str)
    if df.empty or df.shape[1] < 2:
        logging.warning("Empty or malformed TSV (skipped): %s", tsv_name)
        return pd.DataFrame(columns=["date", col_name_from(tsv_name)])

    row = _pick_geo_row(df)
    key_col = df.columns[0]
    data = row.drop(labels=[key_col]).to_frame(name="raw").reset_index()
    data = data.rename(columns={"index": "date"})
    data["date"] = data["date"].map(_parse_date_label)
    data = data.dropna(subset=["date"])

    data["value"] = data["raw"].map(_clean_value)
    data = data.drop(columns=["raw"]).dropna(subset=["value"])

    is_day = data["date"].str.len() == 10
    is_month = data["date"].str.len() == 7

    daily = (data[is_day]
        .assign(date=lambda x: pd.to_datetime(x["date"], format="%Y-%m-%d", errors="coerce"))
        .dropna(subset=["date"]))

    monthly_like = data[is_month]
    expanded: list[pd.DataFrame] = []
    for dm, v in zip(monthly_like["date"], monthly_like["value"]):
        start = pd.to_datetime(f"{dm}-01", format="%Y-%m-%d", errors="coerce")
        if pd.isna(start):
            continue
        days = pd.date_range(start, start + pd.offsets.MonthEnd(0), freq="D")
        expanded.append(pd.DataFrame({"date": days, "value": v}))

    monthly_expanded = (pd.concat(expanded, ignore_index=True) if expanded else pd.DataFrame(columns=["date", "value"]))

    series = pd.concat([daily[["date", "value"]], monthly_expanded], ignore_index=True)
    series = (series.groupby("date", as_index=False, sort=True)
        .agg(value=("value", "last"))
        .rename(columns={"value": col_name_from(tsv_name)}))
    return series

def merge_wide(files: List[str]) -> pd.DataFrame:
    """Outer-join all TSVs on date."""
    frames = [read_series_tsv(name) for name in files]
    frames = [f for f in frames if not f.empty]
    if not frames:
        raise ValueError("No valid series found. Check FILES and data/raw.")
    wide = reduce(lambda l, r: pd.merge(l, r, on="date", how="outer"), frames)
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
    parser = argparse.ArgumentParser(description="Eurostat merge pipeline (for CI schedules).")
    parser.add_argument("--raw-dir", default=os.getenv("EUROSTAT_RAW_DIR", ""), help="Override RAW_DIR path")
    parser.add_argument("--out", default=os.getenv("EUROSTAT_OUT", ""), help="Override OUT_PATH path")
    parser.add_argument("--files", nargs="*", default=[], help="Override FILES (space-separated). Example: --files a.tsv b.tsv",)
    return parser.parse_args()

def _apply_env_overrides() -> None:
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
