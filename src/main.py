"""
Run both ingestion pipelines once (Eurostat, then FRED).
"""

from __future__ import annotations

from data_ingestion import eurostat_pipeline as eurostat
from data_ingestion import fred_pipeline as fred


def main() -> None:
    """Call Eurostat, then FRED once."""
    eurostat.run_once()
    fred.collect_all(series=fred.SERIES, start=fred.DEFAULT_START_DATE, out_dir=fred.RAW_DIR)


if __name__ == "__main__":
    main()
