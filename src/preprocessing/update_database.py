# ============================================================
# Update the full macroeconomic database (FRED + Eurostat)
# and rebuild the merged datasets + final model dataset
# for the ForeXalt project.  (silent version)
# ============================================================

import subprocess
from pathlib import Path
import sys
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
    [sys.executable, "src/data_ingestion/fred_pipeline.py"],
    [sys.executable, "src/data_ingestion/eurostat_pipeline.py"],
    [sys.executable, "src/preprocessing/fred_merged.py"],
    [sys.executable, "src/preprocessing/eurostat_merged.py"],
    [sys.executable, "src/preprocessing/euro_fred_merged.py"],
]

# ============================================================
# STEP EXECUTION (silent)
# ============================================================
def run_step(command: list[str]):
    """Run one pipeline step with no console output."""
    subprocess.run(
        command,
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

# ============================================================
# MAIN UPDATE LOGIC (silent)
# ============================================================
def update_database() -> pd.DataFrame:
    """
    Full database update: fetch, merge, and rebuild final model dataset.
    Returns the final model DataFrame.  (silent)
    """
    
    for cmd in PIPELINE_STEPS:
        run_step(cmd)

    
    merged_path = DATA_PROCESSED / "euro_fred_final.csv"
    if not merged_path.exists():
        return pd.DataFrame()

    
    df_merged = pd.read_csv(merged_path, parse_dates=["date"])

    # ========================================================
    # STEP 2 — Build the final model dataset (silent)
    # ========================================================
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
        verbose=False,  
    )

    return df_final

# ============================================================
# ENTRY POINT (silent)
# ============================================================
if __name__ == "__main__":
    # Pas de print ici non plus
    _ = update_database()
