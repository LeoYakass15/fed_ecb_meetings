"""Load the market data and the meeting calendar."""
from pathlib import Path

import pandas as pd

DATA = Path(__file__).resolve().parent.parent / "data"


def load_market(folder=DATA):
    """Daily data: EUR/USD, 2Y yields (%), policy rates (%), and the US - euro 2Y spread (bp)."""
    d = pd.read_csv(Path(folder) / "market_data.csv", index_col="date", parse_dates=True)
    d["spread_bp"] = 100 * (d["us_2y"] - d["eur_2y"])
    return d


def load_meetings(folder=DATA, start="2015-01-01"):
    """Fed and ECB monetary policy meetings (decision days), from 2015."""
    m = pd.read_csv(Path(folder) / "meetings.csv", parse_dates=["date"]).fillna("")
    return m[m["date"] >= start].sort_values("date").reset_index(drop=True)
