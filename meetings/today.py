"""Yakass today (29 October 2026): what is priced, which instrument, how big, what if.

Uses the Bloomberg screens typed in data/bloomberg/ (WIRP, FRD forwards, OVDV vols).
The thesis of the fund: "the ECB will not deliver all the hikes the market prices,
while the Fed will", so the Fed ends up more hawkish than the ECB.
"""
from pathlib import Path
from statistics import NormalDist

import numpy as np
import pandas as pd

N = NormalDist()   # standard normal: N.cdf and N.inv_cdf

BBG = Path(__file__).resolve().parent.parent / "data" / "bloomberg"
SPOT = 1.11625                 # EUR/USD mid, 29 Oct 2026 14:52
R_USD, R_EUR = 0.03954, 0.025  # deposit rates used by the Bloomberg pricer
NAV = 100_000_000
FED_RATE, ECB_RATE = 4.00, 2.50


def has_bloomberg(folder=BBG):
    return (Path(folder) / "wirp_fed_ois.csv").exists()


# ---- 1. What the market prices (WIRP) ----------------------------------------
def load_wirp(folder=BBG):
    """Cumulative hikes priced at each meeting, in bp, for the Fed and the ECB."""
    out = {}
    for bank, file in [("Fed", "wirp_fed_ois.csv"), ("ECB", "wirp_ecb_ois.csv")]:
        w = pd.read_csv(Path(folder) / file, parse_dates=["meeting"])
        w["priced_bp"] = 25 * w["cumulative_hikes"]
        w["hike_probability_%"] = 100 * w["cumulative_hikes"].diff().fillna(w["cumulative_hikes"])
        out[bank] = w
    return out


def priced_divergence(wirp):
    """Hikes priced by the Fed minus hikes priced by the ECB, meeting by meeting (bp)."""
    fed = wirp["Fed"]["priced_bp"].values
    ecb = wirp["ECB"]["priced_bp"].values
    n = min(len(fed), len(ecb))
    return pd.DataFrame({"fed_meeting": wirp["Fed"]["meeting"][:n].dt.date,
                         "ecb_meeting": wirp["ECB"]["meeting"][:n].dt.date,
                         "fed_priced_bp": fed[:n].round(1), "ecb_priced_bp": ecb[:n].round(1),
                         "divergence_bp": (fed[:n] - ecb[:n]).round(1)})


# ---- 2. Market data for the instruments ----------------------------------------
def load_forwards(folder=BBG):
    f = pd.read_csv(Path(folder) / "eurusd_forwards.csv", parse_dates=["value_date"])
    f["points_mid"] = (f["points_bid"] + f["points_ask"]) / 2
    f["forward"] = SPOT + f["points_mid"] / 10_000
    f["carry_short_%_per_year"] = 100 * (f["forward"] / SPOT - 1) * 365 / \
        (f["value_date"] - pd.Timestamp("2026-11-02")).dt.days
    return f.set_index("tenor")


def load_vols(folder=BBG):
    v = pd.read_csv(Path(folder) / "eurusd_vols.csv")
    for c in ["atm", "rr25", "bf25"]:
        v[c] = (v[f"{c}_bid"] + v[f"{c}_ask"]) / 2
    v["put25"] = v["atm"] + v["bf25"] - v["rr25"] / 2     # risk reversal = call vol - put vol
    v["call25"] = v["atm"] + v["bf25"] + v["rr25"] / 2
    return v.set_index("tenor")[["atm", "rr25", "bf25", "put25", "call25"]]


# ---- 3. Garman-Kohlhagen (Black-Scholes for FX) -----------------------------------
def gk_put(spot, strike, t, vol, rd=R_USD, rf=R_EUR):
    """EUR put / USD call, price in USD per 1 EUR."""
    if t <= 0:
        return max(strike - spot, 0.0)
    d1 = (np.log(spot / strike) + (rd - rf + vol ** 2 / 2) * t) / (vol * np.sqrt(t))
    d2 = d1 - vol * np.sqrt(t)
    return strike * np.exp(-rd * t) * N.cdf(-d2) - spot * np.exp(-rf * t) * N.cdf(-d1)


