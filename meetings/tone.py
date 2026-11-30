"""The AI part: read every central bank sentence with FOMC-RoBERTa.

FOMC-RoBERTa is a RoBERTa-large model fine-tuned by Shah, Paturi and Chava
("Trillion Dollar Words", ACL 2023) on FOMC sentences labelled by hand as
dovish / hawkish / neutral. It runs on my laptop, for free, no API key.

For each sentence the model gives 3 probabilities. I keep the most likely label.
Then the tone of a text = (hawkish sentences - dovish sentences) / all sentences,
a number between -1 (fully dovish) and +1 (fully hawkish).
"""
from pathlib import Path

import pandas as pd

from meetings.texts import sentence_table

# The original model (gtfintechlab/FOMC-RoBERTa) asks for a manual access request on
# Hugging Face. This is an exact public copy of the same weights.
MODEL = "tim9510019/FOMC-RoBERTa"
LABELS = {0: "dovish", 1: "hawkish", 2: "neutral"}   # checked on test sentences

TONE = Path(__file__).resolve().parent.parent / "data" / "tone"
SCORES = TONE / "sentence_scores.csv"           # raw model output (local only, heavy)
SCORED = TONE / "scored_sentences.csv.gz"       # sentence + label + date: all run_nlp.py needs


def load_model():
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer
    torch.set_num_threads(4)
    tokenizer = AutoTokenizer.from_pretrained(MODEL)
    model = AutoModelForSequenceClassification.from_pretrained(MODEL).eval()
    return tokenizer, model


def score_sentences(sentences, tokenizer, model, batch_size=32):
    """Return a table with p_dovish, p_hawkish, p_neutral and label for each sentence."""
    import torch
    sentences = list(sentences)
    order = sorted(range(len(sentences)), key=lambda i: len(sentences[i]))  # short with short = faster
    probs = [None] * len(sentences)
    for start in range(0, len(order), batch_size):
        idx = order[start:start + batch_size]
        batch = tokenizer([sentences[i] for i in idx], padding=True, truncation=True,
                          max_length=128, return_tensors="pt")
        with torch.no_grad():
            p = torch.softmax(model(**batch).logits, dim=1).numpy()
        for i, row in zip(idx, p):
            probs[i] = row
    out = pd.DataFrame(probs, columns=[f"p_{LABELS[k]}" for k in range(3)])
    out["label"] = out[["p_dovish", "p_hawkish", "p_neutral"]].values.argmax(axis=1)
    out["label"] = out["label"].map(LABELS)
    return out


# Speeches: only the people who lead monetary policy (Fed chairs, ECB presidents and
# chief economists). Board members speak about many other things (banks, payments...).
LEADERS = ["Ben S. Bernanke", "Janet L. Yellen", "Jerome H. Powell",
           "Jean-Claude Trichet", "Mario Draghi", "Christine Lagarde",
           "Jürgen Stark", "Peter Praet", "Philip R. Lane"]


def selected_sentences(docs, max_speech_sentences=20):
    """Every policy sentence of statements, minutes and accounts; for speeches, the first
    20 policy sentences of the leaders' speeches (enough to get the tone, and CPU time is limited)."""
    sent = sentence_table(docs).merge(docs[["doc_id", "key", "kind", "speaker"]], on="doc_id")
    speech = sent["kind"] == "speech"
    keep = ~speech | (sent["speaker"].isin(LEADERS) & (sent["n"] < max_speech_sentences))
    return sent[keep]


def score_all(docs, chunk=2000):
    """Score the selected sentences and save as we go (can be stopped and restarted)."""
    TONE.mkdir(parents=True, exist_ok=True)
    sent = selected_sentences(docs)
    done = pd.read_csv(SCORES) if SCORES.exists() else pd.DataFrame(columns=["key", "n"])
    key = set(zip(done["key"], done["n"]))
    todo = sent[[(u, n) not in key for u, n in zip(sent["key"], sent["n"])]]
    todo = todo.sort_values("kind", key=lambda k: k == "speech", kind="stable")  # meetings first
    print(f"{len(sent)} sentences, {len(todo)} left to score")
    if todo.empty:
        return
    tokenizer, model = load_model()
    for start in range(0, len(todo), chunk):
        part = todo.iloc[start:start + chunk]
        res = score_sentences(part["sentence"], tokenizer, model)
        res.insert(0, "n", part["n"].values)
        res.insert(0, "key", part["key"].values)
        res.round(4).to_csv(SCORES, mode="a", header=not SCORES.exists(), index=False)
        print(f"  {start + len(part)}/{len(todo)}", flush=True)


def load_scores(docs):
    """Sentence scores joined back to the sentence text and the document."""
    sent = selected_sentences(docs).drop(columns=["kind", "speaker"])
    sent = sent.merge(docs[["doc_id", "url", "date", "bank", "kind", "speaker"]], on="doc_id")
    scores = pd.read_csv(SCORES).drop_duplicates(["key", "n"])
    return sent.merge(scores, on=["key", "n"])


def save_scored(docs):
    """One light file with every scored sentence, its label and its text (this one is on GitHub)."""
    scored = load_scores(docs)
    cols = ["doc_id", "date", "bank", "kind", "speaker", "url", "sentence",
            "label", "p_dovish", "p_hawkish", "p_neutral"]
    scored[cols].to_csv(SCORED, index=False)


def load_scored():
    return pd.read_csv(SCORED, parse_dates=["date"])


def doc_tone(scored):
    """One line per text: number of sentences, share hawkish, share dovish, tone."""
    g = scored.groupby(["doc_id", "date", "bank", "kind", "speaker", "url"])
    out = g["label"].agg(sentences="size",
                         hawkish=lambda s: (s == "hawkish").mean(),
                         dovish=lambda s: (s == "dovish").mean()).reset_index()
    out["tone"] = out["hawkish"] - out["dovish"]
    return out.sort_values("date").reset_index(drop=True)
