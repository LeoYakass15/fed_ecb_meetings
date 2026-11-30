"""Charts saved in results/. Blue = US / Fed, orange = euro / ECB."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

US, EU, THIRD, GREY, INK = "#2a78d6", "#eb6834", "#1baf7a", "#8a8984", "#52514e"
plt.rcParams.update({
    "figure.facecolor": "#fcfcfb", "axes.facecolor": "#fcfcfb", "axes.edgecolor": "#c9c8c3",
    "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK, "axes.grid": True,
    "grid.color": "#e6e5e1", "grid.linewidth": 0.6, "axes.spines.top": False,
    "axes.spines.right": False, "font.size": 9, "axes.titlesize": 10, "lines.linewidth": 1.6,
    "legend.frameon": False,
})


def _save(fig, path):
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)


def plot_rates(d, path):
    """Policy rates and 2Y yields, the 2Y spread, and EUR/USD (3 panels, one scale each)."""
    fig, ax = plt.subplots(3, 1, figsize=(10, 8.5), sharex=True)
    ax[0].plot(d.index, d["us_2y"], color=US, label="US 2Y")
    ax[0].plot(d.index, d["fed_rate"], color=US, ls="--", lw=1, label="Fed rate (upper bound)")
    ax[0].plot(d.index, d["eur_2y"], color=EU, label="Euro 2Y (AAA curve)")
    ax[0].plot(d.index, d["ecb_rate"], color=EU, ls="--", lw=1, label="ECB deposit rate")
    ax[0].set_ylabel("%")
    ax[0].set_title("Policy rates and 2-year yields")
    ax[0].legend(ncol=2, loc="upper left")
    ax[1].plot(d.index, d["spread_bp"], color=THIRD)
    ax[1].set_ylabel("bp")
    ax[1].set_title("US 2Y minus euro 2Y: the policy divergence")
    ax[2].plot(d.index, d["eurusd"], color=INK)
    ax[2].set_title("EUR/USD")
    _save(fig, path)


def plot_meeting_days(table, path):
    """Average absolute move on meeting days vs normal days."""
    fig, ax = plt.subplots(1, 2, figsize=(10, 3.8))
    banks = list(table.index)
    x = np.arange(len(banks))
    for a, (meet, norm, unit, title) in zip(ax, [
            ("eurusd_meeting_pct", "eurusd_normal_pct", "%", "EUR/USD, average absolute move"),
            ("own_2y_meeting_bp", "own_2y_normal_bp", "bp", "Own 2Y yield, average absolute move")]):
        a.bar(x - 0.2, table[norm], 0.38, color=GREY)
        a.bar(x + 0.2, table[meet], 0.38, color=[EU if b == "ECB" else US for b in banks])
        for i, b in enumerate(banks):
            a.text(i + 0.2, table.loc[b, meet], f"x{table.loc[b, meet] / table.loc[b, norm]:.1f}",
                   ha="center", va="bottom", color=INK)
        a.set_xticks(x, [f"{b}\nnormal day | meeting" for b in banks])
        a.set_ylim(0, 1.15 * table[meet].max())
        a.set_ylabel(unit)
        a.set_title(title)
    _save(fig, path)


def plot_surprise_reaction(moves, beta, path):
    """EUR/USD reaction against the 2Y surprise, one panel per bank."""
    fig, ax = plt.subplots(1, 2, figsize=(10, 4.2), sharey=True)
    for a, bank, color in zip(ax, ["Fed", "ECB"], [US, EU]):
        g = moves[moves["bank"] == bank]
        a.scatter(g["surprise_bp"], g["eurusd_reaction_pct"], s=22, color=color,
                  edgecolor="#fcfcfb", linewidth=0.8)
        slope, cut = np.polyfit(g["surprise_bp"], g["eurusd_reaction_pct"], 1)
        xs = np.linspace(g["surprise_bp"].min(), g["surprise_bp"].max(), 10)
        a.plot(xs, cut + slope * xs, color=INK, lw=1.2)
        a.axhline(0, color="#c9c8c3", lw=0.8)
        a.axvline(0, color="#c9c8c3", lw=0.8)
        a.set_title(f"{bank}: {beta.loc[bank, 'eurusd_pct_per_10bp']:+.2f}% EUR/USD per +10bp "
                    f"(corr {beta.loc[bank, 'correlation']:+.2f})")
        a.set_xlabel(f"Surprise = change of the {'US' if bank == 'Fed' else 'euro'} 2Y on the day (bp)")
    ax[0].set_ylabel("EUR/USD reaction (%)")
    _save(fig, path)


def plot_surprise_trade(pnl, real, fake, pvalue, path):
    """Cumulative P&L of 'follow the surprise' and the coin-flip test."""
    fig, ax = plt.subplots(1, 2, figsize=(10, 4), gridspec_kw={"width_ratios": [1.6, 1]})
    ax[0].plot(pnl.index, pnl["total"].cumsum() / 1e6, color=US)
    ax[0].axhline(0, color="#c9c8c3", lw=0.8)
    ax[0].set_ylabel("$m")
    ax[0].set_title("Follow the surprise, 10 days, $10m: cumulative P&L")
    ax[1].hist(fake / 1e6, bins=40, color=GREY)
    ax[1].axvline(real / 1e6, color=US, lw=2)
    ax[1].text(0.98, 0.97, f"blue line = strategy\n{pvalue:.0%} of coin flips\ndo better",
               transform=ax[1].transAxes, color=INK, va="top", ha="right")
    ax[1].set_xlabel("Spot P&L with random directions ($m)")
    ax[1].set_title("Coin-flip test (same dates)")
    _save(fig, path)


def plot_divergence(d, pos, change, pnl, path):
    """Signal, position and P&L of the divergence trade."""
    fig, ax = plt.subplots(3, 1, figsize=(10, 8.5), sharex=True,
                           gridspec_kw={"height_ratios": [1.2, 0.6, 1.2]})
    c = change[change.index >= pos.index[0]]
    ax[0].plot(c.index, c, color=THIRD)
    ax[0].axhspan(-10, 10, color="#e6e5e1")
    ax[0].set_ylabel("bp")
    ax[0].set_title("Signal: 3-month change of the US - euro 2Y spread (grey band = no trade)")
    ax[1].fill_between(pos.index, pos, step="post", color=US, lw=0)
    ax[1].set_yticks([-1, 0, 1], ["short EUR/USD", "flat", "long EUR/USD"])
    ax[1].set_title("Position (changed only the day after a Fed or ECB meeting)")
    ax[2].plot(pnl.index, pnl["total"].cumsum() / 1e6, color=US, label="Total")
    ax[2].plot(pnl.index, pnl["spot"].cumsum() / 1e6, color=INK, lw=1, ls="--", label="Spot only")
    ax[2].plot(pnl.index, pnl["carry"].cumsum() / 1e6, color=EU, lw=1, label="Carry only")
    ax[2].axhline(0, color="#c9c8c3", lw=0.8)
    ax[2].set_ylabel("$m")
    ax[2].set_title("Cumulative P&L, $10m notional")
    ax[2].legend(loc="upper left")
    _save(fig, path)


def plot_by_year(by_year, path):
    fig, ax = plt.subplots(figsize=(10, 3.5))
    ax.bar(by_year.index.astype(str), by_year / 1e3,
           color=[US if v >= 0 else EU for v in by_year], width=0.6)
    ax.axhline(0, color="#c9c8c3", lw=0.8)
    ax.set_ylabel("$k")
    ax.set_title("Divergence trade: P&L by year (blue = gain, orange = loss)")
    _save(fig, path)


# ---- Yakass story ------------------------------------------------------------
def plot_yakass_episode(d, results, title, path):
    """EUR/USD with the disciplined position, and the fund value of both versions."""
    disc_daily, disc_log = results["Yakass disciplined"]
    agg_daily, _ = results["Yakass aggressive"]
    fx = d["eurusd"].loc[disc_daily.index]
    fig, ax = plt.subplots(2, 1, figsize=(10, 7), sharex=True, gridspec_kw={"height_ratios": [1.3, 1]})
    ax[0].plot(fx.index, fx, color=INK, lw=1.3)
    pos = disc_daily["position_$m"]
    lo, hi = fx.min() * 0.995, fx.max() * 1.005
    ax[0].fill_between(fx.index, lo, hi, where=pos < 0, color=US, alpha=0.12, lw=0, step="post",
                       label="Yakass short EUR/USD")
    ax[0].fill_between(fx.index, lo, hi, where=pos > 0, color=EU, alpha=0.12, lw=0, step="post",
                       label="Yakass long EUR/USD")
    for _, r in disc_log.iterrows():
        if r["action"].startswith("STOP"):
            ax[0].scatter(r["decision_day"], r["eurusd"], s=60, color="#e34948", zorder=3,
                          edgecolor="#fcfcfb", label="stop-loss hit")
        elif r["action"] not in ("keep", "stay flat") and not r["action"].startswith("stay"):
            ax[0].scatter(r["decision_day"], r["eurusd"], s=28, color=INK, zorder=3, edgecolor="#fcfcfb")
    ax[0].set_ylim(lo, hi)
    ax[0].set_title(f"{title}: EUR/USD and the position of Yakass disciplined (dots = trades)")
    ax[0].legend(loc="best")
    for daily, name, color in [(disc_daily, "Yakass disciplined", US), (agg_daily, "Yakass aggressive", EU)]:
        ax[1].plot(daily.index, 100 * (daily["equity"] / daily["equity"].iloc[0] - 1), color=color, label=name)
    ax[1].axhline(0, color="#c9c8c3", lw=0.8)
    ax[1].set_ylabel("% of the fund")
    ax[1].set_title("Fund return")
    ax[1].legend(loc="best")
    _save(fig, path)


def plot_yakass_full(results, path):
    fig, ax = plt.subplots(figsize=(10, 4))
    for (name, (daily, _)), color in zip(results.items(), [US, EU]):
        ax.plot(daily.index, daily["equity"] / 1e6, color=color, label=name)
    ax.axhline(100, color="#c9c8c3", lw=0.8)
    ax.set_ylabel("fund value (USD m, start = 100)")
    ax.set_title("Same signal, two risk policies: fund value 2015-2026")
    ax.legend(loc="upper left")
    _save(fig, path)


# ---- Today ------------------------------------------------------------------
def plot_wirp(wirp, path):
    fig, ax = plt.subplots(figsize=(10, 4))
    for bank, color in [("Fed", US), ("ECB", EU)]:
        w = wirp[bank]
        ax.plot(w["meeting"], w["priced_bp"], color=color, marker="o", ms=5, label=f"{bank} (OIS)")
    ax.set_ylabel("cumulative hikes priced (bp)")
    ax.set_title("WIRP, 29 Oct 2026: the market prices the same hikes for the Fed and the ECB")
    ax.legend(loc="upper left")
    _save(fig, path)


def plot_scenarios(pnl, path):
    fig, ax = plt.subplots(figsize=(10, 4.5))
    names = list(pnl.index)
    y = np.arange(len(names))
    colors = [GREY, US, EU, THIRD]
    h = 0.8 / len(pnl.columns)
    for j, (col, color) in enumerate(zip(pnl.columns, colors)):
        ax.barh(y + (j - (len(pnl.columns) - 1) / 2) * h, pnl[col], h * 0.9, color=color, label=col)
    ax.set_yticks(y, names)
    ax.invert_yaxis()
    ax.axvline(0, color="#c9c8c3", lw=0.8)
    ax.set_xlabel("P&L at the end of December ($k)")
    ax.set_title("Each way to trade the view, sized to lose at most $1m, in each scenario")
    ax.legend(loc="lower right")
    _save(fig, path)


# ---- V2: the tone of the central banks (NLP) ----------------------------------
def plot_tone_history(index, d, path):
    """Tone index of each bank (90-day average of all scored sentences) vs its policy rate."""
    fig, ax = plt.subplots(3, 1, figsize=(10, 8.5), sharex=True)
    for a, bank, color, rate in [(ax[0], "Fed", US, "fed_rate"), (ax[1], "ECB", EU, "ecb_rate")]:
        a.plot(index.index, index[bank], color=color, label=f"{bank} tone (left)")
        a.axhline(0, color=GREY, lw=0.8)
        a.set_ylabel("tone: hawkish - dovish share")
        b = a.twinx()
        b.plot(d.index, d[rate], color=INK, lw=1, ls="--", label="policy rate, % (right)")
        b.grid(False)
        b.spines["right"].set_visible(True)
        a.set_title(f"{bank}: what FOMC-RoBERTa reads vs what the bank does")
        lines = a.get_lines()[:1] + b.get_lines()
        a.legend(lines, [l.get_label() for l in lines], loc="upper left")
    gap = index["Fed"] - index["ECB"]
    ax[2].plot(gap.index, gap, color=THIRD)
    ax[2].axhline(0, color=GREY, lw=0.8)
    ax[2].set_title("Tone gap: Fed tone - ECB tone (up = the Fed sounds more hawkish)")
    _save(fig, path)


def plot_tone_by_decision(by_decision, counts, path):
    fig, ax = plt.subplots(figsize=(7, 3.8))
    x = np.arange(len(by_decision.index))
    for k, (bank, color) in enumerate([("Fed", US), ("ECB", EU)]):
        ax.bar(x + (k - 0.5) * 0.38, by_decision[bank], 0.38, color=color, label=bank)
        for i, v in enumerate(by_decision[bank]):
            ax.text(x[i] + (k - 0.5) * 0.38, v, f"n={counts[bank].iloc[i]}", ha="center",
                    va="bottom" if v >= 0 else "top", color=INK, fontsize=8)
    ax.axhline(0, color=GREY, lw=0.8)
    ax.set_xticks(x, ["rate cut", "no change", "rate hike"])
    ax.set_ylabel("average tone of the statement")
    ax.set_title("Check: is the statement more hawkish when the bank hikes?")
    ax.legend()
    _save(fig, path)


def plot_tone_reaction(table, path):
    """Change of tone vs the move of the bank's own 2Y yield, meetings with no rate change."""
    fig, ax = plt.subplots(1, 2, figsize=(10, 4))
    for a, bank, color, y in [(ax[0], "Fed", US, "us_2y_bp"), (ax[1], "ECB", EU, "eur_2y_bp")]:
        g = table[(table["bank"] == bank) & (table["decision"] == "hold")]
        a.scatter(g["tone_change"], g[y], s=14, color=color, alpha=0.7)
        b, c = np.polyfit(g["tone_change"], g[y], 1)
        xs = np.linspace(g["tone_change"].min(), g["tone_change"].max(), 10)
        a.plot(xs, b * xs + c, color=INK, lw=1)
        a.axhline(0, color=GREY, lw=0.8)
        a.axvline(0, color=GREY, lw=0.8)
        a.set_xlabel("change of tone vs previous statement")
        a.set_ylabel(f"{y.split('_')[0].upper()} 2Y move on the day, bp")
        a.set_title(f"{bank}, no rate change ({len(g)} meetings): {0.1 * b:+.1f}bp per +0.1 tone")
    _save(fig, path)


def plot_rules(pnls, path):
    fig, ax = plt.subplots(figsize=(10, 4.2))
    for (name, pnl), color in zip(pnls.items(), [GREY, THIRD, INK]):
        ax.plot(pnl.index, pnl["total"].cumsum() / 1e6, color=color, label=name)
    ax.axhline(0, color=GREY, lw=0.8)
    ax.set_ylabel(r"cumulative P&L, \$m on \$10m")
    ax.set_title("Fed / ECB divergence on EUR/USD: yields (V1) vs words (V2)")
    ax.legend(loc="upper left")
    _save(fig, path)
