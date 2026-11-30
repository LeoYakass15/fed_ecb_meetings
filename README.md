# Yakass Investment Management: Trading the Fed / ECB Divergence

**The setup.** I run a made-up global macro hedge fund, *Yakass Investment Management*,
with $100m. The fund's idea: **when the Fed becomes more hawkish than the ECB, EUR/USD
falls**, and the other way round. Central bank meetings are where this view gets tested,
so the fund reviews the trade after every Fed and ECB meeting.

The case follows the process a macro fund goes through before putting money on a trade:

1. **Evidence**: do Fed and ECB meetings really move EUR/USD, and in which direction?
2. **Signal**: a simple rule that turns the view into a position (and one idea I reject).
3. **Story on real data**: Yakass in 2022 (the trade works) and in 2019 (the thesis breaks),
   with two versions of the fund that take the same signal but handle risk differently.
4. **Today, 29 October 2026, with real Bloomberg screens**: what the market prices, which
   instrument, how big, what happens at the December meetings, and the final decision.
5. **V2, with AI**: a language model (FOMC-RoBERTa) reads 97,000 sentences of Fed and ECB texts
   since 2004, scores them hawkish or dovish, and I trade the Fed / ECB divergence with words
   instead of yields. See [part 5](#5-v2-reading-the-fed-and-the-ecb-with-ai).

The one-page note to the risk committee is in [TRADE_MEMO.md](TRADE_MEMO.md).

**Real data**: EUR/USD, US 2Y yield and Fed rate (FRED), euro 2Y yield (AAA curve, close to the
German 2Y) and ECB deposit rate (ECB Data Portal), daily, 2015 to 23 October 2026. 97 Fed and
98 ECB meetings, typed from the central bank calendars and checked against the data (each of
the 57 rate changes since 2015 falls on one of these dates). Bloomberg screens of 29 October 2026:
WIRP (market pricing of each meeting), FRD (EUR/USD forwards), OVDV (EUR/USD volatilities).
**Made up**: the fund, its $100m and its risk rules.

![Rates and spread](results/01_rates_and_spread.png)

## 1. Evidence: meetings move EUR/USD, through rate surprises

The market already prices the decision before the meeting. What moves prices is the part it did
not expect. With daily data, a simple measure of that **surprise** is the change in the bank's own
2Y yield on the meeting day (up = more hawkish than expected). Timing matters: the FRED EUR/USD
rate is taken at noon in New York, before the Fed (2pm) but after the ECB (7:45am New York).

| | EUR/USD, average move | Own 2Y yield, average move |
|---|---|---|
| Normal day | 0.35% | 2.1bp (euro) / 3.2bp (US) |
| ECB meeting | 0.53% (**x1.5**) | 3.4bp (**x1.6**) |
| Fed meeting | 0.59% (**x1.7**) | 5.5bp (**x1.7**) |

| | EUR/USD per +10bp of 2Y surprise | Correlation |
|---|---|---|
| Fed | **-0.48%** (hawkish Fed = stronger dollar) | -0.46 |
| ECB | **+0.40%** (hawkish ECB = stronger euro) | +0.27 |

![Meeting days](results/02_meeting_day_moves.png)
![Surprise reaction](results/03_surprise_reaction.png)

**Takeaway for Yakass:** the link exists and has the right sign, but it is much cleaner for the
Fed than for the ECB. On ECB days, EUR/USD also reacts to the press conference (tone, balance
sheet, Italian spreads), not only to rates. Keep that in mind when choosing the instrument (step 4).

## 2. The signal

**Rejected idea: follow the surprise.** After a surprise of more than 5bp, trade EUR/USD in its
direction from the next day for 10 days. Over 60 trades it loses $1.7m on $10m, and **88% of
random coin flips on the same dates do better**. EUR/USD prices the surprise within the day, so
reacting the next morning is too late.

![Follow the surprise](results/04_follow_the_surprise.png)

**The signal Yakass uses: policy divergence.** The day after every Fed or ECB meeting, look at the
US - euro 2Y spread over the last 3 months:
- spread up more than 10bp: the Fed is getting more hawkish than the ECB, so **short EUR/USD**
- spread down more than 10bp: **long EUR/USD**
- otherwise: flat

The position is kept until the next meeting (about 16 reviews a year). P&L includes the carry of
the FX forward and 1bp of cost per trade.

| Divergence signal, $10m, 2015-2026 | |
|---|---|
| Total P&L | +$1.31m (about 1.1% of notional a year) |
| Sharpe | 0.17 |
| Max drawdown | -$1.36m |
| Winning trades | 47% (but the winners are bigger: a trend trade) |

![Divergence signal](results/05_divergence_signal.png)

The Sharpe stays between 0.17 and 0.31 with a 1- or 3-month lookback and a 0 to 25bp band (one
exception), and falls to about 0 with a 6-month lookback (`results/divergence_sensitivity.csv`).
The signal is **weak but real**. Alone it would not justify a big position, which is the whole point
of the next step.

## 3. The story: two versions of Yakass

Both versions follow exactly the same signal. Only the risk policy changes:

| | Yakass disciplined | Yakass aggressive |
|---|---|---|
| Size | on volatility: a normal 1-month move (1 s.d.) = 1% of the fund, so about $30-80m | always $200m (2x the fund) |
| Stop-loss | cut the trade if it loses 2% of the fund, then wait for the signal to change | none |

### 2022: the Fed outruns the ECB

![2022](results/06_yakass_2022.png)

Meeting by meeting, for Yakass disciplined (`results/yakass_2022_log.csv`):

| Date | After | Spread, 3m change | EUR/USD | Decision |
|---|---|---|---|---|
| 29 Oct 2021 | ECB | +16bp | 1.1552 | **sell EUR/USD $77m**: the Fed is about to taper, the ECB does not move |
| Nov 2021 to May 2022 | 9 meetings | +17 to +98bp | 1.15 to 1.05 | keep: the Fed hikes, the ECB is still at -0.5% |
| 10 Jun 2022 | ECB | -10bp | 1.0521 | **flip: buy $39m**: the ECB announces its first hike |
| 22 Jul 2022 | ECB | -6bp | 1.0225 | close, go flat |
| 28 Jul 2022 | Fed | +18bp | 1.0163 | sell $35m: second 75bp hike from the Fed |
| 28 Oct 2022 | ECB | -19bp | 0.9934 | flip: buy $32m: the ECB hikes 75bp twice |
| 15 Dec 2022 | Fed | -22bp | 1.0638 | buy $30m: the Fed slows to 50bp |

The first trade made about 7.5% of the fund: the whole story of 2022 is in that one position. The
June flip came too early (EUR/USD went below parity in the summer) but it was small.

| Oct 2021 to Dec 2022 | Disciplined | Aggressive |
|---|---|---|
| Return | +6.8% | **+15.9%** |
| Worst drawdown | -2.7% | -10.3% |
| Sharpe | 1.10 | 0.77 |

In a good year the aggressive fund looks like the genius: it made more than twice as much,
and it was up 25% at the peak in September 2022.

### 2019: the thesis breaks

![2019](results/07_yakass_2019.png)

In January 2019 the Fed stops hiking and the spread starts to fall: the signal says **buy EUR/USD**.
Yakass disciplined buys $55m at 1.1407 on 25 January. But the ECB also turns dovish (new cheap
loans to banks in March, rate cut in September), Europe slows down and the dollar keeps rising.
The divergence was real, but it was not the thing driving EUR/USD.

- **24 July 2019**: the trade has lost 2% of the fund. **Stop-loss: Yakass cuts at 1.1141.**
- July and September meetings: the signal still says buy, but Yakass stays flat because it was
  stopped out on the same signal. It only re-enters in October, once the signal has changed.

| 2019 | Disciplined | Aggressive |
|---|---|---|
| Return | -1.5% | **-7.7%** |
| Worst drawdown | -3.0% | -12.3% |

### Over 2015-2026: same signal, very different funds

![2015-2026](results/08_yakass_2015_2026.png)

| 2015-2026 | Disciplined | Aggressive |
|---|---|---|
| Return per year | +0.4% | +1.4% |
| Volatility | 3.0% | 13.0% |
| Sharpe | 0.13 | 0.11 |
| Worst drawdown | **-6.4%** | **-23.4%** |
| Worst year | -4.8% (2020) | -13.0% (2015) |

The aggressive fund makes more money in total, but it is 4 times more volatile for the same
Sharpe, and it was down 23%. A real fund would not survive this: investors leave after a
15-20% drawdown, and multi-strategy platforms often cut a portfolio manager after a loss of around 5% to 7%.
**The signal decides the direction. The risk policy decides whether the fund is still alive to use it.**

## 4. Today: 29 October 2026, real Bloomberg data

### What the market prices (WIRP)

![WIRP](results/09_wirp_today.png)

| Meeting | Fed priced (cumulative) | ECB priced (cumulative) | Divergence |
|---|---|---|---|
| December 2026 | +20bp (80% chance of a hike) | +21bp (84%) | -1bp |
| March 2027 | +43bp | +41bp | +2bp |
| September 2027 | +63bp | +64bp | -1bp |

Both banks hiked this year (Fed to 4.00%, ECB to 2.50%) and the market expects **about 2.5 more hikes
from each one over the next year**. So the market prices **no divergence at all**. Two consequences:
- if Yakass simply agrees with the market, there is no trade;
- the backtest signal says short EUR/USD (the spread is up 15bp in 3 months), so the fund needs a
  **view that differs from the market**. Yakass's view (the assumption of this exercise): **the ECB will not deliver all
  its hikes**, because European growth is weaker, while the Fed will.

### Three ways to trade the view

Each one is sized so that Yakass loses at most about $1m (1% of the fund):

| | a) Short EUR/USD 3M forward | b) EUR/USD 3M put spread | c) Pay US / receive euro 1Y OIS |
|---|---|---|---|
| Size | $29m | EUR 127m | $23k per bp |
| Entry | forward 1.1206 | buy 1.1206 put (vol 6.02%), sell 1.0970 put (vol 6.52%) | 1Y-ahead rates priced: Fed 4.51%, ECB 3.08% |
| Max loss | stop at 1.1592 | premium: 0.70% of notional = $1.0m | stop at 43bp against |
| Carry | **+1.54% a year** (Fed rate above ECB rate) | negative (time decay) | small |

