#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

import argparse
import csv
import json
import logging
import os
import signal
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, Iterable, Mapping, Optional

from zoneinfo import ZoneInfo  # stdlib (Python 3.9+)
import pandas as pd
import requests

# =========================
# Configuration (commentée)
# =========================

# Ta clé FRED intégrée (peut être surchargée par la variable d'env FRED_API_KEY si elle existe).
DEFAULT_FRED_API_KEY: str = "c81fda5ad6e456e7f9a0de1cef1f4bd0"

# Racine du projet (on suppose que ce fichier est dans src/ingest/ ; parents[2] remonte au dossier projet).
PROJECT_ROOT: Path = Path(__file__).resolve().parents[2]

# Dossier de sortie pour tous les fichiers générés (JSON bruts horodatés + CSV par série + CSV fusionné).
RAW_DIR: Path = PROJECT_ROOT / "data" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)

# Clé FRED effectivement utilisée : variable d'environnement prioritaire, sinon la valeur en dur ci-dessus.
FRED_API_KEY: str = os.getenv("FRED_API_KEY", DEFAULT_FRED_API_KEY)

# Endpoint FRED (observations) retournant du JSON.
FRED_BASE_URL: str = "https://api.stlouisfed.org/fred/series/observations"

# Date de début de collecte pour toutes les séries (format YYYY-MM-DD).
DEFAULT_START_DATE: str = "2015-01-01"

# Fuseau pour la planification interne.
PARIS_TZ: ZoneInfo = ZoneInfo("Europe/Paris")

# Heure/minute/seconde locale (Paris) pour l’exécution quotidienne via le scheduler interne.
DAILY_HOUR: int = 23
DAILY_MINUTE: int = 0
DAILY_SECOND: int = 0

# Timeout HTTP pour les appels FRED (en secondes).
HTTP_TIMEOUT_SECONDS: int = 60

# Panier de séries FRED : nom logique (sert de nom de colonne/fichier) -> identifiant FRED.
SERIES: Dict[str, str] = {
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
    # Growth & activity
    "GDPC1": "GDPC1",
    "GDP": "GDP",
    "INDPRO": "INDPRO",
    "RSAFS": "RSAFS",
    "NAPM": "NAPM",
    "NAPMNOI": "NAPMNOI",
    # Labor market
    "UNRATE": "UNRATE",
    "PAYEMS": "PAYEMS",
    "ICSA": "ICSA",
    "JTSJOL": "JTSJOL",
    # Money & credit
    "M2SL": "M2SL",
    "TOTBKCR": "TOTBKCR",
    "USSLIND": "USSLIND",
    # Markets & sentiment
    "SP500": "SP500",
    "VIXCLS": "VIXCLS",
    # Commodities / ToT proxies
    "DCOILWTICO": "DCOILWTICO",
    "DCOILBRENTEU": "DCOILBRENTEU",
    "GOLDAMGBD228NLBM": "GOLDAMGBD228NLBM",
    "PCOPPUSDM": "PCOPPUSDM",
    # Dollar indexes & FX
    "DTWEXBGS": "DTWEXBGS",
    "DTWEXAFEGS": "DTWEXAFEGS",
    "DEXUSEU": "DEXUSEU",
    "DEXUSUK": "DEXUSUK",
    "DEXJPUS": "DEXJPUS",
}

# ==============
# Logging simple
# ==============
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("fred_ingest")

# =========
# Modèles
# =========

@dataclass(frozen=True)
class SeriesFilePaths:
    # Chemins de fichiers pour une série logique donnée :
    # - raw_json : dump JSON horodaté (historique immutable).
    # - csv      : CSV normalisé (date, <logical_name>), réécrit à chaque run.
    raw_json: Path
    csv: Path


# =======================
# Fonctions cœur métier
# =======================

def fetch_series_payload(series_id: str, start: str = DEFAULT_START_DATE) -> Mapping[str, Any]:
    # Télécharge le payload JSON d’une série FRED (observations).
    if not FRED_API_KEY or FRED_API_KEY.strip() == "":
        raise RuntimeError(
            "FRED API key is not configured. "
            "Set DEFAULT_FRED_API_KEY in code or export FRED_API_KEY in the environment."
        )
    params: Dict[str, str] = {
        "series_id": series_id,
        "api_key": FRED_API_KEY,
        "file_type": "json",
        "observation_start": start,
    }
    resp = requests.get(FRED_BASE_URL, params=params, timeout=HTTP_TIMEOUT_SECONDS)
    resp.raise_for_status()
    return resp.json()


def series_paths(logical_name: str) -> SeriesFilePaths:
    # Construit les chemins de sortie (JSON horodaté + CSV courant) pour une série.
    ts: str = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    return SeriesFilePaths(
        raw_json=RAW_DIR / f"fred_{logical_name}_{ts}.json",
        csv=RAW_DIR / f"fred_{logical_name}.csv",
    )


def write_raw_and_csv(logical_name: str, payload: Mapping[str, Any]) -> None:
    # Écrit le JSON brut horodaté + un CSV (date, logical_name) nettoyé ('.' => NaN via champ vide).
    paths = series_paths(logical_name)

    with paths.raw_json.open("w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    rows = payload.get("observations", [])
    with paths.csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["date", logical_name])
        for obs in rows:
            date_str = obs.get("date", "")
            value_str = obs.get("value", "")
            w.writerow([date_str, ("" if value_str in (None, ".", "") else value_str)])

    logger.info("Wrote raw JSON: %s | CSV: %s", paths.raw_json, paths.csv)


