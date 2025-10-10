#!/usr/bin/env python3
"""
Daily EUR/USD collection from FRED at market open (08:05 Europe/Paris).

Overview
--------
This script pulls a wide, free set of FRED series commonly used to explain/forecast
EUR/USD. It consolidates them to a business-day index, CUTS the dataset at the previous
business day (J-1), and computes a few basic features (returns, curve spreads, ΔVIX).

Business-day framing
--------------------
- Index is business days only (Mon–Fri): no weekend rows, no weekend imputation.
- At market open we include data up to the previous business day (J-1) to avoid
  forward-filling “today” before official publications settle.
- Slow series (monthly/weekly) are forward-filled across *business days only*,
  which is standard practice in daily macro modelling.

Outputs
-------
- data/raw/fed_eurusd_daily.csv
- data/raw/fed_eurusd_daily.parquet
- data/raw/fred_variables_dictionary.csv          <-- data dictionary (this run)
- data/logs/fred_eurusd.log

Variables catalog (name → what it is)
-------------------------------------
FX & USD
- EURUSD (DEXUSEU)            : USD per 1 EUR (H.10, daily, noon NY). Unit: USD/EUR.
- USD_TW_BROAD (DTWEXBGS)     : Trade-Weighted U.S. Dollar Index – Broad (daily). Unit: index.
- USD_TW_AFE   (DTWEXAFEGS)   : Trade-Weighted USD vs Advanced Foreign Economies (daily). Unit: index.

U.S. nominal rates (H.15, percent, daily)
- UST1M (DGS1MO), UST3M (DGS3MO), UST6M (DGS6MO), UST1Y (DGS1), UST2Y (DGS2), UST3Y (DGS3),
  UST5Y (DGS5), UST7Y (DGS7), UST10Y (DGS10), UST20Y (DGS20), UST30Y (DGS30).

Policy / short rates (percent)
- FEDFUNDS (FEDFUNDS)         : Effective Federal Funds Rate (daily).
- SOFR     (SOFR)             : Secured Overnight Financing Rate (daily).
- IORB     (IORB)             : Interest on Reserve Balances (daily when published).

Inflation / real yields (market-implied, percent)
- BREAKEVEN_5Y (T5YIE), BREAKEVEN_10Y (T10YIE)  : 5y/10y breakeven inflation (daily).
- REAL_5Y (DFII5), REAL_10Y (DFII10)           : TIPS real yields 5y/10y (daily).

Credit spreads (basis points; vendor series via FRED)
- IG_OAS  (BAMLC0A0CM)        : Investment Grade OAS (daily/weekly effective).
- HY_OAS  (BAMLH0A0HYM2)      : High Yield OAS (daily/weekly effective).

Risk & equities
- VIX (VIXCLS)                : CBOE Volatility Index (daily, index points).
- SPX (SP500)                 : S&P 500 Index level (daily, index points).

Energy / commodities
- WTI (DCOILWTICO)            : WTI spot (daily, USD/barrel).
- BRENT (DCOILBRENTEU)        : Brent spot (daily, USD/barrel).
- COPPER (PCOPPUSDM)          : Copper price (monthly, USD/metric ton).

Macro (mostly monthly; some weekly)
- CPI_US (CPIAUCSL)           : CPI, all items (monthly, index 1982–84=100).
- CORE_CPI_US (CPILFESL)      : CPI less food & energy (monthly, index).
- PCE (PCEPI)                 : PCE price index (monthly, index).
- CORE_PCE (PCEPILFE)         : Core PCE price index (monthly, index).
- INDPRO_US (INDPRO)          : Industrial Production (monthly, index 2017=100).
- UNRATE_US (UNRATE)          : Unemployment rate (monthly, %, SA).
- PAYROLLS_US (PAYEMS)        : Nonfarm payrolls (monthly, thousands).
- RETAIL_US (RSAFS)           : Retail sales (monthly, index SA).
- PMI_ISM_MFG (NAPM)          : ISM Manufacturing PMI (monthly, index >50 expansion).
- NFCI (NFCI)                 : Chicago Fed Financial Conditions Index (weekly, z-score).
- ANFCI (ANFCI)               : Adjusted NFCI (weekly, z-score).

Feature engineering (added columns)
- *_RET, *_RET_LOG            : simple/% and log returns for selected market series.
- UST_10Y_2Y_SPREAD           : 10y – 2y nominal spread (pp).
- UST_2Y_3M_SPREAD            : 2y – 3m nominal spread (pp).
- REAL_10Y_5Y_SPREAD          : 10y – 5y real yield (pp).
- DVIX                        : day-over-day change in VIX (index points).
"""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
import os
import sys
from datetime import datetime
from typing import Dict, Iterable, Optional

