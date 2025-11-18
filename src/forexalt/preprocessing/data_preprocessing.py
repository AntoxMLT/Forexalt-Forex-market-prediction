# -------------------------------------------------------
# Build and save a unified dataset from raw and processed
# macroeconomic data sources for the ForeXalt project.
# -------------------------------------------------------

import logging
from pathlib import Path
import pandas as pd

from forexalt.config.constants import (
    EURO_MERGED_FILENAME,
    FINAL_OUTPUT_NAME,
)

logger = logging.getLogger(__name__)


def build_data(
    data_dir: Path,
    processed_dir: Path,
    master_variable_name: str,
    file_mapping: dict[str, str],
    processed_col_mapping: dict[str, str],
    variables_voulues: list[str],
    verbose: bool = True,
) -> pd.DataFrame:
    """
    Build a unified time-aligned dataset from raw and processed CSV files.

    Args:
        data_dir: Directory containing raw FRED CSV files.
        processed_dir: Directory containing processed files (including euro_merged.csv).
        master_variable_name: Name of the master variable used as the time anchor.
        file_mapping: Mapping of variable names to raw CSV filenames.
        processed_col_mapping: Mapping of EU variable names to columns inside euro_merged.csv.
        variables_voulues: List of variables to include in the final dataset.
        verbose: If True, prints progress information.

    Returns:
        A fully merged and forward-filled DataFrame.
    """

    # 1. Load master variable (defines the time index)
    master_file = file_mapping.get(master_variable_name)
    if not master_file:
        raise ValueError(
            f"Master variable '{master_variable_name}' not found in file_mapping."
        )

    master_path = data_dir / master_file

    try:
        df_master = pd.read_csv(master_path, parse_dates=["date"], index_col="date")
    except FileNotFoundError as exc:
        raise FileNotFoundError(
            f"Master file '{master_path}' not found."
        ) from exc

    master_col_name = df_master.columns[0]
    df_final = df_master[[master_col_name]].rename(
        columns={master_col_name: master_variable_name}
    )
    master_index = df_final.index

    if verbose:
        logger.info("Master variable '%s' loaded (%d rows).",
                    master_variable_name, len(master_index))

    # 2. Load Eurostat merged dataset (optional)
    euro_path = processed_dir / EURO_MERGED_FILENAME

    try:
        df_euro = pd.read_csv(euro_path, parse_dates=["date"], index_col="date")
        if verbose:
            logger.info("Euro merged file loaded: %s (%d rows).",
                        EURO_MERGED_FILENAME, len(df_euro))
    except FileNotFoundError:
        df_euro = None
        logger.warning("Euro merged file '%s' not found. EU_* variables ignored.",
                       EURO_MERGED_FILENAME)

    # 3. Load and align all other variables
    for var in variables_voulues:
        if var == master_variable_name:
            continue

        try:
            # EU variables
            if var.startswith("EU_"):
                if df_euro is None:
                    logger.warning("Skipping '%s': euro_merged.csv unavailable.", var)
                    continue

                source_col = processed_col_mapping.get(var, var)

                if source_col not in df_euro.columns:
                    logger.warning("EU column '%s' for variable '%s' not found.", source_col, var)
                    continue

                df_tmp = df_euro[[source_col]]
                df_resampled = df_tmp.reindex(master_index, method="ffill")
                df_final[var] = df_resampled[source_col]

                if verbose:
                    logger.info("Loaded EU variable '%s' (source '%s').", var, source_col)

            # US or other variables
            else:
                file_name = file_mapping.get(var)
                if not file_name:
                    logger.warning("Variable '%s' not found in file_mapping.", var)
                    continue

                file_path = data_dir / file_name

                try:
                    df_tmp = pd.read_csv(file_path, parse_dates=["date"], index_col="date")
                except FileNotFoundError:
                    logger.warning("File for variable '%s' not found: %s", var, file_path)
                    continue

                col_name = df_tmp.columns[0]
                df_tmp = df_tmp[[col_name]].rename(columns={col_name: var})

                df_resampled = df_tmp.reindex(master_index, method="ffill")
                df_final[var] = df_resampled[var]

                if verbose:
                    logger.info("Loaded variable '%s' from '%s'.", var, file_name)

        except Exception as exc:
            logger.error("Failed to load variable '%s': %s", var, exc)

    # 4. Save output dataset
    processed_dir.mkdir(parents=True, exist_ok=True)
    output_path = processed_dir / FINAL_OUTPUT_NAME

    try:
        df_final.to_csv(output_path)
        if verbose:
            logger.info("Final dataset saved to %s", output_path)
    except Exception as exc:
        logger.error("Unable to save output dataset: %s", exc)
        raise

    return df_final