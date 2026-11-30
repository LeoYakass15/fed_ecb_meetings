"""V2: read the Fed and the ECB with AI. Run: python run_nlp.py

Before (only once, takes hours on a laptop CPU):
    python scripts/download_texts.py       # statements, minutes/accounts, speeches since 2004
    python scripts/download_data_long.py   # EUR/USD, 2Y and 10Y yields, policy rates since 2004
    python score_texts.py                  # FOMC-RoBERTa reads every sentence -> data/tone/
The result of these steps is in data/tone/scored_sentences.csv.gz, so this file runs without them.

1. What the model reads: examples, and a check against what the banks then did
2. Event study: does a change of tone move the 2Y, the 10Y and EUR/USD?
3. Trading rule: Fed / ECB divergence with words (V2) vs with yields (V1), Yakass fund
"""
import os

import pandas as pd

from meetings import nlp_study as nlp, plots, strategies as st, yakass
from meetings.tone import doc_tone, load_scored

OUT = "results"
START = "2005-06-01"     # first date with 3 months of tone index and 3 months of history
pd.set_option("display.width", 200)
pd.set_option("display.max_colwidth", 110)
pd.set_option("display.max_columns", None)
pd.set_option("display.float_format", lambda x: f"{x:,.3f}")
os.makedirs(OUT, exist_ok=True)

scored = load_scored()
tones = doc_tone(scored)
d = nlp.load_market_long()
print(f"Texts: {scored['doc_id'].nunique()}  |  sentences scored: {len(scored):,}  |  market data "
      f"{d.index[0]:%Y-%m-%d} to {d.index[-1]:%Y-%m-%d}")
print(tones.groupby(["bank", "kind"]).agg(texts=("tone", "size"), sentences=("sentences", "sum"),
                                         average_tone=("tone", "mean")))

# ---- 1. What the model reads -------------------------------------------------
print("\n== 1. What FOMC-RoBERTa reads ==")
examples = nlp.example_sentences(scored)
examples.to_csv(f"{OUT}/11_example_sentences.csv", index=False)
print(examples[["date", "bank", "label", "sentence"]].to_string(index=False))
print("\nShare of sentences per label:")
print(scored.groupby("bank")["label"].value_counts(normalize=True).unstack().round(3))

table = nlp.meeting_table(d, tones)
by_decision, counts, corr = nlp.check_model(table)
print("\nAverage statement tone by decision:")
print(by_decision)
print("\nCorrelation of the statement tone with the rate change of the next 6 months:")
print(corr)
table.to_csv(f"{OUT}/12_meeting_tone.csv", index=False)
index = nlp.tone_index(scored)
index.round(4).to_csv(f"{OUT}/tone_index.csv")
plots.plot_tone_history(index, d, f"{OUT}/11_tone_history.png")
plots.plot_tone_by_decision(by_decision, counts, f"{OUT}/12_tone_by_decision.png")

# ---- 2. Event study ------------------------------------------------------------
print("\n== 2. Market move on the meeting day per +0.1 of tone (bp, or % for EUR/USD) ==")
all_meetings = nlp.reaction_betas(table)
holds = nlp.reaction_betas(table, holds_only=True)
print("All meetings, controlling for the rate decision:")
print(all_meetings.to_string(index=False))
print("\nMeetings with no rate change (only words can surprise):")
print(holds.to_string(index=False))
pd.concat([all_meetings.assign(sample="all"), holds.assign(sample="holds")]).to_csv(
    f"{OUT}/13_tone_reaction.csv", index=False)
plots.plot_tone_reaction(table, f"{OUT}/13_tone_reaction.png")

# ---- 3. Trading rule -----------------------------------------------------------
print("\n== 3. Divergence trade, $10m on EUR/USD, from", START, "==")
meetings = table[["date", "bank"]]
stats, pnls, rules = nlp.compare_rules(d, meetings, index, START)
print(stats)
stats.to_csv(f"{OUT}/14_rules_compared.csv")
plots.plot_rules(pnls, f"{OUT}/14_yields_vs_words.png")
by_year = pd.DataFrame({k: st.pnl_by_year(v) for k, v in pnls.items()})
by_year.to_csv(f"{OUT}/14_rules_by_year.csv")
print("\nP&L by year ($):")
print(by_year.to_string(float_format=lambda x: f"{x:,.0f}"))

sens = nlp.sensitivity(d, meetings, index, START)
sens.to_csv(f"{OUT}/14_tone_sensitivity.csv", index=False)
print("\nTone rule, other settings (sharpe):")
print(sens.pivot(index="lookback_days", columns="band", values="sharpe"))

print("\nYakass disciplined fund ($100m, vol sizing, 2% stop):")
rows = {}
for name, sig in rules.items():
    res = yakass.run_fund(d, meetings, "vol", yakass.STOP, START, f"{d.index[-1]:%Y-%m-%d}",
                          signals=(sig, pd.Series(0.0, index=d.index)))
    rows[name] = yakass.summary({name: res}).iloc[0]
fund = pd.DataFrame(rows).T
print(fund)
fund.to_csv(f"{OUT}/14_yakass_words_vs_yields.csv")

print("\nToday: tone index on", f"{index.index[-1]:%d %b %Y}")
print(index.tail(1).round(3))
