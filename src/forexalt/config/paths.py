# src/forexalt/config/paths.py

from pathlib import Path

# On suppose que les commandes sont lancées depuis la racine du projet
# (là où se trouvent `pyproject.toml` et le dossier `data/`).
DATA_RAW = Path("data/raw")
DATA_PROCESSED = Path("data/processed")