def build_merged_daily(series_names: Iterable[str], start: str = DEFAULT_START_DATE) -> Path:
    # Construit le CSV fusionné quotidien sur jours ouvrés avec forward-fill.
    cal = pd.date_range(start=start, end=pd.Timestamp.today().normalize(), freq="B")
    df = pd.DataFrame(index=cal)

    for name in series_names:
        csv_file = RAW_DIR / f"fred_{name}.csv"
        if not csv_file.exists():
            logger.warning("Missing CSV for %s; skipping in merge.", name)
            continue

        s = pd.read_csv(csv_file, parse_dates=["date"])
        s = s.rename(columns={"date": "Date"}).set_index("Date")
        s[name] = pd.to_numeric(s[name], errors="coerce")
        s = s.resample("B").ffill()
        df = df.join(s[[name]], how="left")

    df = df.ffill()
    out = RAW_DIR / "fred_merged_daily.csv"
    df.to_csv(out, index_label="date")
    return out


def run_once() -> None:
    # Exécute un cycle complet : fetch de toutes les séries + écritures + fusion.
    any_fail = False

    # Log (optionnel) de la clé masquée pour debug rapide.
    try:
        if FRED_API_KEY:
            masked = FRED_API_KEY[:4] + "…" + FRED_API_KEY[-4:]
            logger.info("FRED_API_KEY detected: %s", masked)
    except Exception:
        pass

    for logical_name, series_id in SERIES.items():
        try:
            payload = fetch_series_payload(series_id, start=DEFAULT_START_DATE)
            write_raw_and_csv(logical_name, payload)
            logger.info("OK FRED %s (%s)", logical_name, series_id)
        except Exception as exc:
            any_fail = True
            logger.error("FAIL FRED %s (%s): %s", logical_name, series_id, exc)

    try:
        merged_path = build_merged_daily(SERIES.keys(), start=DEFAULT_START_DATE)
        logger.info("Merged daily written to %s", merged_path)
    except Exception as exc:
        any_fail = True
        logger.error("Failed to build merged daily: %s", exc)

    if any_fail:
        logger.warning("Ingestion finished with errors")
    else:
        logger.info("Ingestion finished successfully")


# ===========================
# Scheduler interne (option)
# ===========================

_STOP: bool = False  # Flag global pour sortie propre du scheduler.

def _handle_stop(signum: int, _frame: Optional[Any]) -> None:
    # Gestion Ctrl+C / SIGTERM : on termine après le cycle en cours.
    global _STOP
    logger.info("Received signal %s; will stop after current cycle.", signum)
    _STOP = True


def _next_run_time(now: datetime) -> datetime:
    # Calcule le prochain créneau 23:00:00 (Europe/Paris) après "now".
    candidate = now.replace(hour=DAILY_HOUR, minute=DAILY_MINUTE, second=DAILY_SECOND, microsecond=0)
    if now >= candidate:
        candidate = (candidate + timedelta(days=1)).replace(
            hour=DAILY_HOUR, minute=DAILY_MINUTE, second=DAILY_SECOND, microsecond=0
        )
    return candidate


def run_daily_forever(run_now: bool = False) -> None:
    # Garde le process vivant et lance run_once() tous les jours à 23:00 (Europe/Paris).
    signal.signal(signal.SIGINT, _handle_stop)
    signal.signal(signal.SIGTERM, _handle_stop)

    if run_now:
        logger.info("Running immediately (--run-now)")
        run_once()
        if _STOP:
            return

    while not _STOP:
        now = datetime.now(PARIS_TZ)
        nxt = _next_run_time(now)
        sleep_sec = (nxt - now).total_seconds()
        logger.info("Next run at %s (in ~%.1f minutes)", nxt.isoformat(), sleep_sec / 60.0)

        # Sommeil en petits pas pour réagir aux signaux d'arrêt.
        remaining = sleep_sec
        step = 5.0
        while remaining > 0 and not _STOP:
            t = min(step, remaining)
            time.sleep(t)
            remaining -= t

        if _STOP:
            break

        logger.info("Scheduler tick at %s — starting ingestion.", datetime.now(PARIS_TZ).isoformat())
        run_once()

    logger.info("Scheduler stopped cleanly.")


# =====
# CLI
# =====

def parse_args() -> argparse.Namespace:
    # Arguments :
    # --daily   : lance le scheduler interne (tous les jours à 23:00 Europe/Paris)
    # --run-now : avec --daily, exécute immédiatement une fois puis planifie
    p = argparse.ArgumentParser(description="FRED ingest (simple, commented variables).")
    p.add_argument("--daily", action="store_true",
                   help="Run as an internal scheduler that triggers every day at 23:00 (Europe/Paris).")
    p.add_argument("--run-now", action="store_true",
                   help="When used with --daily, run once immediately, then schedule daily runs.")
    return p.parse_args()


def main() -> None:
    args = parse_args()
    if args.daily:
        run_daily_forever(run_now=args.run_now)
    else:
        run_once()


if __name__ == "__main__":
    main()
