# ============================================================
# Build and save a unified dataset from raw and processed
# macroeconomic data sources for the ForeXalt project.
# ============================================================

import logging
from pathlib import Path

import pandas as pd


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
    Load, merge, and resample raw and processed datasets based on a master index,
    then save the final unified dataset.

    Parameters
    ----------
    data_dir : Path
        Directory containing raw data files.
    processed_dir : Path
        Directory for processed outputs and intermediate files.
    master_variable_name : str
        Name of the master variable used as the time reference.
    file_mapping : dict
        Maps variable names to their respective CSV filenames.
    processed_col_mapping : dict
        Maps processed variable names to column names in euro_merged.csv.
    variables_voulues : list
        List of variables to include in the final dataset.
    verbose : bool, optional
        Print progress information, by default True.

    Returns
    -------
    pd.DataFrame
        A merged and forward-filled DataFrame saved as 'data_for_model.csv'.
    """

    # --- 1. Load the master variable index ---
    if verbose:
        print(f"Étape 1 : Chargement de l'index de la cible ('{master_variable_name}')...")

    master_file_name = file_mapping.get(master_variable_name)
    if not master_file_name:
        raise ValueError(
            f"ERREUR CRITIQUE : '{master_variable_name}' non trouvé dans file_mapping."
        )

    master_file_path = data_dir / master_file_name
    try:
        df_master = pd.read_csv(master_file_path, parse_dates=["date"], index_col="date")
        master_col_name = df_master.columns[0]
        df_final = df_master[[master_col_name]].rename(
            columns={master_col_name: master_variable_name}
        )
        master_index = df_final.index
        if verbose:
            print(f"Index maître '{master_variable_name}' chargé ({len(master_index)} jours).")
    except FileNotFoundError:
        raise FileNotFoundError(
            f"ERREUR CRITIQUE : Le fichier maître '{master_file_path}' est introuvable."
        ) from None

    # --- 2. Load the euro_merged.csv file (if available) ---
    euro_merged_path = processed_dir / "euro_merged.csv"
    try:
        df_euro = pd.read_csv(euro_merged_path, parse_dates=["date"], index_col="date")
        if verbose:
            print(f"Fichier euro_merged.csv chargé ({len(df_euro)} lignes).")
    except FileNotFoundError:
        df_euro = None
        logging.warning(
            "ATTENTION : euro_merged.csv non trouvé, les variables EU_* seront ignorées."
        )

    # --- 3. Load and resample other variables ---
    if verbose:
        print("\nÉtape 2 : Chargement et resampling des autres variables...")

    for var_name in variables_voulues:
        if var_name == master_variable_name:
            continue

        try:
            # Case 1: European variables (EU_*)
            if var_name.startswith("EU_"):
                if df_euro is None:
                    logging.warning(
                        f"  -> ATTENTION : '{var_name}' ignoré car euro_merged.csv est introuvable."
                    )
                    continue

                source_col_name = processed_col_mapping.get(var_name, var_name)

                if source_col_name not in df_euro.columns:
                    logging.warning(
                        f"  -> ATTENTION : Colonne '{source_col_name}' (pour '{var_name}') non trouvée dans euro_merged.csv."
                    )
                    continue

                df_temp_renamed = df_euro[[source_col_name]]
                df_resampled = df_temp_renamed.reindex(master_index, method="ffill")
                df_final[var_name] = df_resampled[source_col_name]

                if verbose:
                    if source_col_name != var_name:
                        print(
                            f"  -> OK : '{var_name}' (depuis '{source_col_name}') chargé depuis euro_merged.csv et resamplé."
                        )
                    else:
                        print(f"  -> OK : '{var_name}' chargé depuis euro_merged.csv et resamplé.")

            # Case 2: US or other variables (from /raw)
            else:
                file_name = file_mapping.get(var_name)
                if not file_name:
                    logging.warning(
                        f"  -> ATTENTION : '{var_name}' non trouvé dans file_mapping, ignoré."
                    )
                    continue

                file_path = data_dir / file_name
                df_temp = pd.read_csv(file_path, parse_dates=["date"], index_col="date")
                temp_col_name = df_temp.columns[0]
                df_temp_renamed = df_temp[[temp_col_name]].rename(columns={temp_col_name: var_name})
                df_resampled = df_temp_renamed.reindex(master_index, method="ffill")
                df_final[var_name] = df_resampled[var_name]
                if verbose:
                    print(f"  -> OK : '{var_name}' (depuis {file_name}) resamplé et ajouté.")

        except FileNotFoundError:
            logging.warning(f"  -> ATTENTION : Fichier non trouvé pour {var_name}, ignoré.")
        except Exception as e:
            logging.error(f"  -> ERREUR : Impossible de charger '{var_name}': {e}")

    # --- 4. Save the final DataFrame ---
    output_file_name = "data_for_model.csv"
    output_path = processed_dir / output_file_name

    if verbose:
        print("\nÉtape 3 : Sauvegarde du DataFrame final...")

    try:
        # Ensure the processed directory exists
        processed_dir.mkdir(parents=True, exist_ok=True)

        # Save the final DataFrame as CSV
        df_final.to_csv(output_path)

        if verbose:
            print(f"  -> OK : DataFrame final sauvegardé dans :\n{output_path}")

    except Exception as e:
        logging.error(
            f"ERREUR CRITIQUE : Impossible de sauvegarder le DataFrame dans {output_path}: {e}"
        )
        raise

    return df_final