import numpy as np
import pandas as pd
from fredapi import Fred
from pandas.tseries.offsets import BDay
from zoneinfo import ZoneInfo


# ---------------- Configuration ----------------

START: str = "2000-01-01"
OUT_DIR: str = os.path.join("data", "raw")
LOG_DIR: str = os.path.join("data", "logs")
PARIS_TZ = ZoneInfo("Europe/Paris")

# Structured metadata: name -> info (id/desc/freq/unit/notes)
VARIABLES: Dict[str, Dict[str, str]] = {
    # FX & USD
    "EURUSD":        {"id": "DEXUSEU",    "desc": "USD per 1 EUR (H.10, daily)",                                     "freq": "Daily",   "unit": "USD/EUR"},
    "USD_TW_BROAD":  {"id": "DTWEXBGS",   "desc": "Trade-Weighted U.S. Dollar Index: Broad",                         "freq": "Daily",   "unit": "Index"},
    "USD_TW_AFE":    {"id": "DTWEXAFEGS", "desc": "Trade-Weighted U.S. Dollar vs Advanced Foreign Economies",        "freq": "Daily",   "unit": "Index"},

    # U.S. nominal curve (H.15, %)
    "UST1M":  {"id": "DGS1MO", "desc": "U.S. Treasury 1-Month Constant Maturity",     "freq": "Daily", "unit": "%"},
    "UST3M":  {"id": "DGS3MO", "desc": "U.S. Treasury 3-Month Constant Maturity",     "freq": "Daily", "unit": "%"},
    "UST6M":  {"id": "DGS6MO", "desc": "U.S. Treasury 6-Month Constant Maturity",     "freq": "Daily", "unit": "%"},
    "UST1Y":  {"id": "DGS1",   "desc": "U.S. Treasury 1-Year Constant Maturity",      "freq": "Daily", "unit": "%"},
    "UST2Y":  {"id": "DGS2",   "desc": "U.S. Treasury 2-Year Constant Maturity",      "freq": "Daily", "unit": "%"},
    "UST3Y":  {"id": "DGS3",   "desc": "U.S. Treasury 3-Year Constant Maturity",      "freq": "Daily", "unit": "%"},
    "UST5Y":  {"id": "DGS5",   "desc": "U.S. Treasury 5-Year Constant Maturity",      "freq": "Daily", "unit": "%"},
    "UST7Y":  {"id": "DGS7",   "desc": "U.S. Treasury 7-Year Constant Maturity",      "freq": "Daily", "unit": "%"},
    "UST10Y": {"id": "DGS10",  "desc": "U.S. Treasury 10-Year Constant Maturity",     "freq": "Daily", "unit": "%"},
    "UST20Y": {"id": "DGS20",  "desc": "U.S. Treasury 20-Year Constant Maturity",     "freq": "Daily", "unit": "%"},
    "UST30Y": {"id": "DGS30",  "desc": "U.S. Treasury 30-Year Constant Maturity",     "freq": "Daily", "unit": "%"},

    # Policy / short rates (%, daily or daily-effective)
    "FEDFUNDS": {"id": "FEDFUNDS", "desc": "Effective Federal Funds Rate",                "freq": "Daily", "unit": "%"},
    "SOFR":     {"id": "SOFR",     "desc": "Secured Overnight Financing Rate",            "freq": "Daily", "unit": "%"},
    "IORB":     {"id": "IORB",     "desc": "Interest on Reserve Balances (Fed)",          "freq": "Daily", "unit": "%"},

    # Inflation / real yields (%, daily)
    "BREAKEVEN_5Y":  {"id": "T5YIE",  "desc": "5-Year Breakeven Inflation Rate",          "freq": "Daily", "unit": "%"},
    "BREAKEVEN_10Y": {"id": "T10YIE", "desc": "10-Year Breakeven Inflation Rate",         "freq": "Daily", "unit": "%"},
    "REAL_5Y":       {"id": "DFII5",  "desc": "5-Year Treasury Inflation-Indexed Yield",  "freq": "Daily", "unit": "%"},
    "REAL_10Y":      {"id": "DFII10", "desc": "10-Year Treasury Inflation-Indexed Yield", "freq": "Daily", "unit": "%"},

    # Credit spreads (bps, often daily/weekly effective)
    "IG_OAS": {"id": "BAMLC0A0CM",    "desc": "ICE BofA U.S. Corporate (IG) OAS",         "freq": "Daily", "unit": "bps"},
    "HY_OAS": {"id": "BAMLH0A0HYM2",  "desc": "ICE BofA U.S. High Yield OAS",             "freq": "Daily", "unit": "bps"},

    # Risk & equities
    "VIX": {"id": "VIXCLS", "desc": "CBOE Volatility Index",      "freq": "Daily", "unit": "Index"},
    "SPX": {"id": "SP500",  "desc": "S&P 500 index level",        "freq": "Daily", "unit": "Index"},

    # Energy / commodities
    "WTI":   {"id": "DCOILWTICO",   "desc": "Crude Oil WTI Spot Price",  "freq": "Daily",   "unit": "USD/bbl"},
    "BRENT": {"id": "DCOILBRENTEU", "desc": "Crude Oil Brent Spot Price","freq": "Daily",   "unit": "USD/bbl"},
    "COPPER":{"id": "PCOPPUSDM",    "desc": "Copper price",             "freq": "Monthly", "unit": "USD/metric ton"},

    # Macro
    "CPI_US":      {"id": "CPIAUCSL", "desc": "Consumer Price Index, all items",           "freq": "Monthly", "unit": "Index (1982–84=100)"},
    "CORE_CPI_US": {"id": "CPILFESL", "desc": "Core CPI (ex food & energy)",               "freq": "Monthly", "unit": "Index"},
    "PCE":         {"id": "PCEPI",    "desc": "PCE price index",                           "freq": "Monthly", "unit": "Index"},
    "CORE_PCE":    {"id": "PCEPILFE", "desc": "Core PCE price index",                      "freq": "Monthly", "unit": "Index"},
    "INDPRO_US":   {"id": "INDPRO",   "desc": "Industrial Production",                     "freq": "Monthly", "unit": "Index (2017=100)"},
    "UNRATE_US":   {"id": "UNRATE",   "desc": "Unemployment Rate",                         "freq": "Monthly", "unit": "%"},
    "PAYROLLS_US": {"id": "PAYEMS",   "desc": "Nonfarm Payrolls",                          "freq": "Monthly", "unit": "Thousands"},
    "RETAIL_US":   {"id": "RSAFS",    "desc": "Retail Sales",                              "freq": "Monthly", "unit": "Index SA"},
    "PMI_ISM_MFG": {"id": "NAPM",     "desc": "ISM Manufacturing PMI",                     "freq": "Monthly", "unit": "Index"},
    "NFCI":        {"id": "NFCI",     "desc": "Chicago Fed National Financial Conditions", "freq": "Weekly",  "unit": "Z-score"},
    "ANFCI":       {"id": "ANFCI",    "desc": "Adjusted NFCI",                             "freq": "Weekly",  "unit": "Z-score"},
}

