"""Yakass Investment Management: the Fed / ECB divergence trade. Run: python run_analysis.py

1. Evidence: how EUR/USD and 2Y yields move around Fed and ECB meetings (2015-2026)
2. The signal: Fed / ECB policy divergence, and why "follow the surprise" fails
3. The story: Yakass in 2022 (it works) and in 2019 (it breaks), two risk policies
4. Today (Bloomberg, 29 Oct 2026): what is priced, which instrument, scenarios, decision
Charts and tables go to results/.
"""
import os

import pandas as pd

from meetings import events, plots, strategies as st, today, yakass
from meetings.data import load_market, load_meetings

OUT = "results"
pd.set_option("display.width", 200)
pd.set_option("display.max_colwidth", 70)
pd.set_option("display.max_columns", None)
pd.set_option("display.float_format", lambda x: f"{x:,.2f}")
os.makedirs(OUT, exist_ok=True)

d = load_market()
meetings = load_meetings()
end = f"{d.index[-1]:%Y-%m-%d}"
print(f"Data: {d.index[0]:%Y-%m-%d} to {end}, "
      f"{(meetings['bank'] == 'Fed').sum()} Fed and {(meetings['bank'] == 'ECB').sum()} ECB meetings from 2015")
plots.plot_rates(d[d.index >= "2015-01-01"], f"{OUT}/01_rates_and_spread.png")

# ---- 1. Evidence: the event study ------------------------------------------
moves = events.meeting_moves(d, meetings)
size = events.meeting_vs_normal_days(d, moves)
drift = events.day_before_drift(moves)
beta = events.surprise_beta(moves)
print("\n== 1. Meeting days vs normal days ==")
print(size.T)
print("\nEUR/USD the day before the meeting:")
print(drift)
print("\nEUR/USD reaction to the 2Y surprise:")
print(beta)
moves.to_csv(f"{OUT}/meeting_moves.csv", index=False)
size.to_csv(f"{OUT}/meeting_vs_normal_days.csv")
drift.to_csv(f"{OUT}/day_before_drift.csv")
beta.to_csv(f"{OUT}/surprise_beta.csv")
plots.plot_meeting_days(size, f"{OUT}/02_meeting_day_moves.png")
plots.plot_surprise_reaction(moves, beta, f"{OUT}/03_surprise_reaction.png")

# ---- 2. The signal ------------------------------------------------------------
# 2a. Rejected idea: follow the surprise for 10 days
trades = st.surprise_trades(d, moves)
pnl1 = st.daily_pnl(d, st.positions_from_trades(d, trades))
pnl1 = pnl1[pnl1.index >= "2015-01-01"]
real, fake, pvalue = st.coin_flip_test(d, trades)
trades["pnl_$"] = st.trade_pnl(d, trades).round(0)
s1 = st.stats(pnl1)
s1["trades"] = len(trades)
s1["hit_rate_%"] = round(100 * (trades["pnl_$"] > 0).mean(), 1)
s1["coin_flips_better_%"] = round(100 * pvalue, 1)
print(f"\n== 2a. Follow the surprise ({len(trades)} trades, $10m each) ==")
print(s1)
grid1 = []
for hold in [1, 5, 10, 20]:
    for thr in [3, 5, 10]:
        t = st.surprise_trades(d, moves, threshold=thr, hold=hold)
        p = st.trade_pnl(d, t)
        grid1.append({"hold_days": hold, "threshold_bp": thr, "trades": len(t),
                      "spot_pnl_$": round(p.sum()), "hit_rate_%": round(100 * (p > 0).mean(), 1)})
grid1 = pd.DataFrame(grid1)
trades.to_csv(f"{OUT}/surprise_trades.csv", index=False)
s1.to_csv(f"{OUT}/surprise_stats.csv", header=["value"])
grid1.to_csv(f"{OUT}/surprise_sensitivity.csv", index=False)
plots.plot_surprise_trade(pnl1, real, fake, pvalue, f"{OUT}/04_follow_the_surprise.png")

# 2b. The divergence signal, $10m fixed
pos, change = st.divergence_positions(d, meetings)
pnl2 = st.daily_pnl(d, pos)
pnl2 = pnl2[pnl2.index >= pos.index[0]]
s2 = st.stats(pnl2)
s2["position_changes"] = int((pos.diff().fillna(0) != 0).sum())
by_year = st.pnl_by_year(pnl2)
print("\n== 2b. Divergence signal, $10m ==")
print(s2)
grid2 = []
for lookback in [21, 63, 126]:
    for band in [0, 10, 25]:
        p, _ = st.divergence_positions(d, meetings, lookback=lookback, band=band)
        q = st.daily_pnl(d, p)
        q = q[q.index >= p.index[0]]
        s = st.stats(q)
        grid2.append({"lookback_days": lookback, "band_bp": band, "total_pnl_$": round(s["total_pnl_$"]),
                      "sharpe": s["sharpe"], "max_drawdown_$": round(s["max_drawdown_$"])})
