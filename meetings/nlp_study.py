"""V2: does the TONE of the Fed and the ECB move markets, and can Yakass trade it?

Inputs: the tone of each text (meetings/tone.py) and the market data 2004-2026.

1. Check the model: is the tone high before hikes and low before cuts?
2. Event study: on a meeting day, does a change of tone move the 2Y, the 10Y and
   EUR/USD, on top of the rate decision itself?
3. Trading rule: the V1 rule with words instead of yields. A daily "tone index" per bank
   (average of every scored sentence of the last 90 days: statements, minutes,
   speeches). If the Fed tone rose vs the ECB tone over 3 months -> short EUR/USD.
"""
from pathlib import Path

import numpy as np
import pandas as pd

from meetings import strategies as st

DATA = Path(__file__).resolve().parent.parent / "data"
WINDOW_DAYS = 90        # tone index = all sentences of the last 90 calendar days
TONE_BAND = 0.05        # the tone gap must move by more than 0.05 in 3 months
EVENT_DAYS = 7          # a rate decision is seen in the policy rate within 7 trading days


def load_market_long(folder=DATA):
    d = pd.read_csv(Path(folder) / "market_data_long.csv", index_col="date", parse_dates=True)
    d["spread_bp"] = 100 * (d["us_2y"] - d["eur_2y"])
    return d


def ols(y, X):
    """Least squares with a constant. Returns betas, robust (White) t-stats and R2."""
    X = np.column_stack([np.ones(len(y)), X])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    e = y - X @ beta
    bread = np.linalg.inv(X.T @ X)
    cov = bread @ (X.T * e ** 2) @ X @ bread * len(y) / (len(y) - X.shape[1])
    r2 = 1 - (e ** 2).sum() / ((y - y.mean()) ** 2).sum()
    return beta[1:], beta[1:] / np.sqrt(np.diag(cov))[1:], r2


# ---- 1 + 2. One row per meeting ---------------------------------------------
def meeting_table(d, tones):
    """Statement tone, change of tone vs the previous statement, and the market reaction."""
    stm = tones[tones["kind"] == "statement"].copy()
    stm["tone_change"] = stm.groupby("bank")["tone"].diff()
    own_rate = {"Fed": "fed_rate", "ECB": "ecb_rate"}
    rows = []
    for _, m in stm.dropna(subset=["tone_change"]).iterrows():
        if m["date"] not in d.index:
            continue
        i = d.index.get_loc(m["date"])
        if i < 1 or i + EVENT_DAYS >= len(d):
            continue
        rate = d[own_rate[m["bank"]]]
        fx = d["eurusd"]
        # Fed at 2pm New York -> FX noon to next noon; ECB at 13:45 Frankfurt -> previous noon to noon
        fx_move = fx.iloc[i + 1] / fx.iloc[i] - 1 if m["bank"] == "Fed" else fx.iloc[i] / fx.iloc[i - 1] - 1
        move = lambda col: 100 * (d[col].iloc[i] - d[col].iloc[i - 1])
        rows.append({
            "date": m["date"], "bank": m["bank"], "tone": m["tone"], "tone_change": m["tone_change"],
            "rate_change_bp": round(100 * (rate.iloc[i + EVENT_DAYS] - rate.iloc[i - 1])),
            "rate_next_6m_bp": round(100 * (rate.iloc[min(i + 126, len(d) - 1)] - rate.iloc[i])),
            "us_2y_bp": move("us_2y"), "us_10y_bp": move("us_10y"),
            "eur_2y_bp": move("eur_2y"), "eur_10y_bp": move("eur_10y"),
            "eurusd_pct": 100 * fx_move,
        })
    out = pd.DataFrame(rows)
    out["decision"] = np.select([out["rate_change_bp"] > 0, out["rate_change_bp"] < 0], ["hike", "cut"], "hold")
    numbers = out.select_dtypes("number").columns
    out[numbers] = out[numbers].round(4)
    return out


def check_model(table):
    """Average tone by decision, and correlation of tone with the next 6 months of rate changes."""
    by_decision = table.pivot_table(index="decision", columns="bank", values="tone", aggfunc="mean")
    counts = table.pivot_table(index="decision", columns="bank", values="tone", aggfunc="size")
    corr = table.groupby("bank").apply(lambda g: g["tone"].corr(g["rate_next_6m_bp"]), include_groups=False)
    return by_decision.loc[["cut", "hold", "hike"]].round(3), counts.loc[["cut", "hold", "hike"]], corr.round(2)


