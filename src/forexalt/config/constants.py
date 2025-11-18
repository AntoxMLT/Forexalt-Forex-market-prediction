"""
Global configuration constants for the ForeXalt project.

This module centralizes:

- Date & timezone settings
- Eurostat API configuration
- FRED merge configuration
- FRED API configuration
- FRED merge configuration
- Dataset builder configuration
- Chart styling constants
"""

from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path
import os

from forexalt.config.paths import DATA_PROCESSED

# ─────────────────────────────────────────────────────────────
# Timezone & date
# ─────────────────────────────────────────────────────────────

PARIS_TZ = ZoneInfo("Europe/Paris")
TODAY = datetime.now(PARIS_TZ)

START_YEAR = int(os.getenv("EUROSTAT_START_YEAR", "2015"))


# ─────────────────────────────────────────────────────────────
# Eurostat configuration
# ─────────────────────────────────────────────────────────────

EUROSTAT_URL_BASE = (
    "https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/{code}"
)

EUROSTAT_URL_WITH_PERIOD = EUROSTAT_URL_BASE + "?format=TSV&compressed=true"
EUROSTAT_URL_NO_PERIOD = EUROSTAT_URL_BASE + "?format=TSV&compressed=true"

DEFAULT_EUROSTAT_DATASETS = [
    "prc_hicp_manr",
    "tec00001",
    "sts_inpr_m",
    "sts_trtu_m",
    "irt_st_m",
    "irt_lt_mcby_m",
    "tps00203",
]

ENV_DS = os.getenv("EUROSTAT_DATASETS", "").strip()

EUROSTAT_DATASETS: list[str] = (
    [s.strip() for s in ENV_DS.split(",") if s.strip()]
    if ENV_DS
    else DEFAULT_EUROSTAT_DATASETS
)

ALLOW_NO_PERIOD_RETRY = {"prc_hicp_manr"}

DEFAULT_TIMEOUT = 15
MAX_RETRIES = 3
RETRY_BACKOFF_SECONDS = 1.5


# ─────────────────────────────────────────────────────────────
# Eurostat Merge Configuration
# ─────────────────────────────────────────────────────────────

EUROSTAT_MERGE_DEFAULT_FILES: list[str] = [
    "prc_hicp_manr.tsv",
    "tec00001.tsv",
    "irt_lt_mcby_m.tsv",
    "irt_st_m.tsv",
    "sts_inpr_m.tsv",
    "sts_trtu_m.tsv",
    "tps00203.tsv",
]

EUROSTAT_MERGE_OUT_NAME = "euro_merged.csv"

EUROSTAT_MERGE_PREFERRED_GEOS: list[str] = ["EU27_2020"]

ENV_EUROSTAT_RAW_DIR = "EUROSTAT_RAW_DIR"
ENV_EUROSTAT_OUT = "EUROSTAT_OUT"
ENV_EUROSTAT_FILES = "EUROSTAT_FILES"


# ─────────────────────────────────────────────────────────────
# FRED configuration
# ─────────────────────────────────────────────────────────────

DEFAULT_FRED_API_KEY = "c81fda5ad6e456e7f9a0de1cef1f4bd0"
FRED_API_KEY = os.getenv("FRED_API_KEY", DEFAULT_FRED_API_KEY)

FRED_BASE_URL = "https://api.stlouisfed.org/fred/series/observations"

FRED_DEFAULT_START_DATE = "2015-01-01"
FRED_HTTP_TIMEOUT = 60

FRED_SERIES: dict[str, str] = {
    # Interest rates (policy & curve)
    "FEDFUNDS": "FEDFUNDS",
    "DFF": "DFF",
    "DGS1": "DGS1",
    "DGS2": "DGS2",
    "DGS5": "DGS5",
    "DGS10": "DGS10",
    "T10Y2Y": "T10Y2Y",
    "T10Y3M": "T10Y3M",
    # Inflation
    "CPIAUCSL": "CPIAUCSL",
    "CPILFESL": "CPILFESL",
    "PCEPI": "PCEPI",
    "PCEPILFE": "PCEPILFE",
    # Growth
    "GDPC1": "GDPC1",
    "GDP": "GDP",
    "INDPRO": "INDPRO",
    "RSAFS": "RSAFS",
    # Labor
    "UNRATE": "UNRATE",
    "PAYEMS": "PAYEMS",
    "ICSA": "ICSA",
    "JTSJOL": "JTSJOL",
    # Money & credit
    "M2SL": "M2SL",
    "TOTBKCR": "TOTBKCR",
    "USSLIND": "USSLIND",
    # Markets
    "SP500": "SP500",
    "VIXCLS": "VIXCLS",
    # Commodities
    "DCOILWTICO": "DCOILWTICO",
    "DCOILBRENTEU": "DCOILBRENTEU",
    "PCOPPUSDM": "PCOPPUSDM",
    # FX & USD index
    "DTWEXBGS": "DTWEXBGS",
    "DTWEXAFEGS": "DTWEXAFEGS",
    "DEXUSEU": "DEXUSEU",
    "DEXUSUK": "DEXUSUK",
    "DEXJPUS": "DEXJPUS",
}


# ─────────────────────────────────────────────────────────────
# FRED Merge Configuration
# ─────────────────────────────────────────────────────────────

FRED_MERGE_OUT_NAME = "fred_merged.csv"

FRED_MERGE_MIN_DATE = "2015-01-01"

FRED_MERGE_FILES: list[str] = [f"fred_{code}.csv" for code in FRED_SERIES.keys()]

ENV_FRED_MERGE_RAW_DIR = "FRED_MERGE_RAW_DIR"
ENV_FRED_MERGE_OUT = "FRED_MERGE_OUT"
ENV_FRED_MERGE_FILES = "FRED_MERGE_FILES"


# ─────────────────────────────────────────────────────────────
# Final merge (Eurostat + FRED)
# ─────────────────────────────────────────────────────────────

FINAL_OUTPUT_NAME = "data_for_model.csv"

EUROSTAT_MERGED_OUT = DATA_PROCESSED / "euro_merged.csv"
FRED_MERGED_OUT = DATA_PROCESSED / "fred_merged.csv"
EURO_FRED_FINAL = DATA_PROCESSED / "euro_fred_final.csv"

FINAL_MIN_DATE = "2015-01-01"

ENV_FINAL_EURO_PATH = "FINAL_EURO_PATH"
ENV_FINAL_FRED_PATH = "FINAL_FRED_PATH"
ENV_FINAL_OUT_PATH = "FINAL_OUT_PATH"


# ─────────────────────────────────────────────────────────────
# Dataset builder configuration
# ─────────────────────────────────────────────────────────────

FINAL_OUTPUT_NAME = "data_for_model.csv"
EURO_MERGED_FILENAME = "euro_merged.csv"


# ─────────────────────────────────────────────────────────────
# Chart style constants
# ─────────────────────────────────────────────────────────────

BRAND_GREEN = "#007F5F"
BACKGROUND = "#FFFFFF"
TEXT_COLOR = BRAND_GREEN

