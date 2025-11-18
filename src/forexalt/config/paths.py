# src/forexalt/config/paths.py

from pathlib import Path

DATA_RAW = Path("data/raw")
DATA_PROCESSED = Path("data/processed")
y_var_name = "EURUSD"

data_fred = {
        "EURUSD": "fred_DEXUSEU.csv",
        "fed_ir": "fred_FEDFUNDS.csv",
        "US_CPI": "fred_CPIAUCSL.csv",
        "US_TY10": "fred_DGS10.csv",
        "US_u": "fred_UNRATE.csv",
    }

data_eu = {
        'prc_hicp_manr': 'EU_CPI' ,
        'irt_lt_mcby_m': 'EU_TY10'
    }

features = [
        "fed_ir",
        "US_CPI",
        "US_TY10",
        "US_u",
        "EU_CPI",
        "EU_TY10",
    ]