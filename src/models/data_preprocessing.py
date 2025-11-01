import logging
from pathlib import Path
from src.preprocessing.data_preprocessing import build_data

import logging
from pathlib import Path
# Supposons que build_data est importé correctement
# from src.preprocessing.data_preprocessing import build_data 

if __name__ == "__main__":
    
    # --- 1. Configuration ---
    BASE_DIR = Path(r"C:\Users\RiL\Desktop\Prog\forexalt")
    DATA_DIR = BASE_DIR / "data" / "raw"
    PROCESSED_DIR = BASE_DIR / "data" / "processed"
    
    # Définition du chemin cible du fichier
    TARGET_FILE_PATH = PROCESSED_DIR / "data_for_model.csv"

    # --- VERIFICATION D'EXISTENCE ---
    if TARGET_FILE_PATH.exists():
        print(f"✅ Fichier déjà présent : {TARGET_FILE_PATH}")
        print("Skipping preprocessing step.")
        # On pourrait charger le fichier ici si on en avait besoin :
        # df = pd.read_csv(TARGET_FILE_PATH, index_col=0, parse_dates=True)
    else:
        # --- LANCEMENT DU TRAITEMENT SI LE FICHIER N'EXISTE PAS ---
        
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
            # "EU_u": "..."
        }

        VARIABLES_VOULUES = [
            "EURUSD",
            "fed_ir",
            "US_CPI",
            "US_TY10",
            "US_u",
            "EU_CPI",   
            "EU_TY10",  
            # "EU_u",
        ]
        
        print("--- ⏳ Lancement du script de preprocessing ---")
        
        try:
            # --- 2. Appel de la fonction ---
            # NOTE : La fonction build_data doit contenir la logique de sauvegarde 
            # vers TARGET_FILE_PATH, ce qui est le cas de la version modifiée.
            final_dataframe = build_data(
                data_dir=DATA_DIR,
                processed_dir=PROCESSED_DIR,
                master_variable_name=MASTER_VARIABLE_NAME,
                file_mapping=FILE_MAPPING,
                processed_col_mapping=PROCESSED_COL_MAPPING,
                variables_voulues=VARIABLES_VOULUES,
                verbose=True 
            )
            
            print("\n--- ✅ Succès ! ---")
            print(f"DataFrame final créé et sauvegardé dans {TARGET_FILE_PATH}")
            
        except Exception as e:
            logging.error(f"Une erreur est survenue lors de la création du dataset : {e}")