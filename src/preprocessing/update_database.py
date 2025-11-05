# ============================================================
# Update the full macroeconomic database (FRED + Eurostat)
# and rebuild the merged datasets for the ForeXalt project.
# ============================================================

import subprocess
import logging
import sys
from pathlib import Path
import pandas as pd

# [CHANGED] Paths adjusted (now the script is inside src/preprocessing)
BASE_DIR = Path(__file__).resolve().parents[2]  # up to FOREXALT/
DATA_PROCESSED = BASE_DIR / "data" / "processed"
DATA_RAW = BASE_DIR / "data" / "raw"

# [CHANGED] Update paths to other scripts (they're one level up now)
PIPELINE_STEPS = [
    ["python", "src/data_ingestion/fred_pipeline.py"],
    ["python", "src/data_ingestion/eurostat_pipeline.py"],
    ["python", "src/preprocessing/fred_merged.py"],
    ["python", "src/preprocessing/eurostat_merged.py"],
    ["python", "src/preprocessing/euro_fred_merged.py"],
]

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)

def run_step(command: list[str], step_name: str):
    """Run one pipeline step and log progress."""
    logging.info(f"Running step: {step_name}")
    try:
        subprocess.run(command, check=True)
        logging.info(f"Step '{step_name}' completed successfully.")
    except subprocess.CalledProcessError as e:
        logging.error(f"Step '{step_name}' failed: {e}")
        raise

def update_database() -> pd.DataFrame:
    """Full database update (download + merge + return final DataFrame)."""
    logging.info("===============================================")
    logging.info("Starting full database update (ForeXalt)")
    logging.info("===============================================")

    for cmd in PIPELINE_STEPS:
        step_name = Path(cmd[-1]).stem
        run_step(cmd, step_name)

    final_path = DATA_PROCESSED / "euro_fred_final.csv"
    if not final_path.exists():
        logging.warning("Final merged file not found, skipping load.")
        return pd.DataFrame()

    logging.info(f"Loading updated dataset: {final_path}")
    df = pd.read_csv(final_path, parse_dates=["date"])
    logging.info(f"Database update complete: {len(df):,} rows")

    return df

if __name__ == "__main__":
    df = update_database()
    print(df.tail())