# shorthand mapping (name -> FRED id) for fetching
SERIES: Dict[str, str] = {k: v["id"] for k, v in VARIABLES.items()}


# ---------------- Logging ----------------

def get_logger(*, name: str = "eurusd_fred", level: int = logging.INFO,
               log_file: Optional[str] = None) -> logging.Logger:
    """Create a console + rotating-file logger.

    Args:
        name: Logger name (module/application identifier).
        level: Minimum severity level to emit (e.g., ``logging.INFO``).
        log_file: If provided, write rotating logs to this file (5 × 5 MB).

    Returns:
        A configured :class:`logging.Logger`.
    """
    logger = logging.getLogger(name)
    logger.setLevel(level)
    logger.handlers.clear()
    logger.propagate = False

    fmt = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s",
                            "%Y-%m-%d %H:%M:%S")

    sh = logging.StreamHandler(sys.stdout)
    sh.setLevel(level)
    sh.setFormatter(fmt)
    logger.addHandler(sh)

    if log_file:
        os.makedirs(os.path.dirname(log_file), exist_ok=True)
        fh = RotatingFileHandler(log_file, maxBytes=5_000_000, backupCount=5)
        fh.setLevel(level)
        fh.setFormatter(fmt)
        logger.addHandler(fh)

    return logger


