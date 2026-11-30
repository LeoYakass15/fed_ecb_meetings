"""Download the free market data into data/market_data.csv.

Run from the project folder: python scripts/download_data.py

FRED (St. Louis Fed):
  DEXUSEU   EUR/USD, noon New York buying rate
  DGS2      US 2-year Treasury yield, %
  DFEDTARU  Fed funds target rate, upper bound, %
ECB Data Portal:
  YC ... SR_2Y         euro area 2-year yield, AAA government curve, % (close to the German 2Y)
  FM ... KR.DFR.LEV    ECB deposit facility rate, %
"""
import pandas as pd

START = "2014-01-01"
FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id="
ECB = "https://data-api.ecb.europa.eu/service/data/{}?format=csvdata&detail=dataonly"


def fred(series_id):
    df = pd.read_csv(FRED + series_id, index_col=0, parse_dates=True, na_values=".")
    return df.iloc[:, 0]


def ecb(key):
    df = pd.read_csv(ECB.format(key), parse_dates=["TIME_PERIOD"])
    return df.set_index("TIME_PERIOD")["OBS_VALUE"]


data = pd.DataFrame({
    "eurusd": fred("DEXUSEU"),
    "us_2y": fred("DGS2"),
    "fed_rate": fred("DFEDTARU"),
})
data["eur_2y"] = ecb("YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_2Y")

# The ECB rate is only stored on the days it changed: carry it forward
dfr = ecb("FM/B.U2.EUR.4F.KR.DFR.LEV")
all_days = data.index.union(dfr.index).sort_values()
data["ecb_rate"] = dfr.reindex(all_days).ffill().reindex(data.index)

data = data[data.index >= START]
data = data.dropna(subset=["eurusd", "us_2y"])  # keep US trading days
# Euro holidays (1 May, 26 Dec...): keep the previous day's euro yield
data[["eur_2y", "fed_rate", "ecb_rate"]] = data[["eur_2y", "fed_rate", "ecb_rate"]].ffill()
data = data.dropna().round(4)
data.index.name = "date"
data.to_csv("data/market_data.csv")
print(f"{len(data)} days, {data.index[0]:%Y-%m-%d} to {data.index[-1]:%Y-%m-%d}")