The put spread is expensive: the 25-delta risk reversal is -0.56, so euro puts cost more than euro
calls and the put Yakass needs is the expensive one.

### Scenarios for the Fed (9 December) and the ECB (17 December)

Surprise = what happens - what is priced. EUR/USD moves with the betas of step 1.

| Scenario | Market odds | a) Forward | b) Put spread | c) OIS spread |
|---|---|---|---|---|
| 1. Both hike (as priced) | 67% | +$100k | +$14k | +$27k |
| 2. ECB skips, Fed hikes (**Yakass view**) | 13% | +$390k | +$621k | +$602k |
| 3. Fed skips, ECB hikes | 17% | -$248k | -$553k | -$548k |
| 4. Both skip | 3% | +$42k | -$97k | +$27k |
| 5. Dollar falls for other reasons (+3%) | ? | **-$797k** | **-$933k** | **$0** |
| Expected P&L at the market's odds | | +$74k (carry) | -$11k | $0 |

![Scenarios](results/10_scenarios_today.png)

What the table says:
- At the market's own odds, the OIS trade is worth exactly zero, as it should be. Yakass only makes
  money if its view (scenario 2) is more likely than the 13% the market gives it.
- The OIS spread is the **purest** way to trade the view: it wins in scenario 2 and does not care
  about scenario 5. That scenario is not theoretical: it is what made the divergence trade lose at the
  end of 2020, in mid-2025 and in 2026.
