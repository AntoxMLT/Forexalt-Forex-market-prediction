# ============================================================
# Update the full macroeconomic database (FRED + Eurostat)
# and rebuild the merged datasets + final model dataset
# for the ForeXalt project.
# ============================================================

import subprocess
import logging
import sys
from pathlib import Path
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.append(str(ROOT_DIR))

from src.preprocessing.data_preprocessing import build_data


# ============================================================
# CONFIGURATION
# ============================================================
BASE_DIR = Path(__file__).resolve().parents[2]  # project root
DATA_RAW = BASE_DIR / "data" / "raw"
DATA_PROCESSED = BASE_DIR / "data" / "processed"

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


# ============================================================
# STEP EXECUTION
# ============================================================
def run_step(command: list[str], step_name: str):
    """Run one pipeline step and log progress."""
    logging.info(f"▶ Running step: {step_name}")
    try:
        subprocess.run(command, check=True)
        logging.info(f"Step '{step_name}' completed successfully.")
    except subprocess.CalledProcessError as e:
        logging.error(f"Step '{step_name}' failed: {e}")
        raise


# ============================================================
# MAIN UPDATE LOGIC
# ============================================================
def update_database() -> pd.DataFrame:
    """
    Full database update: fetch, merge, and rebuild final model dataset.
    Returns the final model DataFrame.
    """
    logging.info("===============================================")
    logging.info("Starting full database update (ForeXalt)")
    logging.info("===============================================")

    # Run each ingestion + merge step
    for cmd in PIPELINE_STEPS:
        step_name = Path(cmd[-1]).stem
        run_step(cmd, step_name)

    # Check final merged file
    merged_path = DATA_PROCESSED / "euro_fred_final.csv"
    if not merged_path.exists():
        logging.error("Final merged file not found — aborting.")
        return pd.DataFrame()

    logging.info(f"Loading merged dataset: {merged_path}")
    df_merged = pd.read_csv(merged_path, parse_dates=["date"])
    logging.info(f"Merge complete: {len(df_merged):,} rows")

    # ========================================================
    # STEP 2 — Build the final model dataset
    # ========================================================
    logging.info("Building data_for_model.csv...")

    MASTER_VARIABLE_NAME = "EURUSD"

    FILE_MAPPING = {
        "EURUSD": "fred_DEXUSEU.csv",
        "fed_ir": "fred_FEDFUNDS.csv",
        "US_CPI": "fred_CPIAUCSL.csv",
        "US_TY10": "fred_DGS10.csv",
        "US_u": "fred_UNRATE.csv",
    }

    PROCESSED_COL_MAPPING = {
        "EU_CPI": "prc_hicp_manr",
        "EU_TY10": "irt_lt_mcby_m",
    }

    VARIABLES_VOULUES = [
        "EURUSD",
        "fed_ir",
        "US_CPI",
        "US_TY10",
        "US_u",
        "EU_CPI",
        "EU_TY10",
    ]

    df_final = build_data(
        data_dir=DATA_RAW,
        processed_dir=DATA_PROCESSED,
        master_variable_name=MASTER_VARIABLE_NAME,
        file_mapping=FILE_MAPPING,
        processed_col_mapping=PROCESSED_COL_MAPPING,
        variables_voulues=VARIABLES_VOULUES,
        verbose=True,
    )

    logging.info("Final dataset built successfully.")
    logging.info(f"Saved: {DATA_PROCESSED / 'data_for_model.csv'}")

    return df_final


# ============================================================
# ENTRY POINT
# ============================================================
if __name__ == "__main__":
    df = update_database()
    if not df.empty:
        print("\nDatabase fully updated and data_for_model.csv created.")
        print(df.tail())
    else:
        print("\nUpdate failed — see logs for details.")

