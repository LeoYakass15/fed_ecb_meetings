"""Load the central bank texts and cut them into sentences the model can read."""
import re
from pathlib import Path

import pandas as pd

TEXTS = Path(__file__).resolve().parent.parent / "data" / "texts"
FILES = ["fed_statements", "fed_minutes", "fed_speeches",
         "ecb_statements", "ecb_accounts", "ecb_speeches"]

# A sentence is kept only if it talks about monetary policy or the economy.
# The authors of the FOMC-RoBERTa model filter speeches the same way: most sentences
# in a speech (thanks, history, banking supervision...) say nothing about rates.
KEYWORDS = re.compile(
    r"inflation|price|interest rate|policy rate|federal funds|monetary policy|tighten|eas(e|ing)|"
    r"accommodat|restrictive|hike|rate (increase|cut)|purchase|balance sheet|asset|"
    r"labou?r market|unemployment|employment|wage|growth|economic activity|demand|output|"
    r"recession|slack|overheat|expectation|forward guidance|neutral rate|basis points",
    re.IGNORECASE)

# Lines that are not policy content (who voted, contact details, page furniture)
NOISE = re.compile(r"voting (for|against)|for (immediate )?release|media (inquiries|contact)|"
                   r"implementation note|jump to the transcript|reproduction is permitted",
                   re.IGNORECASE)


def load_texts(folder=TEXTS):
    files = [Path(folder) / f"{f}.csv.gz" for f in FILES]
    frames = [pd.read_csv(f, parse_dates=["date"]) for f in files if f.exists()]
    df = pd.concat(frames, ignore_index=True)
    df = df.dropna(subset=["text"]).sort_values("date").reset_index(drop=True)
    df["doc_id"] = df.index
    # one key per text (the ECB speeches all come from the same file, so the url is not enough)
    df["key"] = df["url"].where(~df["url"].duplicated(keep=False),
                                df["url"] + " | " + df["date"].dt.strftime("%Y-%m-%d") + " | " + df["title"].fillna(""))
    return df


def split_sentences(text):
    """Simple rule: cut after . ! or ? when a capital letter follows."""
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z“\"(])", text)
    return [p.strip() for p in parts]


def policy_sentences(text, min_words=6, max_words=80):
    out = []
    for s in split_sentences(text):
        n = len(s.split())
        if min_words <= n <= max_words and KEYWORDS.search(s) and not NOISE.search(s):
            out.append(s)
    return out


def sentence_table(docs):
    rows = []
    for _, d in docs.iterrows():
        for k, s in enumerate(policy_sentences(d["text"])):
            rows.append({"doc_id": d["doc_id"], "n": k, "sentence": s})
    return pd.DataFrame(rows)