- The forward wins less in scenario 2 (the ECB link to EUR/USD is weak), but it earns carry and it
  is what the backtest signal says.
- The put spread costs the most for the same result.

### Decision

**Yakass enters, as a relative value rates trade first and an FX trade second:**
- **Pay US / receive euro 1Y OIS, $23k per bp**, stop at 43bp against ($1m).
- **Short EUR/USD 3M forward, $15m (half size)**, stop at 1.1592 ($0.5m), for the carry and the signal.
- No put spread: too expensive.

Total risk: $1.5m (1.5% of the fund). In the December scenarios the book makes +$797k if Yakass
is right, loses -$672k if the Fed skips instead, and loses -$399k if the dollar falls on its own.
Review after the Fed on 9 December and the ECB on 17 December, as for every meeting.

## 5. V2: reading the Fed and the ECB with AI

Parts 1 to 4 only look at **prices**: the 2Y yield tells me what the market thinks. But central banks
also move markets with **words**: "further tightening may be needed", "we stand ready to act". In
V2 I want to know if an AI model can read these words, turn them into a number, and give Yakass a
signal that prices do not already give.

### How I use AI, step by step

**Step 1: get the texts (Python, free, public websites).**
`scripts/download_texts.py` downloads every text since 2004 from federalreserve.gov and ecb.europa.eu:

| | Fed | ECB |
|---|---|---|
| Decision day | 187 FOMC statements | 227 monetary policy statements (with the press conference Q&A) |
| A few weeks later | 182 FOMC minutes | 98 accounts of the meeting (since 2015) |
| Between meetings | 358 speeches by the Chair | 959 speeches by the President and the chief economist |

**Step 2: cut the texts into sentences and keep the ones about policy.** A speech also talks
about payments or football. I keep the sentences that contain words like *inflation, interest rate,
labour market, growth, tighten, accommodative* (`meetings/texts.py`). For speeches I keep the first
20 of these sentences. Total: **96,913 sentences**.

