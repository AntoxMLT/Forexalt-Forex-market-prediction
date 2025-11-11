# ============================================================
# Merge the processed Eurostat and FRED datasets
# into a unified final dataset for the ForeXalt project.
# ============================================================

from __future__ import annotations

import argparse
import logging
import os
from pathlib import Path

import pandas as pd

BASE = Path(__file__).resolve().parents[2]
PROC = BASE / "data" / "processed"
PROC.mkdir(parents=True, exist_ok=True)

EURO_FILE = PROC / "euro_merged.csv"
FRED_FILE = PROC / "fred_merged.csv"
OUT_FILE = PROC / "euro_fred_final.csv"


def merge_final(euro_path: Path, fred_path: Path, out_path: Path) -> None:
    """Merge Eurostat and FRED processed CSVs into a single final dataset.

    This function reads both processed CSV files (Eurostat and FRED),
    merges them on the `date` column, and exports the unified dataset.

    Args:
        euro_path (Path): Path to the Eurostat merged dataset (euro_merged.csv).
        fred_path (Path): Path to the FRED merged dataset (fred_merged.csv).
        out_path (Path): Output path for the final merged dataset (euro_fred_final.csv).

    Returns:
        None
    """
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    logging.info("Lecture de %s et %s", euro_path.name, fred_path.name)
    euro = pd.read_csv(euro_path, parse_dates=["date"])
    fred = pd.read_csv(fred_path, parse_dates=["date"])
    final = (
        pd.merge(euro, fred, on="date", how="outer")
        .sort_values("date")
        .query("date >= '2015-01-01'")
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    final.to_csv(out_path, index=False)
    logging.info("✅ Écrit : %s", out_path)


def _parse_args() -> argparse.Namespace:
    """Parse CLI arguments and environment variable overrides.

    Returns:
        argparse.Namespace: Parsed arguments containing optional file paths.
    """
    parser = argparse.ArgumentParser(description="Fusion Eurostat + FRED (schedule-friendly).")
    parser.add_argument(
        "--euro", default=os.getenv("FINAL_EURO_PATH", ""), help="Chemin vers euro_merged.csv"
    )
    parser.add_argument(
        "--fred", default=os.getenv("FINAL_FRED_PATH", ""), help="Chemin vers fred_merged.csv"
    )
    parser.add_argument(
        "--out", default=os.getenv("FINAL_OUT_PATH", ""), help="Chemin vers euro_fred_final.csv"
    )
    return parser.parse_args()


def _apply_overrides() -> tuple[Path, Path, Path]:
    """Apply CLI or environment variable overrides for file paths.

    Returns:
        tuple[Path, Path, Path]: Resolved paths for Eurostat, FRED, and output datasets.
    """
    args = _parse_args()

    euro = Path(args.euro).expanduser().resolve() if args.euro else EURO_FILE
    fred = Path(args.fred).expanduser().resolve() if args.fred else FRED_FILE
    out = Path(args.out).expanduser().resolve() if args.out else OUT_FILE
    return euro, fred, out


def main() -> None:
    euro_path, fred_path, out_path = _apply_overrides()
    merge_final(euro_path, fred_path, out_path)


if __name__ == "__main__":
    main()
