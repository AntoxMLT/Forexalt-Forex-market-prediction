import pandas as pd
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
PROC = BASE / "data" / "processed"

euro = pd.read_csv(PROC / "euro_merged.csv", parse_dates=["date"])
fred = pd.read_csv(PROC / "fred_merged.csv", parse_dates=["date"])

final = (pd.merge(euro, fred, on="date", how="outer")
      .sort_values("date")
      .query("date >= '2015-01-01'"))

final.to_csv(PROC / "euro_fred_final.csv", index=False)
print(f"Écrit: {PROC / 'euro_fred_final.csv'}")