**Step 3: an AI model reads each sentence and says hawkish, dovish or neutral.**
I use **FOMC-RoBERTa**, from the paper *Trillion Dollar Words* (Shah, Paturi and Chava, ACL 2023):

- **RoBERTa** is a language model (a "transformer", the same family as ChatGPT or Claude, but much
  smaller: 355 million parameters). It was first trained on a lot of English text to understand
  the language.
- The authors then **fine-tuned** it: they labelled thousands of FOMC sentences by hand
  (hawkish / dovish / neutral) and trained the model to give the same answer.
- **Why not FinBERT?** FinBERT measures if a sentence is positive or negative for a company. That is
  the wrong question here: "inflation is too high" is negative, but it is **hawkish**. I need a
  model trained on central bank language.
- It runs **on my laptop, for free**, with the `transformers` library (`meetings/tone.py`). On a
  normal 4-core CPU it reads about 12 sentences per second, so about 2 hours for everything.
  The scores are saved in `data/tone/sentence_scores.csv`, so this runs only once.

Example: the 6 policy sentences of the FOMC statement of 28 October 2026, as the model reads them:

| Sentence | Model says | P(hawkish) |
|---|---|---|
| Economic activity is expanding at a strong pace. | hawkish | 0.98 |
| Productivity growth is strong, and capital investment is robust. | hawkish | 0.73 |
| Job gains have kept pace with the workforce, and the unemployment rate has changed little. | neutral | 0.00 |
| The accumulation of more information will help the Committee determine the policy stance... | neutral | 0.01 |
| The Committee will deliver price stability. | hawkish | 1.00 |
| (...) Hammack, who preferred to raise the target range (...) by 1/4 percentage point. | hawkish | 1.00 |

**Step 4: from sentences to one number.** For each text:
**tone = share of hawkish sentences - share of dovish sentences**, between -1 and +1.
For the statement above: 4 hawkish, 0 dovish, 2 neutral, so tone = +0.67.
The **tone surprise** is the change of tone vs the previous statement of the same bank.

### Does the model understand anything? Check against what the banks did

Before trading on it, I check that the number means something.

![Tone by decision](results/12_tone_by_decision.png)

| Average statement tone | Fed | ECB |
|---|---|---|
| Rate cut | -0.11 | -0.07 |
| No change | -0.15 | +0.06 |
| Rate hike | **+0.43** | **+0.33** |

Hikes come with a clearly hawkish tone, cuts with a dovish one. The Fed "no change" is low because
it includes 2009-2015 and 2020-2021, years at 0% where the Fed held rates and kept saying it would
keep them low for a long time: the model reads that correctly as dovish. The tone today also has a
correlation of 0.34 (ECB) and 0.19 (Fed) with the rate change of the next 6 months.

![Tone history](results/11_tone_history.png)

The 90-day tone index (all scored sentences of the last 90 days: statements, minutes, speeches)
follows the cycles: hawkish in 2005-2007 and 2022, very dovish in 2009 and 2020, and it turns
**before** the rates move (ECB in 2021, Fed in 2019 and 2024).

### Do words move markets?

On each meeting day I regress the market move on the tone surprise, **controlling for the rate
decision itself**: what is left is the effect of words.

| Move for +0.1 of tone surprise | all meetings | t-stat | meetings with no rate change | t-stat |
|---|---|---|---|---|
| Fed: US 2Y | +0.8bp | 2.8 | +0.6bp | 1.8 |
| Fed: US 10Y | +0.6bp | 2.8 | +0.7bp | 2.5 |
| Fed: EUR/USD | -0.01% | -0.3 | -0.02% | -0.4 |
| ECB: euro 2Y | +0.7bp | 2.2 | +0.9bp | 2.6 |
| ECB: euro 10Y | +0.7bp | 2.6 | +0.8bp | 2.9 |
| ECB: EUR/USD | +0.09% | 1.7 | +0.09% | 1.7 |

![Tone reaction](results/13_tone_reaction.png)

A more hawkish statement pushes yields up, even when rates do not change: the market listens to the
words. The effect is small (the R² is 2 to 5%: most of the move comes from other things), and it
shows in rates more than in EUR/USD. For the ECB, a hawkish tone lifts the euro a little (t = 1.7);
for the Fed I find nothing on EUR/USD with daily data.

### The trading rule: the V1 trade with words instead of yields

Same process as the V1, only the signal changes:

- every day, a **tone gap** = Fed tone index - ECB tone index;
- the day after each Fed or ECB meeting, if the tone gap rose by more than 0.05 over 3 months (the
  Fed sounds more hawkish than the ECB), **short EUR/USD**; if it fell by more than 0.05, **long**;
  otherwise flat. Only texts already published are used (no look-ahead).