# ---------------- FRED helpers ----------------

def get_fred(env_var: str = "FRED_API_KEY") -> Fred:
    """Instantiate a FRED client from an environment variable.

    Args:
        env_var: Name of the environment variable that holds the API key.

    Returns:
        A ready-to-use :class:`fredapi.Fred` client.

    Raises:
        RuntimeError: If the environment variable is missing or empty.
    """
    key = os.getenv(FRED_API_KEY)
    if not key:
        raise RuntimeError(
            f"{FRED_API_KEY} is missing. Set it (e.g., setx {FRED_API_KEY} \"YOUR_KEY\") and reopen the terminal."
        )
    return Fred(api_key=key)


def fetch_series(fred: Fred, sid: str, name: str, start: str,
                 logger: logging.Logger) -> pd.Series:
    """Fetch one FRED time series and trim it to a start date.

    Args:
        fred: FRED client.
        sid: FRED series id (e.g., ``DEXUSEU``).
        name: Column name to use in the resulting Series.
        start: ISO date string for the lower bound (inclusive).
        logger: Logger for warnings (e.g., empty series).

    Returns:
        A pandas :class:`Series` indexed by date, named ``name``.
    """
    s = fred.get_series(sid)
    s = s[s.index >= pd.to_datetime(start)]
    s.name = name
    if s.empty:
        logger.warning("Empty series: %s (%s)", name, sid)
    return s


# ---------------- Business-day framing ----------------

def previous_business_day(paris_now: Optional[datetime] = None) -> pd.Timestamp:
    """Return the previous business day in Europe/Paris (used to cut at J-1).

    Ensures that at ~08:05 local time we only include **yesterday's** data.

    Args:
        paris_now: Optional reference datetime in Europe/Paris. If omitted,
            the current local time is used.

    Returns:
        The previous business day as a normalized :class:`pandas.Timestamp`.
    """
    now = paris_now or datetime.now(ZoneInfo("Europe/Paris"))
    today = pd.Timestamp(now.date())
    return (today - BDay(1)).normalize()


# ---------------- Build & features ----------------

