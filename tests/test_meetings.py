"""Small checks on toy data. Run: pytest"""
import numpy as np
import pandas as pd

from meetings import events, strategies as st


def toy_market(n=30):
    idx = pd.bdate_range("2024-01-01", periods=n)
    return pd.DataFrame({"eurusd": 1.10, "us_2y": 4.0, "eur_2y": 2.0,
                         "fed_rate": 5.0, "ecb_rate": 4.0, "spread_bp": 200.0}, index=idx)


def test_fed_hawkish_surprise_means_short_eurusd():
    d = toy_market()
    meet = d.index[5]
    d.loc[meet:, "us_2y"] = 4.10                      # +10bp on the meeting day
    moves = events.meeting_moves(d, pd.DataFrame({"bank": ["Fed"], "date": [meet], "note": [""]}))
    assert moves["surprise_bp"].iloc[0] == 10
    trades = st.surprise_trades(d, moves)
    assert trades["sign"].iloc[0] == -1
    assert trades["entry"].iloc[0] == d.index[6]       # enters the day after


def test_ecb_hawkish_surprise_means_long_eurusd():
    d = toy_market()
    meet = d.index[5]
    d.loc[meet:, "eur_2y"] = 2.10
    moves = events.meeting_moves(d, pd.DataFrame({"bank": ["ECB"], "date": [meet], "note": [""]}))
    assert st.surprise_trades(d, moves)["sign"].iloc[0] == 1


def test_pnl_spot_carry_and_costs():
    d = toy_market(3)
    d.loc[d.index[2], "eurusd"] = 1.111               # +1% on day 3
    pos = pd.Series([0.0, 1.0, 1.0], index=d.index)  # long from day 2
    pnl = st.daily_pnl(d, pos, notional=1_000_000)
    assert np.isclose(pnl["spot"].sum(), 10_000)
    days = (d.index[2] - d.index[1]).days
    assert np.isclose(pnl["carry"].sum(), 1_000_000 * (4.0 - 5.0) / 100 * days / 360)
    assert np.isclose(pnl["costs"].sum(), -100)         # 1bp to open the position


def test_divergence_signal():
    d = toy_market(80)
    d.loc[d.index[70]:, "spread_bp"] = 230.0          # spread up 30bp: Fed more hawkish
    meetings = pd.DataFrame({"bank": ["Fed"], "date": [d.index[72]], "note": [""]})
    pos, _ = st.divergence_positions(d, meetings)
    assert pos.iloc[-1] == -1                         # short EUR/USD


def test_put_call_parity_and_25_delta_strike():
    from meetings import today
    s, k, t, v = 1.12, 1.11, 0.25, 0.06
    put = today.gk_put(s, k, t, v)
    # put-call parity with a call built from the put: C - P = S e^(-rf t) - K e^(-rd t)
    call = put + s * np.exp(-today.R_EUR * t) - k * np.exp(-today.R_USD * t)
    assert put > 0 and call > 0
    fwd = s * np.exp((today.R_USD - today.R_EUR) * t)
    k25 = today.strike_25d_put(fwd, t, v)
    d1 = (np.log(s / k25) + (today.R_USD - today.R_EUR + v ** 2 / 2) * t) / (v * np.sqrt(t))
    delta = -np.exp(-today.R_EUR * t) * today.N.cdf(-d1)
    assert abs(delta + 0.25) < 1e-6


def test_yakass_stop_loss_cuts_the_trade():
    from meetings import yakass
    d = toy_market(120)
    d["eurusd"] = 1.10
    d.loc[d.index[70]:, "spread_bp"] = 230.0          # signal: short EUR/USD
    meetings = pd.DataFrame({"bank": ["Fed"], "date": [d.index[72]], "note": [""]})
    d.loc[d.index[80]:, "eurusd"] = 1.25              # EUR/USD jumps against the short
    daily, log = yakass.run_fund(d, meetings, "fixed", 0.02, d.index[0], d.index[-1])
    assert log["action"].str.startswith("STOP").any()
    assert daily["position_$m"].iloc[-1] == 0
