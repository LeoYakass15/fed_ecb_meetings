"""Step 2 of the V2: FOMC-RoBERTa reads every policy sentence. Run: python score_texts.py

The first run downloads the model (1.4 GB) from Hugging Face. Then it runs on the CPU,
about 8 sentences per second on a 4-core laptop, so a few hours for everything.
Scores are saved every 2,000 sentences in data/tone/sentence_scores.csv: if you stop
the script, the next run starts where it stopped. At the end, everything run_nlp.py needs
is saved in data/tone/scored_sentences.csv.gz (light enough for GitHub).
"""
from meetings.texts import load_texts
from meetings.tone import save_scored, score_all

docs = load_texts()
score_all(docs)
save_scored(docs)      # light file used by run_nlp.py