def strike_25d_put(fwd, t, vol, rf=R_EUR):
    """Strike of the 25-delta put (spot delta, premium not included)."""
    d1 = -N.inv_cdf(0.25 * np.exp(rf * t))            # solves exp(-rf t) N(-d1) = 0.25
    return fwd * np.exp(-d1 * vol * np.sqrt(t) + vol ** 2 * t / 2)


# ---- 4. The three ways to express the view -----------------------------------------
TENOR_YEARS = 0.25        # 3 months: covers the Fed (9 Dec) and the ECB (17 Dec)


def instruments(d, forwards, vols, risk=0.005, max_loss=0.01):
    """Size the three trades the same way and describe them.

    Forward and OIS: a normal 1-month move (1 s.d.) = 0.5% of the fund, stop at 1% (2 s.d.).
    Put spread: the premium, which is the most it can lose, = 1% of the fund.
    """
    t = TENOR_YEARS
    fwd = forwards.loc["3M", "forward"]
    vol = vols.loc["3M", "atm"] / 100
    # a) short EUR/USD 3M forward
    month_move = vol * np.sqrt(1 / 12)
    fwd_notional = round(risk * NAV / month_move / 1e6) * 1e6
    stop = max_loss * NAV / fwd_notional                 # move that costs 1% of the fund
    # b) EUR/USD 3M put spread: buy the at-the-money-forward put, sell the 25-delta put
    k1, v1 = fwd, vol
    v2 = vols.loc["3M", "put25"] / 100
    k2 = strike_25d_put(fwd, t, v2)
    premium = gk_put(SPOT, k1, t, v1) - gk_put(SPOT, k2, t, v2)   # USD per EUR
    ps_notional_eur = round(max_loss * NAV / premium / 1e6) * 1e6   # max loss = premium
    # c) rates: pay US 1-year OIS, receive euro 1-year OIS (DV01 matched)
    spread_vol_bp = d["spread_bp"].diff().tail(252).std() * np.sqrt(21)
    dv01 = round(risk * NAV / spread_vol_bp / 1000) * 1000
    table = pd.DataFrame({
        "a) Short EUR/USD 3M forward": {
            "size": f"${fwd_notional / 1e6:.0f}m", "entry": f"forward {fwd:.4f}",
            "max_loss": f"stop at {fwd * (1 + stop):.4f} = $1m",
            "carry": f"+{forwards.loc['3M', 'carry_short_%_per_year']:.2f}%/yr",
            "upfront_cost": "none"},
        "b) EUR/USD 3M put spread": {
            "size": f"EUR {ps_notional_eur / 1e6:.0f}m",
            "entry": f"buy {k1:.4f} put ({100 * v1:.2f}%), sell {k2:.4f} put ({100 * v2:.2f}%)",
            "max_loss": f"premium {100 * premium / SPOT:.2f}% = ${ps_notional_eur * premium / 1e6:.2f}m",
            "carry": "time decay (negative)",
            "upfront_cost": f"${ps_notional_eur * premium / 1e6:.2f}m"},
        "c) Pay US / receive euro 1Y OIS": {
            "size": f"${dv01 / 1000:.0f}k per bp on each leg",
            "entry": "Sep 2027 policy rates priced: Fed 4.51%, ECB 3.08%",
            "max_loss": f"stop at {max_loss * NAV / dv01:.0f}bp against = $1m",
            "carry": "small, ignored here",
            "upfront_cost": "none"},
    })
    sizes = {"fwd_notional": fwd_notional, "fwd": fwd, "k1": k1, "k2": k2, "v1": v1, "v2": v2,
             "premium": premium, "ps_notional_eur": ps_notional_eur, "dv01": dv01,
             "spread_vol_bp_1m": spread_vol_bp, "stop_$": max_loss * NAV}
    return table, sizes


