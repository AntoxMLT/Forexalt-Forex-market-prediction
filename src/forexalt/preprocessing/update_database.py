# ============================================================
# Update the full macroeconomic database (FRED + Eurostat)
# and rebuild the merged datasets + final model dataset
# for the ForeXalt project.  (silent version)
# ============================================================

import subprocess
import sys

import pandas as pd

from forexalt.config.paths import DATA_PROCESSED, DATA_RAW
from forexalt.preprocessing.data_preprocessing import build_data

PIPELINE_STEPS: list[list[str]] = [
    [sys.executable, "-m", "forexalt.data_ingestion.fred_pipeline"],
    [sys.executable, "-m", "forexalt.data_ingestion.eurostat_pipeline"],
    [sys.executable, "-m", "forexalt.preprocessing.fred_merged"],
    [sys.executable, "-m", "forexalt.preprocessing.eurostat_merged"],
    [sys.executable, "-m", "forexalt.preprocessing.euro_fred_merged"],
]


def run_step(command: list[str]) -> None:
    """Run one pipeline step with no console output."""
    subprocess.run(
        command,
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def update_database() -> pd.DataFrame:
    """
    Full database update: fetch, merge, and rebuild final model dataset.
    Returns the final model DataFrame.  (silent)
    """
    # 1) lancer toutes les étapes de pipeline
    for cmd in PIPELINE_STEPS:
        run_step(cmd)

    # 2) vérifier que le merge final existe
    merged_path = DATA_PROCESSED / "euro_fred_final.csv"
    if not merged_path.exists():
        return pd.DataFrame()

    # 3) construire le dataset final pour le modèle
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


def cli() -> None:
    """Entry point for CLI (forexalt-update)."""
    _ = update_database()


if __name__ == "__main__":
    cli()
