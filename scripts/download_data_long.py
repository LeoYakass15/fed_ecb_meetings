"""V2: longer market history (2004-2026) with 10-year yields -> data/market_data_long.csv

Run from the project folder: python scripts/download_data_long.py
Starts in September 2004, when the ECB yield curve data begins.

FRED: DEXUSEU (EUR/USD), DGS2 and DGS10 (US 2Y and 10Y),
      DFEDTAR (Fed target until Dec 2008) then DFEDTARU (upper bound of the range)
ECB:  AAA euro area curve 2Y and 10Y, deposit facility rate
"""
import pandas as pd

FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id="
ECB = "https://data-api.ecb.europa.eu/service/data/{}?format=csvdata&detail=dataonly"


def fred(series_id):
    df = pd.read_csv(FRED + series_id, index_col=0, parse_dates=True, na_values=".")
    return df.iloc[:, 0]


def ecb(key):
    df = pd.read_csv(ECB.format(key), parse_dates=["TIME_PERIOD"])
    return df.set_index("TIME_PERIOD")["OBS_VALUE"]


long = pd.DataFrame({
    "eurusd": fred("DEXUSEU"),
    "us_2y": fred("DGS2"),
    "us_10y": fred("DGS10"),
})
long["eur_2y"] = ecb("YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_2Y")
long["eur_10y"] = ecb("YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_10Y")

# Policy rates are only stored on some days: put them on a full calendar and carry forward
fed = pd.concat([fred("DFEDTAR").loc[:"2008-12-15"], fred("DFEDTARU").loc["2008-12-16":]])
dfr = ecb("FM/B.U2.EUR.4F.KR.DFR.LEV")
days = long.index.union(fed.index).union(dfr.index).sort_values()
long["fed_rate"] = fed.reindex(days).ffill().reindex(long.index)
long["ecb_rate"] = dfr.reindex(days).ffill().reindex(long.index)

long = long[long.index >= "2004-09-07"]
long = long.dropna(subset=["eurusd", "us_2y"])  # keep US trading days
long = long.ffill().dropna().round(4)
long.index.name = "date"
long.to_csv("data/market_data_long.csv")
print(f"{len(long)} days, {long.index[0]:%Y-%m-%d} to {long.index[-1]:%Y-%m-%d}")
