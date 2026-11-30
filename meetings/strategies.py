"""Two trades on EUR/USD around the meetings, and their statistics.

Position = +1 means long EUR/USD (long euro, short dollar), -1 = short EUR/USD.
pos[d] is the position held from day d to day d+1.
Daily P&L on a $10m notional = spot move + carry - costs:
- spot:  pos x notional x EUR/USD return
- carry: an FX forward earns the rate difference, so long EUR/USD earns
         (ECB rate - Fed rate) per year, and short EUR/USD earns the opposite
- costs: 1bp of notional each time the position changes by 1 (bid/ask spread)
"""
import numpy as np
import pandas as pd

NOTIONAL = 10_000_000
COST_BP = 1.0
THRESHOLD_BP = 5        # a surprise needs a 2Y move of more than 5bp
HOLD_DAYS = 10          # holding period of the "follow the surprise" trade
LOOKBACK_DAYS = 63      # 3 months, for the divergence signal
DIVERGENCE_BP = 10      # the spread must have moved more than 10bp


def daily_pnl(d, pos, notional=NOTIONAL):
    """Daily P&L in $ split into spot, carry and costs."""
    pos = pos.reindex(d.index).fillna(0)
    held = pos.shift(1).fillna(0)                      # position held into day d
    spot = held * notional * d["eurusd"].pct_change().fillna(0)
    days = d.index.to_series().diff().dt.days.fillna(0)
    rate_gap = (d["ecb_rate"] - d["fed_rate"]).shift(1) / 100
    carry = held * notional * rate_gap.fillna(0) * days / 360
    costs = pos.diff().abs().fillna(pos.abs()) * notional * COST_BP / 10_000
    return pd.DataFrame({"spot": spot, "carry": carry, "costs": -costs,
                         "total": spot + carry - costs, "position": pos})


# ---- Trade 1: follow the surprise ----------------------------------------
def surprise_trades(d, moves, threshold=THRESHOLD_BP, hold=HOLD_DAYS):
    """After a surprise, trade in its direction for `hold` days, entering the next day.

    Fed hawkish (US 2Y up)   -> short EUR/USD     Fed dovish -> long EUR/USD
    ECB hawkish (euro 2Y up) -> long EUR/USD      ECB dovish -> short EUR/USD
    The entry is the day after the meeting, so the first reaction is NOT in the P&L:
    the trade only works if the market keeps moving the same way (under-reaction).
    """
    rows = []
    for _, m in moves.iterrows():
        if abs(m["surprise_bp"]) <= threshold:
            continue
        i = d.index.get_loc(m["date"])
        if i + 1 + hold >= len(d):
            continue
        hawkish = m["surprise_bp"] > 0
        sign = -1 if (m["bank"] == "Fed") == hawkish else 1
        rows.append({"meeting": m["date"], "bank": m["bank"], "surprise_bp": m["surprise_bp"],
                     "entry": d.index[i + 1], "exit": d.index[i + 1 + hold], "sign": sign})
    return pd.DataFrame(rows)


def positions_from_trades(d, trades):
    """Add up the trades into one daily position (two trades can overlap)."""
    pos = pd.Series(0.0, index=d.index)
    for _, t in trades.iterrows():
        pos[(pos.index >= t["entry"]) & (pos.index < t["exit"])] += t["sign"]
    return pos


def trade_pnl(d, trades, notional=NOTIONAL):
    """P&L of each trade on its own, spot only, in $."""
    fx = d["eurusd"]
    return trades["sign"] * notional * (fx[trades["exit"]].values / fx[trades["entry"]].values - 1)


def coin_flip_test(d, trades, runs=2000, seed=0):
    """Same dates, random direction: how often does luck beat the strategy?"""
    rng = np.random.default_rng(seed)
    real = trade_pnl(d, trades).sum()
    fake = trades.copy()
    results = []
    for _ in range(runs):
        fake["sign"] = rng.choice([-1, 1], size=len(fake))
        results.append(trade_pnl(d, fake).sum())
    results = np.array(results)
    return real, results, (results >= real).mean()


# ---- Trade 2: Fed / ECB policy divergence --------------------------------
def divergence_signals(d, meetings, lookback=LOOKBACK_DAYS, band=DIVERGENCE_BP):
    """After every meeting (Fed or ECB), look at the US - euro 2Y spread over 3 months.

    Spread up by more than 10bp  -> the Fed is more hawkish than the ECB -> short EUR/USD (-1)
    Spread down by more than 10bp -> the ECB is more hawkish              -> long EUR/USD (+1)
    Otherwise flat (0). The decision is taken the day after the meeting.
    Returns the decisions (one per meeting, NaN on other days) and the 3-month change.
    """
    change = d["spread_bp"] - d["spread_bp"].shift(lookback)
    signal = pd.Series(np.nan, index=d.index)
    for date in meetings["date"]:
        if date not in d.index:
            continue
        i = d.index.get_loc(date)
        if i + 1 >= len(d) or i < lookback:
            continue
        c = change.iloc[i]
        signal.iloc[i + 1] = -1 if c > band else (1 if c < -band else 0)
    return signal, change


def divergence_positions(d, meetings, lookback=LOOKBACK_DAYS, band=DIVERGENCE_BP):
    """Daily position: the last decision is kept until the next meeting."""
    signal, change = divergence_signals(d, meetings, lookback, band)
    start = signal.first_valid_index()
    pos = signal.ffill().fillna(0)
    return pos[pos.index >= start], change


# ---- Statistics ------------------------------------------------------------
def stats(pnl):
    """Main numbers of a daily P&L table (from daily_pnl)."""
    total = pnl["total"]
    equity = total.cumsum()
    drawdown = equity - equity.cummax()
    years = len(total) / 252
    active = pnl["position"] != 0
    return pd.Series({
        "total_pnl_$": total.sum(),
        "of_which_spot_$": pnl["spot"].sum(),
        "of_which_carry_$": pnl["carry"].sum(),
        "of_which_costs_$": pnl["costs"].sum(),
        "pnl_per_year_$": total.sum() / years,
        "sharpe": np.sqrt(252) * total.mean() / total.std(),
        "max_drawdown_$": drawdown.min(),
        "time_in_market_%": 100 * active.mean(),
        "years": years,
    }).round(2)


def pnl_by_year(pnl):
    return pnl["total"].groupby(pnl.index.year).sum().round(0)


def drawdown(pnl):
    equity = pnl["total"].cumsum()
    return equity - equity.cummax()