- I also test **"V1 + V2 agree"**: trade only when yields and words point the same way.

2005-2026, $10m on EUR/USD, with carry and costs:

| | V1 yields (2Y spread) | V2 words (tone gap) | V1 + V2 agree |
|---|---|---|---|
| P&L per year | $136k | $138k | $74k |
| Sharpe | 0.18 | 0.19 | 0.14 |
| Max drawdown | -$2.2m | -$3.1m | -$1.9m |
| Time in the market | 72% | 63% | 31% |

![Yields vs words](results/14_yields_vs_words.png)

In the Yakass disciplined fund ($100m, volatility sizing, 2% stop):

| | V1 yields | V2 words | V1 + V2 agree |
|---|---|---|---|
| Return per year | 0.71% | 0.59% | 0.48% |
| Sharpe | 0.23 | 0.21 | 0.23 |
| Max drawdown | -7.0% | -7.0% | **-4.5%** |
| Stops hit | 6 | 5 | **1** |

What I learn:

- **Words alone work about as well as yields** (Sharpe 0.19 vs 0.18), and the two P&Ls are only
  0.17 correlated: the model gives **different information**, not a copy of the 2Y spread.
- Words made money when yields failed (2008: +$2.4m, the ECB still sounded hawkish while the Fed
  was cutting) and lost when yields worked (2009: -$2.2m).
- **Trading only when both agree** keeps the same Sharpe in the fund with a much smaller drawdown
  and only one stop in 21 years. For a fund, this is the most useful result: the AI signal is a
  **filter** that removes bad trades, not a new money machine.
- Robustness: I chose 3 months and 0.05 before running the test (same as the V1). Out of 12 other
  settings, 11 have a positive Sharpe (0.15 to 0.40, `results/14_tone_sensitivity.csv`).
  Still, a Sharpe of 0.2 is weak: it is a small edge, not proof.
- **Today**: the tone index is +0.41 for the Fed and +0.39 for the ECB: both sound hawkish, the gap
  is small. After the ECB of 29 October both rules are **flat**, like the V1.

### The paid option I did not run: a large language model (Claude)

A small model like FOMC-RoBERTa reads one sentence at a time and does not know the context. A large
language model (LLM) reads the whole statement, understands "the Committee will remain patient"
in context, and can explain its score.

`meetings/llm_claude.py` sends each statement to **Claude Opus 5.5** (Anthropic API) with a clear
prompt and a fixed JSON format: `{"tone": -1 to +1, "key_sentence": ..., "reason": ...}`. It uses
the **Batch API** (half price, results within 24h) and checks the cost before sending anything.

**I did not run it**: it needs an API key and every call is paid. `estimate_cost()` gives, in batch:
about **$6 with Opus 5.5** for the 417 statements since 2004 (about $14 with the minutes and
accounts too), and **under $0.50 with Haiku 5.5**. The code is
off by default (`really_pay=False`). The natural next step would be to compare the two models on
the same statements: does the big model find a better signal, and is it worth the cost?

## How to run it

```bash
pip install -r requirements.txt
python scripts/download_data.py   # optional: refresh data/market_data.csv
python run_analysis.py            # prints every table, saves charts and CSVs in results/
pytest                            # 10 checks: trade logic, P&L, stop-loss, option pricer, text tools
```

V2 (AI part), one time only, then the results:

```bash
python scripts/download_texts.py       # Fed and ECB texts since 2004 -> data/texts/ (about 30 min)
python scripts/download_data_long.py   # market data 2004-2026 with 10Y yields -> data/market_data_long.csv
python score_texts.py                  # FOMC-RoBERTa reads every sentence (about 2h on a laptop CPU)
python run_nlp.py                      # checks, event study, trading rule -> results/11 to 14
```

The raw texts (30 MB) are not on GitHub. The scored sentences are: `data/tone/scored_sentences.csv.gz`
(every sentence, its date, its bank and the model's label), so `python run_nlp.py` works directly.

The Bloomberg files in `data/bloomberg/` are not published (licence). Without them, part 4 is skipped.

Code: `meetings/events.py` (event study), `meetings/strategies.py` (signals and backtests),
`meetings/yakass.py` (the two funds), `meetings/today.py` (WIRP, instruments, scenarios),
`meetings/plots.py` (charts). V2: `meetings/texts.py` (sentences), `meetings/tone.py` (the model),
`meetings/nlp_study.py` (checks, event study, rule), `meetings/llm_claude.py` (paid option, not run).
