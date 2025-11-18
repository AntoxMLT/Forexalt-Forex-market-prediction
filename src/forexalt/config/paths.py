"""
Centralized filesystem paths for the ForeXalt project.
"""

from pathlib import Path

# Root of the project (two levels above this file)
PROJECT_ROOT = Path(__file__).resolve().parents[3]

# Raw and processed data directories
DATA_RAW = PROJECT_ROOT / "data" / "raw"
DATA_PROCESSED = PROJECT_ROOT / "data" / "processed"

# Ensure the folders exist
DATA_RAW.mkdir(parents=True, exist_ok=True)
DATA_PROCESSED.mkdir(parents=True, exist_ok=True)

