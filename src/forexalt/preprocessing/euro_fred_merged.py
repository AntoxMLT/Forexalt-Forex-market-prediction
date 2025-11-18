"""
Merge processed Eurostat and FRED datasets into a final unified table.

This module:
- Loads euro_merged.csv and fred_merged.csv
- Performs an outer merge on the `date` column
- Filters out dates before the configured minimum date
- Writes the final merged CSV for downstream modeling
"""

import argparse
import logging
import os
from pathlib import Path
import pandas as pd

from forexalt.config.paths import DATA_PROCESSED
from forexalt.config.constants import (
    EUROSTAT_MERGED_OUT,
    FRED_MERGED_OUT,
    EURO_FRED_FINAL,
    FINAL_MIN_DATE,
    ENV_FINAL_EURO_PATH,
    ENV_FINAL_FRED_PATH,
    ENV_FINAL_OUT_PATH,
)

logger = logging.getLogger(__name__)


def merge_final(euro_path: Path, fred_path: Path, out_path: Path) -> None:
    """
    Merge the processed Eurostat and FRED datasets into a unified table.

    Args:
        euro_path: Path to euro_merged.csv.
        fred_path: Path to fred_merged.csv.
        out_path: Output CSV path (final merged dataset).
    """
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    logger.info("Loading %s and %s", euro_path.name, fred_path.name)

    euro = pd.read_csv(euro_path, parse_dates=["date"])
    fred = pd.read_csv(fred_path, parse_dates=["date"])

    final = (
        pd.merge(euro, fred, on="date", how="outer")
        .sort_values("date")
        .query("date >= @FINAL_MIN_DATE")
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    final.to_csv(out_path, index=False)

    logger.info("Final dataset written to %s", out_path)


def _parse_args() -> argparse.Namespace:
    """
    Parse CLI arguments and environment variable overrides.
    """
    parser = argparse.ArgumentParser(description="Merge Eurostat + FRED processed datasets.")
    parser.add_argument("--euro", default=os.getenv(ENV_FINAL_EURO_PATH, ""), help="Path to euro_merged.csv")
    parser.add_argument("--fred", default=os.getenv(ENV_FINAL_FRED_PATH, ""), help="Path to fred_merged.csv")
    parser.add_argument("--out", default=os.getenv(ENV_FINAL_OUT_PATH, ""), help="Path to final merged output CSV")
    return parser.parse_args()


def _apply_overrides() -> tuple[Path, Path, Path]:
    """
    Determine which paths to use based on CLI args and environment variables.
    """
    args = _parse_args()

    euro = Path(args.euro).expanduser().resolve() if args.euro else EUROSTAT_MERGED_OUT
    fred = Path(args.fred).expanduser().resolve() if args.fred else FRED_MERGED_OUT
    out = Path(args.out).expanduser().resolve() if args.out else EURO_FRED_FINAL

    return euro, fred, out


def main() -> None:
    euro_path, fred_path, out_path = _apply_overrides()
    merge_final(euro_path, fred_path, out_path)


if __name__ == "__main__":
    main()