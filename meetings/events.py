"""Event study: how do EUR/USD and 2Y yields move around the meetings?

Timing matters with daily data:
- EUR/USD from FRED is the noon New York rate.
- The Fed decides at 2pm New York, so the EUR/USD reaction is from day t to t+1.
- The ECB decides at 13:45 Frankfurt (7:45 New York), so the reaction is from t-1 to t.
- The 2Y yields are end of day, so the meeting day change (t-1 to t) holds the decision.

The "surprise" is the change of the bank's own 2Y yield on the meeting day:
up = the bank was more hawkish than the market expected, down = more dovish.
"""
import numpy as np
import pandas as pd

OWN_2Y = {"Fed": "us_2y", "ECB": "eur_2y"}


def meeting_moves(d, meetings):
    """One row per meeting: surprise, EUR/USD reaction and the move the day before."""
    rows = []
    for _, m in meetings.iterrows():
        if m["date"] not in d.index:
            continue                       # future meeting, no data yet
        i = d.index.get_loc(m["date"])
        if i + 1 >= len(d):
            continue
        fx = d["eurusd"]
        if m["bank"] == "Fed":
            reaction = fx.iloc[i + 1] / fx.iloc[i] - 1
            before = fx.iloc[i] / fx.iloc[i - 1] - 1      # noon to noon, all before 2pm
        else:
            reaction = fx.iloc[i] / fx.iloc[i - 1] - 1
            before = fx.iloc[i - 1] / fx.iloc[i - 2] - 1
        rows.append({
            "date": m["date"], "bank": m["bank"], "note": m["note"],
            "surprise_bp": 100 * (d[OWN_2Y[m["bank"]]].iloc[i] - d[OWN_2Y[m["bank"]]].iloc[i - 1]),
            "us_2y_bp": 100 * (d["us_2y"].iloc[i] - d["us_2y"].iloc[i - 1]),
            "eur_2y_bp": 100 * (d["eur_2y"].iloc[i] - d["eur_2y"].iloc[i - 1]),
            "eurusd_reaction_pct": 100 * reaction,
            "eurusd_day_before_pct": 100 * before,
        })
    out = pd.DataFrame(rows)
    numbers = out.columns[3:]
    out[numbers] = out[numbers].round(3)
    return out


def meeting_vs_normal_days(d, moves):
    """Average absolute move on meeting days compared with all other days."""
    fx = 100 * d["eurusd"].pct_change()
    dy = 100 * d[["us_2y", "eur_2y"]].diff()
    meeting_days = set(moves["date"])
    normal = ~d.index.isin(meeting_days)
    rows = []
    for bank, g in moves.groupby("bank"):
        rows.append({
            "bank": bank,
            "meetings": len(g),
            "eurusd_meeting_pct": g["eurusd_reaction_pct"].abs().mean(),
            "eurusd_normal_pct": fx[normal].abs().mean(),
            "own_2y_meeting_bp": g["surprise_bp"].abs().mean(),
            "own_2y_normal_bp": dy.loc[normal, OWN_2Y[bank]].abs().mean(),
        })
    t = pd.DataFrame(rows).set_index("bank")
    t["eurusd_ratio"] = t["eurusd_meeting_pct"] / t["eurusd_normal_pct"]
    t["own_2y_ratio"] = t["own_2y_meeting_bp"] / t["own_2y_normal_bp"]
    return t.round(3)


def day_before_drift(moves):
    """Average EUR/USD move the day before the meeting, with a t-stat.

    This is the FX version of the pre-FOMC drift (Lucca and Moench, 2015).
    """
    out = {}
    for bank, g in moves.groupby("bank"):
        x = g["eurusd_day_before_pct"]
        out[bank] = {"mean_pct": x.mean(), "t_stat": x.mean() / (x.std() / np.sqrt(len(x))),
                     "share_up": (x > 0).mean()}
    return pd.DataFrame(out).T.round(3)


def surprise_beta(moves):
    """Slope of the EUR/USD reaction (%) on the surprise (bp): % move per 10bp of surprise."""
    out = {}
    for bank, g in moves.groupby("bank"):
        slope, _ = np.polyfit(g["surprise_bp"], g["eurusd_reaction_pct"], 1)
        corr = g["surprise_bp"].corr(g["eurusd_reaction_pct"])
        out[bank] = {"eurusd_pct_per_10bp": 10 * slope, "correlation": corr}
    return pd.DataFrame(out).T.round(3)
