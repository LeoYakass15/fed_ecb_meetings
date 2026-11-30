"""A made-up fund, Yakass Investment Management, runs the Fed / ECB divergence trade.

Everything here uses real market data. Only the fund and its rules are made up.

The fund has $100m. It follows the divergence signal (strategies.divergence_signals):
after each Fed or ECB meeting, short EUR/USD if the US - euro 2Y spread widened by more
than 10bp over 3 months, long if it narrowed by more than 10bp, flat otherwise.

Two versions of the fund take the same signal but handle risk differently:
- "disciplined": sizes each trade on volatility (a normal 1-month move = 1% of the fund)
                 and cuts the trade if it loses 2% of the fund (stop-loss). After a stop,
                 it waits for the signal to change before trading again.
- "aggressive":  always trades $200m (2x the fund) and never uses a stop
"""
import numpy as np
import pandas as pd

from meetings import strategies as st

NAV = 100_000_000
RISK_PER_TRADE = 0.01         # disciplined: a normal 1-month move (1 s.d.) = 1% of the fund
STOP = 0.02                   # disciplined: cut if the trade loses 2% of the fund
AGGRESSIVE_NOTIONAL = 200_000_000
VERSIONS = {
    "Yakass disciplined": {"sizing": "vol", "stop": STOP},
    "Yakass aggressive": {"sizing": "fixed", "stop": None},
}


def notional_for(d, day, sizing):
    if sizing == "fixed":
        return AGGRESSIVE_NOTIONAL
    vol = d["eurusd"].pct_change().loc[:day].tail(63).std() * np.sqrt(252)
    one_month_move = vol * np.sqrt(21 / 252)
    return round(RISK_PER_TRADE * NAV / one_month_move / 1e6) * 1e6


def run_fund(d, meetings, sizing, stop, start, end, signals=None):
    """Day by day: follow the signal, mark to market, apply the stop.

    signals = (decisions, 3-month change) from another model (the V2 text signal);
    by default the 2Y spread signal of the V1.
    Returns the daily P&L and a log with one line per meeting decision (and per stop).
    """
    signal, change = signals if signals is not None else st.divergence_signals(d, meetings)
    bank = {}
    for _, m in meetings.iterrows():
        if m["date"] in d.index:
            i = d.index.get_loc(m["date"])
            if i + 1 < len(d):
                bank[d.index[i + 1]] = (m["bank"], m["date"])
    days = d.loc[start:end].index
    fx = d["eurusd"]
    rate_gap = (d["ecb_rate"] - d["fed_rate"]) / 100
    direction, notional, trade_pnl, blocked = 0, 0.0, 0.0, 0
    daily, log = [], []
    prev = None
    for day in days:
        pnl = 0.0
        if prev is not None and direction != 0:
            spot = direction * notional * (fx[day] / fx[prev] - 1)
            carry = direction * notional * rate_gap[prev] * (day - prev).days / 360
            pnl = spot + carry
            trade_pnl += pnl
        action = None
        # 1) stop-loss
        if stop is not None and direction != 0 and trade_pnl < -stop * NAV:
            action = "STOP: cut the trade"
            pnl -= notional * st.COST_BP / 10_000
            blocked = direction                  # do not re-enter this way for now
            direction, notional = 0, 0.0
        # 2) meeting decision
        if day in bank and not np.isnan(signal.get(day, np.nan)):
            target = int(signal[day])
            if target != blocked:
                blocked = 0                          # the signal changed: stop is forgotten
            if target == direction:
                action = "keep" if direction != 0 else "stay flat"
            elif blocked and target == blocked:
                action = "stay flat (stopped out, same signal)"
            else:
                pnl -= abs(notional) * st.COST_BP / 10_000          # close the old trade
                if target == 0:
                    action = "close, go flat"
                else:
                    new = notional_for(d, day, sizing)
                    pnl -= new * st.COST_BP / 10_000                 # open the new one
                    word = "sell" if target < 0 else "buy"
                    action = (f"{word} EUR/USD" if direction == 0 else f"flip: {word} EUR/USD") \
                        + f" ${new / 1e6:.0f}m"
                    notional, trade_pnl = new, 0.0
                direction = target
            b, meeting_day = bank[day]
            log.append({"decision_day": day, "after": f"{b} {meeting_day:%d %b %Y}",
                        "spread_3m_change_bp": round(change[meeting_day], 1),
                        "eurusd": fx[day], "action": action,
                        "position_$m": direction * notional / 1e6})
        elif action:
            log.append({"decision_day": day, "after": "", "spread_3m_change_bp": np.nan,
                        "eurusd": fx[day], "action": action, "position_$m": 0.0})
        daily.append({"date": day, "pnl": pnl, "position_$m": direction * notional / 1e6})
        prev = day
    daily = pd.DataFrame(daily).set_index("date")
    daily["equity"] = NAV + daily["pnl"].cumsum()
    return daily, pd.DataFrame(log)


def run_both(d, meetings, start, end, signals=None):
    return {name: run_fund(d, meetings, v["sizing"], v["stop"], start, end, signals)
            for name, v in VERSIONS.items()}


def summary(results):
    out = {}
    for name, (daily, log) in results.items():
        r = daily["pnl"] / NAV
        equity = daily["equity"]
        dd = equity / equity.cummax() - 1
        years = len(daily) / 252
        out[name] = {
            "return_%": 100 * (equity.iloc[-1] / NAV - 1),
            "return_per_year_%": 100 * (equity.iloc[-1] / NAV - 1) / years,
            "volatility_%": 100 * r.std() * np.sqrt(252),
            "sharpe": np.sqrt(252) * r.mean() / r.std(),
            "max_drawdown_%": 100 * dd.min(),
            "stops_hit": int(log["action"].str.startswith("STOP").sum()) if len(log) else 0,
        }
    return pd.DataFrame(out).T.round(2)
