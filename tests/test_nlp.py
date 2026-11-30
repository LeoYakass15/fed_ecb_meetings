"""Checks of the V2 text tools on toy data (no model needed). Run: pytest"""
import numpy as np
import pandas as pd

from meetings import nlp_study as nlp
from meetings.texts import policy_sentences, split_sentences
from meetings.tone import doc_tone


def test_sentences_are_split_and_filtered():
    text = ("The Committee decided to raise the target range for the federal funds rate. "
            "Voting for the monetary policy action were all the members present. "
            "The weather was nice in Washington this week and everyone enjoyed it.")
    assert len(split_sentences(text)) == 3
    kept = policy_sentences(text)
    assert kept == ["The Committee decided to raise the target range for the federal funds rate."]


def test_tone_is_hawkish_minus_dovish_share():
    scored = pd.DataFrame({"doc_id": 0, "date": pd.Timestamp("2024-01-31"), "bank": "Fed",
                           "kind": "statement", "speaker": "FOMC", "url": "u",
                           "label": ["hawkish", "hawkish", "dovish", "neutral"]})
    t = doc_tone(scored).iloc[0]
    assert t["sentences"] == 4 and t["tone"] == 0.25


def test_fed_more_hawkish_than_ecb_means_short_eurusd():
    d = pd.DataFrame({"eurusd": 1.1}, index=pd.bdate_range("2024-01-01", periods=100))
    index = pd.DataFrame({"Fed": 0.0, "ECB": 0.0}, index=pd.date_range("2024-01-01", "2024-06-30"))
    index.loc["2024-03-15":, "Fed"] = 0.2                  # the Fed turns hawkish
    meet = d.index[90]
    signal, change = nlp.tone_signals(d, pd.DataFrame({"date": [meet]}), index)
    assert signal[d.index[91]] == -1                        # decided the day after
    assert signal.dropna().size == 1


def test_ols_finds_the_slope():
    x = np.arange(50.0)
    b, t, r2 = nlp.ols(3 * x + 1 + np.sin(x), x[:, None])
    assert abs(b[0] - 3) < 0.05 and r2 > 0.99