def reaction_betas(table, holds_only=False):
    """Market move on the meeting day = a + b x tone change + c x rate change.

    b = the effect of WORDS once the decision itself is known.
    holds_only=True keeps the meetings with no rate change: there only words can surprise.
    """
    own = {"Fed": ["us_2y_bp", "us_10y_bp", "eurusd_pct"], "ECB": ["eur_2y_bp", "eur_10y_bp", "eurusd_pct"]}
    rows = []
    for bank, g in table.groupby("bank"):
        if holds_only:
            g = g[g["decision"] == "hold"]
        for y in own[bank]:
            X = g[["tone_change"]].values if holds_only else g[["tone_change", "rate_change_bp"]].values
            b, t, r2 = ols(g[y].values, X)
            rows.append({"bank": bank, "market": y, "meetings": len(g),
                         "move_per_+0.1_tone": 0.1 * b[0], "t_stat": t[0], "r2": r2})
    return pd.DataFrame(rows).round(3)


# ---- 3. The tone index and the trading rule ----------------------------------
def tone_index(scored, window=WINDOW_DAYS):
    """Daily tone of each bank: (hawkish - dovish) / sentences over the last 90 days, all texts."""
    s = scored.assign(score=scored["label"].map({"hawkish": 1, "dovish": -1, "neutral": 0}))
    out = {}
    for bank, g in s.groupby("bank"):
        daily = g.groupby("date")["score"].agg(["sum", "count"])
        daily = daily.reindex(pd.date_range(daily.index.min(), daily.index.max()), fill_value=0)
        roll = daily.rolling(window, min_periods=1).sum()
        out[bank] = roll["sum"] / roll["count"].replace(0, np.nan)
    return pd.DataFrame(out).ffill()


def tone_signals(d, meetings, index, lookback=st.LOOKBACK_DAYS, band=TONE_BAND):
    """Same rule as the V1 (strategies.divergence_signals) with the tone gap instead of the 2Y spread.

    Tone gap = Fed tone - ECB tone. Up by more than the band in 3 months -> the Fed sounds
    more hawkish than the ECB -> short EUR/USD (-1). Down -> long (+1). Otherwise flat.
    Only texts published up to the meeting day are used (no look-ahead).
    """
    gap = (index["Fed"] - index["ECB"]).reindex(d.index, method="ffill")
    change = gap - gap.shift(lookback)
    signal = pd.Series(np.nan, index=d.index)
    for date in meetings["date"]:
        if date not in d.index:
            continue
        i = d.index.get_loc(date)
        if i + 1 >= len(d) or np.isnan(change.iloc[i]):
            continue
        c = change.iloc[i]
        signal.iloc[i + 1] = -1 if c > band else (1 if c < -band else 0)
    return signal, change


def combined_signals(rate_signal, tone_signal):
    """Trade only when yields AND words say the same thing."""
    both = rate_signal.where(rate_signal == tone_signal, 0)
    return both.where(rate_signal.notna())


def positions(signal):
    start = signal.first_valid_index()
    pos = signal.ffill().fillna(0)
    return pos[pos.index >= start]


def compare_rules(d, meetings, index, start):
    """V1 (2Y spread) vs V2 (tone) vs both, $10m notional, same dates."""
    rate_sig, _ = st.divergence_signals(d, meetings)
    tone_sig, _ = tone_signals(d, meetings, index)
    rules = {"V1 yields (2Y spread)": rate_sig, "V2 words (tone gap)": tone_sig,
             "V1 + V2 agree": combined_signals(rate_sig, tone_sig)}
    pnls = {}
    for name, sig in rules.items():
        pos = positions(sig.loc[start:])
        pnls[name] = st.daily_pnl(d.loc[start:], pos)
    stats = pd.DataFrame({k: st.stats(v) for k, v in pnls.items()}).T
    return stats, pnls, rules


def sensitivity(d, meetings, index, start):
    """Sharpe of the tone rule for other windows and bands (is 0.05 / 3 months a lucky pick?)."""
    rows = []
    for lookback in [21, 63, 126]:
        for band in [0.0, 0.025, 0.05, 0.1]:
            sig, _ = tone_signals(d, meetings, index, lookback, band)
            s = st.stats(st.daily_pnl(d.loc[start:], positions(sig.loc[start:])))
            rows.append({"lookback_days": lookback, "band": band, "sharpe": s["sharpe"],
                         "pnl_per_year_$": s["pnl_per_year_$"], "time_in_market_%": s["time_in_market_%"]})
    return pd.DataFrame(rows)


def example_sentences(scored, n=5):
    """The most hawkish and most dovish sentences, to show what the model reads."""
    stm = scored[scored["kind"] == "statement"]
    hawk = stm.nlargest(n, "p_hawkish")
    dove = stm.nlargest(n, "p_dovish")
    neutral = stm.nlargest(n, "p_neutral")
    cols = ["date", "bank", "label", "p_hawkish", "p_dovish", "p_neutral", "sentence"]
    return pd.concat([hawk, dove, neutral])[cols]