# ---- 5. Scenarios for the December meetings -------------------------------------------
def scenarios(wirp, fed_beta, ecb_beta):
    """Fed on 9 Dec and ECB on 17 Dec: hike (as priced) or skip.

    Surprise = what happens - what is priced for that meeting (in bp of the policy rate).
    I assume the 2Y and 1Y-ahead rates move by the size of the surprise, and EUR/USD moves
    by the event-study betas (% per bp of surprise).
    """
    p_fed = 25 * wirp["Fed"]["cumulative_hikes"].iloc[0]       # 19.9bp priced for December
    p_ecb = 25 * wirp["ECB"]["cumulative_hikes"].iloc[0]       # 21.1bp
    cases = {
        "1. Both hike (as priced)": (25 - p_fed, 25 - p_ecb),
        "2. ECB skips, Fed hikes (Yakass view)": (25 - p_fed, -p_ecb),
        "3. Fed skips, ECB hikes": (-p_fed, 25 - p_ecb),
        "4. Both skip": (-p_fed, -p_ecb),
    }
    q_fed, q_ecb = p_fed / 25, p_ecb / 25                       # market hike probabilities
    odds = [q_fed * q_ecb, q_fed * (1 - q_ecb), (1 - q_fed) * q_ecb, (1 - q_fed) * (1 - q_ecb)]
    rows = []
    for (name, (s_fed, s_ecb)), p in zip(cases.items(), odds):
        rows.append({"scenario": name, "market_odds_%": 100 * p,
                     "fed_surprise_bp": s_fed, "ecb_surprise_bp": s_ecb,
                     "eurusd_move_%": fed_beta * s_fed + ecb_beta * s_ecb,
                     "spread_move_bp": s_fed - s_ecb})
    # A risk that has nothing to do with the meetings: the dollar falls on its own
    rows.append({"scenario": "5. Dollar falls for other reasons", "market_odds_%": np.nan,
                 "fed_surprise_bp": 0, "ecb_surprise_bp": 0, "eurusd_move_%": 3.0,
                 "spread_move_bp": 0})
    return pd.DataFrame(rows).set_index("scenario").round(2)


def scenario_pnl(sc, s, forwards, days=60):
    """P&L of each instrument at the end of December (about 2 months), in $k."""
    t_left = TENOR_YEARS - days / 365
    carry = forwards.loc["3M", "carry_short_%_per_year"] / 100 * days / 365
    ps_start = s["premium"]
    out = []
    for name, r in sc.iterrows():
        spot = SPOT * (1 + r["eurusd_move_%"] / 100)
        fwd_pnl = s["fwd_notional"] * (-r["eurusd_move_%"] / 100 + carry)
        fwd_pnl = max(fwd_pnl, -s["stop_$"])                        # the stop is hit
        ps_value = gk_put(spot, s["k1"], t_left, s["v1"]) - gk_put(spot, s["k2"], t_left, s["v2"])
        ps_pnl = s["ps_notional_eur"] * (ps_value - ps_start)
        ois_pnl = max(s["dv01"] * r["spread_move_bp"], -s["stop_$"])
        out.append({"scenario": name, "a) forward": fwd_pnl / 1e3, "b) put spread": ps_pnl / 1e3,
                    "c) OIS spread": ois_pnl / 1e3})
    return pd.DataFrame(out).set_index("scenario").round(0)


# ---- 6. Yakass's book ---------------------------------------------------------------
BOOK = {"a) forward": 0.5, "b) put spread": 0.0, "c) OIS spread": 1.0}   # size of each, x the table


def book_pnl(pnl, weights=BOOK):
    """P&L of the final book: full OIS spread + half-size short EUR/USD forward."""
    out = pnl.copy()
    out["Yakass book"] = sum(pnl[c] * w for c, w in weights.items())
    return out