def build_dataset(fred: Fred, series_map: Dict[str, str], start: str,
                  logger: logging.Logger) -> pd.DataFrame:
    """Build the daily dataset up to J-1 (previous business day).

    Steps:
      1) Download each series from FRED (broad, rates, inflation, credit, risk, macro).
      2) Reindex to business days only (no weekend rows).
      3) Forward-fill across business days (standard macro daily practice).
      4) Add basic features (returns, curve spreads, ΔVIX, etc.).

    Args:
        fred: FRED client.
        series_map: Mapping ``column_name -> FRED series id``.
        start: ISO date string for the lower bound (inclusive).
        logger: Logger for warnings/errors.

    Returns:
        A :class:`pandas.DataFrame` indexed by business days up to J-1.

    Raises:
        RuntimeError: If no series could be retrieved.
    """
    parts: list[pd.Series] = []
    for name, sid in series_map.items():
        try:
            parts.append(fetch_series(fred, sid, name, start, logger))
        except Exception as exc:
            logger.error("Failed to fetch %s (%s): %s", name, sid, exc)

    if not parts:
        raise RuntimeError("No FRED series retrieved.")

    raw = pd.concat(parts, axis=1).sort_index()

    # Business-day index ending at previous business day (no "today" row)
    last_bday = previous_business_day()
    idx = pd.bdate_range(raw.index.min(), last_bday)
    df = raw.reindex(idx).ffill()

    # ---- Features (minimal, interpretable) ----
    def _add_returns(col: str, prefix: str) -> None:
        if col in df.columns:
            s = df[col].astype(float)
            df[f"{prefix}_RET"] = s.pct_change()
            df[f"{prefix}_RET_LOG"] = np.log(s).diff()

    for col, pref in [
        ("EURUSD", "EURUSD"),
        ("SPX", "SPX"),
        ("WTI", "WTI"),
        ("BRENT", "BRENT"),
        ("USD_TW_BROAD", "USD_TW_BROAD"),
    ]:
        _add_returns(col, pref)

    if {"UST10Y", "UST2Y"}.issubset(df.columns):
        df["UST_10Y_2Y_SPREAD"] = df["UST10Y"] - df["UST2Y"]
    if {"UST2Y", "UST3M"}.issubset(df.columns):
        df["UST_2Y_3M_SPREAD"] = df["UST2Y"] - df["UST3M"]
    if {"REAL_10Y", "REAL_5Y"}.issubset(df.columns):
        df["REAL_10Y_5Y_SPREAD"] = df["REAL_10Y"] - df["REAL_5Y"]

    if "VIX" in df.columns:
        df["DVIX"] = df["VIX"].diff()

    return df


# ---------------- Persistence ----------------

def save_dataset(df: pd.DataFrame, out_dir: str, logger: logging.Logger) -> None:
    """Persist the dataset to CSV and Parquet + write a data dictionary CSV.

    Args:
        df: Final dataset.
        out_dir: Directory where files will be written.
        logger: Logger for info/warnings.
    """
    os.makedirs(out_dir, exist_ok=True)

    # main tables
    csv_path = os.path.join(out_dir, "fed_eurusd_daily.csv")
    pq_path  = os.path.join(out_dir, "fed_eurusd_daily.parquet")
    df.to_csv(csv_path)
    try:
        df.to_parquet(pq_path)
    except Exception as exc:
        logger.warning("Parquet write failed (%s): %s", pq_path, exc)

    # data dictionary for this run
    dict_df = pd.DataFrame.from_records(
        [{"name": k, **v} for k, v in VARIABLES.items()],
        columns=["name", "id", "desc", "freq", "unit"]
    ).sort_values("name")
    dict_csv = os.path.join(out_dir, "fred_variables_dictionary.csv")
    dict_df.to_csv(dict_csv, index=False)

    logger.info("Saved: %s ; %s ; %s", csv_path, pq_path, dict_csv)


# ---------------- CLI ----------------

def parse_args(argv: Optional[Iterable[str]] = None) -> "argparse.Namespace":
    """Parse command-line arguments (kept minimal on purpose)."""
    import argparse
    p = argparse.ArgumentParser(description="Daily EUR/USD collection from FRED (market open).")
    p.add_argument("--log-level", type=str, default="INFO", help="DEBUG/INFO/WARNING/ERROR.")
    return p.parse_args(argv)


# ---------------- Entry point ----------------

def main(argv: Optional[Iterable[str]] = None) -> int:
    """Run a single open-time collection (for local runs or GitLab schedules).

    Returns:
        Process exit code: ``0`` on success, ``1`` on failure.
    """
    args = parse_args(argv)
    level = getattr(logging, args.log_level.upper(), logging.INFO)
    logger = get_logger(log_file=os.path.join(LOG_DIR, "fred_eurusd.log"), level=level)

    try:
        fred = get_fred()
        df = build_dataset(fred, SERIES, START, logger)
        logger.info("Rows: %d | Last date: %s", len(df), df.index.max().date())
        save_dataset(df, OUT_DIR, logger)
        return 0
    except Exception as exc:
        logger.exception("Run failed: %s", exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
