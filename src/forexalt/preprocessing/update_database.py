# ============================================================
# Update the full macroeconomic database (FRED + Eurostat)
# and rebuild the merged datasets + final model dataset
# for the ForeXalt project.
# ============================================================

import logging
import subprocess
import sys
from pathlib import Path

import pandas as pd

from forexalt.config.paths import DATA_PROCESSED, DATA_RAW
from forexalt.preprocessing.data_preprocessing import build_data

logger = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)

# Pipeline steps
PIPELINE_STEPS: list[list[str]] = [
    [sys.executable, "-m", "forexalt.data_ingestion.fred_pipeline"],
    [sys.executable, "-m", "forexalt.data_ingestion.eurostat_pipeline"],
    [sys.executable, "-m", "forexalt.preprocessing.fred_merged"],
    [sys.executable, "-m", "forexalt.preprocessing.eurostat_merged"],
    [sys.executable, "-m", "forexalt.preprocessing.euro_fred_merged"],
]


def run_step(command: list[str]) -> None:
    """
    Run one silent pipeline step with subprocess.

    Args:
        command (list[str]): Command to run via subprocess.

    Raises:
        subprocess.CalledProcessError: If the step fails.
    """
    subprocess.run(
        command,
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


# Main update routine
def update_database() -> pd.DataFrame:
    """
    Run all ingestion + preprocessing pipelines and rebuild the
    final merged macroeconomic dataset for the forecasting model.

    Returns:
        pd.DataFrame: Final unified macroeconomic dataset.
    """
    # 1) Run all pipeline ingestion + merge steps
    for cmd in PIPELINE_STEPS:
        try:
            run_step(cmd)
        except subprocess.CalledProcessError as exc:
            logger.error("Pipeline step failed: %s", " ".join(cmd))
            raise exc

    # 2) Ensure the final merged dataset exists
    merged_path: Path = DATA_PROCESSED / "euro_fred_final.csv"
    if not merged_path.exists():
        logger.error("Merged final dataset missing: %s", merged_path)
        return pd.DataFrame()

    logger.info("Merged dataset detected: %s", merged_path)

    # 3) Build the final dataset for the forecasting model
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

    VARIABLES_REQUIRED = [
        "EURUSD",
        "fed_ir",
        "US_CPI",
        "US_TY10",
        "US_u",
        "EU_CPI",
        "EU_TY10",
    ]

    logger.info("Building final model dataset...")

    df_final = build_data(
        data_dir=DATA_RAW,
        processed_dir=DATA_PROCESSED,
        master_variable_name=MASTER_VARIABLE_NAME,
        file_mapping=FILE_MAPPING,
        processed_col_mapping=PROCESSED_COL_MAPPING,
        variables_voulues=VARIABLES_REQUIRED,
        verbose=False,  # silent by default
    )

    logger.info(
        "Final dataset built successfully (%d rows, %d columns).",
        len(df_final),
        len(df_final.columns),
    )

    return df_final


# CLI entry point
def cli() -> None:
    """Entry point for CLI (forexalt-update)."""
    _ = update_database()


if __name__ == "__main__":
    cli()