grid2 = pd.DataFrame(grid2)
print("\nSensitivity:")
print(grid2.to_string(index=False))
s2.to_csv(f"{OUT}/divergence_stats.csv", header=["value"])
by_year.to_csv(f"{OUT}/divergence_by_year.csv", header=["pnl_$"])
grid2.to_csv(f"{OUT}/divergence_sensitivity.csv", index=False)
plots.plot_divergence(d, pos, change, pnl2, f"{OUT}/05_divergence_signal.png")

# ---- 3. The Yakass story ------------------------------------------------------
episodes = {"2022": ("2021-10-01", "2022-12-31"), "2019": ("2019-01-01", "2019-12-31"),
            "full": ("2015-04-01", end)}
summaries = []
for label, (a, b) in episodes.items():
    res = yakass.run_both(d, meetings, a, b)
    summ = yakass.summary(res)
    summ.insert(0, "period", f"{a} to {b}")
    summaries.append(summ)
    print(f"\n== 3. Yakass, {a} to {b} ==")
    print(summ.drop(columns="period"))
    if label in ("2022", "2019"):
        log = res["Yakass disciplined"][1]
        print("\nMeeting by meeting (Yakass disciplined):")
        print(log.to_string(index=False, formatters={"eurusd": "{:.4f}".format}))
        log.to_csv(f"{OUT}/yakass_{label}_log.csv", index=False)
        n = "06" if label == "2022" else "07"
        title = "2022, the Fed outruns the ECB" if label == "2022" else "2019, the thesis breaks"
        plots.plot_yakass_episode(d, res, title, f"{OUT}/{n}_yakass_{label}.png")
    else:
        plots.plot_yakass_full(res, f"{OUT}/08_yakass_2015_2026.png")
        years = pd.DataFrame({n: 100 * r[0]["pnl"].groupby(r[0].index.year).sum() / yakass.NAV
                              for n, r in res.items()}).round(1)
        print("\nReturn by year (% of the fund):")
        print(years.T)
        years.to_csv(f"{OUT}/yakass_by_year.csv")
pd.concat(summaries).to_csv(f"{OUT}/yakass_summary.csv")

# ---- 4. Today: Bloomberg, 29 October 2026 --------------------------------------
if not today.has_bloomberg():
    print("\nNo Bloomberg files in data/bloomberg/: part 4 skipped.")
    raise SystemExit
wirp = today.load_wirp()
div = today.priced_divergence(wirp)
print("\n== 4a. What the market prices (WIRP, 29 Oct 2026) ==")
print(div.to_string(index=False))
div.to_csv(f"{OUT}/today_wirp.csv", index=False)
plots.plot_wirp(wirp, f"{OUT}/09_wirp_today.png")

print(f"\nSignal of the backtest rule on {end}: 3-month change of the spread = "
      f"{change.iloc[-1]:+.1f}bp -> {'short' if change.iloc[-1] > 10 else 'no short'} EUR/USD")

forwards = today.load_forwards()
vols = today.load_vols()
table, sizes = today.instruments(d, forwards, vols)
print("\n== 4b. Three ways to trade the view ==")
print(table.T.to_string())
table.T.to_csv(f"{OUT}/today_instruments.csv")

sc = today.scenarios(wirp, beta.loc["Fed", "eurusd_pct_per_10bp"] / 10,
                     beta.loc["ECB", "eurusd_pct_per_10bp"] / 10)
pnl = today.book_pnl(today.scenario_pnl(sc, sizes, forwards))
odds = sc["market_odds_%"].iloc[:4] / 100
expected = pnl.iloc[:4].mul(odds, axis=0).sum().round(0)
print("\n== 4c. Scenarios for the Fed (9 Dec) and the ECB (17 Dec) ==")
print(sc)
print("\nP&L at the end of December ($k):")
print(pnl)
print("\nExpected P&L with the market's own odds ($k):")
print(expected.to_string())
sc.to_csv(f"{OUT}/today_scenarios.csv")
pnl.to_csv(f"{OUT}/today_scenario_pnl.csv")
expected.to_csv(f"{OUT}/today_expected_pnl.csv", header=["expected_pnl_k$"])
plots.plot_scenarios(pnl.drop(columns="Yakass book"), f"{OUT}/10_scenarios_today.png")
