"""Download what the Fed and the ECB said, from their websites, into data/texts/.

Run from the project folder: python scripts/download_texts.py   (about 1 hour, polite pace)

Six kinds of texts, January 2004 to today:
  Fed statement   FOMC statement, published at 2pm on the decision day
  Fed minutes     FOMC minutes, published 3 weeks after the decision
  Fed speech      speeches by Board members (Chair, Vice Chair, Governors), since 2006
  ECB statement   press conference: introductory statement + questions and answers
  ECB accounts    account of the meeting, published about 4 weeks later, since 2015
  ECB speech      speeches by Executive Board members (the ECB publishes them all in one file)
Each output file has: date, bank, kind, speaker, title, url, text.
"""
import html
import json
import re
import time
from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup

OUT = Path("data/texts")
START = "2004-01-01"
FED = "https://www.federalreserve.gov"
ECB = "https://www.ecb.europa.eu"
session = requests.Session()
session.headers["User-Agent"] = "Mozilla/5.0 (student research project)"


def get(url, tries=3):
    for i in range(tries):
        try:
            r = session.get(url, timeout=60)
            if r.status_code == 200:
                time.sleep(0.2)                       # be polite with public servers
                return r
            if r.status_code == 404:
                return None
        except requests.RequestException:
            pass
        time.sleep(2 * (i + 1))
    return None


def clean(text):
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def fed_page_text(url):
    r = get(url)
    if r is None:
        return None
    soup = BeautifulSoup(r.text, "lxml")
    box = soup.find("div", id="article") or soup.find("div", id="content") or soup.body
    for tag in box.find_all(["script", "style"]):
        tag.decompose()
    return clean(box.get_text(" "))


def ecb_page_text(url):
    r = get(url)
    if r is None:
        return None
    r.encoding = "utf-8"
    soup = BeautifulSoup(r.text, "lxml")
    box = soup.find("main") or soup.body
    for tag in box.find_all(["script", "style"]):
        tag.decompose()
    text = clean(box.get_text(" "))
    return text.split(" CONTACT European Central Bank")[0]


def save(rows, name):
    df = pd.DataFrame(rows).sort_values("date")
    df.to_csv(OUT / f"{name}.csv.gz", index=False)
    print(f"{name}: {len(df)} texts")


# ---- Fed: statements and minutes, from the FOMC calendar pages ---------------
def fomc_dates():
    """Decision dates of the scheduled FOMC meetings since 2004."""
    dates = set()
    pages = [f"{FED}/monetarypolicy/fomchistorical{y}.htm" for y in range(2004, 2021)]
    pages.append(f"{FED}/monetarypolicy/fomccalendars.htm")
    for page in pages:
        r = get(page)
        if r is None:
            continue
        # the pages link to the statement, the minutes or the agenda of each meeting
        pattern = r"monetary/\d{4}/(\d{8})/|monetary(\d{8})a\.htm|fomcminutes(\d{8})\.htm|FOMC(\d{8})Agenda"
        for groups in re.findall(pattern, r.text):
            dates.add(next(g for g in groups if g))
    return sorted(d for d in dates if d >= START.replace("-", ""))


def fed_statement_url(d):
    if d < "20060101":
        return f"{FED}/boarddocs/press/monetary/{d[:4]}/{d}/default.htm"
    return f"{FED}/newsevents/pressreleases/monetary{d}a.htm"


def fed_minutes_url(d):
    return [f"{FED}/monetarypolicy/fomcminutes{d}.htm", f"{FED}/fomc/minutes/{d}.htm"]


def download_fed_meetings():
    statements, minutes = [], []
    today = pd.Timestamp.today()
    for d in fomc_dates():
        day = pd.Timestamp(d)
        url = fed_statement_url(d)
        text = fed_page_text(url)
        if text:
            statements.append({"date": day.date(), "bank": "Fed", "kind": "statement", "speaker": "FOMC",
                               "title": "FOMC statement", "url": url, "text": text})
        if day + pd.Timedelta(days=21) > today:
            continue
        for url in fed_minutes_url(d):
            text = fed_page_text(url)
            if text:
                # Minutes are published three weeks after the decision
                minutes.append({"date": (day + pd.Timedelta(days=21)).date(), "bank": "Fed",
                                "kind": "minutes", "speaker": "FOMC", "title": f"Minutes of {d}",
                                "url": url, "text": text})
                break
    save(statements, "fed_statements")
    save(minutes, "fed_minutes")


def download_fed_speeches():
    r = get(f"{FED}/json/ne-speeches.json")
    items = json.loads(r.content.decode("utf-8-sig"))
    rows = []
    for it in items:
        if "l" not in it:
            continue
        day = pd.to_datetime(it["d"]).date()
        url = FED + it["l"]
        text = fed_page_text(url)
        if text:
            speaker = re.sub(r"^(Chairman|Chair|Vice Chairman for Supervision|Vice Chair for Supervision|"
                             r"Vice Chairman|Vice Chair|Governor)\s+", "", it.get("s", ""))
            rows.append({"date": day, "bank": "Fed", "kind": "speech", "speaker": speaker,
                         "title": clean(it.get("t", "")), "url": url, "text": text})
    save(rows, "fed_speeches")


# ---- ECB: press conferences, accounts, speeches --------------------------------
def ecb_links(section, years):
    links = []
    for y in years:
        r = get(f"{ECB}/press/{section}/{y}/html/index_include.en.html")
        if r is None:
            continue
        for href in re.findall(r'href="([^"]*/' + section + r'/\d{4}/html/[^"]+\.en\.html)"', r.text):
            if href not in links:
                links.append(href)
    return links


def ecb_date(href, prefix):
    m = re.search(prefix + r"(\d{6})", href)
    return pd.to_datetime(m.group(1), format="%y%m%d").date() if m else None


def download_ecb_meetings():
    year_now = pd.Timestamp.today().year
    rows = []
    for href in ecb_links("press_conference/monetary-policy-statement", range(2004, year_now + 1)):
        day = ecb_date(href, "is")
        text = ecb_page_text(ECB + href) if day else None
        if text:
            rows.append({"date": day, "bank": "ECB", "kind": "statement", "speaker": "ECB President",
                         "title": "Monetary policy statement and Q&A", "url": ECB + href, "text": text})
    save(rows, "ecb_statements")
    rows = []
    for href in ecb_links("accounts", range(2015, year_now + 1)):
        day = ecb_date(href, "mg")                # the date in the link is the publication date
        text = ecb_page_text(ECB + href) if day else None
        if text:
            rows.append({"date": day, "bank": "ECB", "kind": "accounts", "speaker": "Governing Council",
                         "title": "Account of the monetary policy meeting", "url": ECB + href, "text": text})
    save(rows, "ecb_accounts")


def download_ecb_speeches():
    r = get(f"{ECB}/press/key/shared/data/all_ECB_speeches.csv")
    (OUT / "raw_ecb_speeches.csv").write_bytes(r.content)
    df = pd.read_csv(OUT / "raw_ecb_speeches.csv", sep="|", on_bad_lines="skip")
    (OUT / "raw_ecb_speeches.csv").unlink()
    df = df[df["date"] >= START].dropna(subset=["contents"])
    rows = [{"date": r["date"], "bank": "ECB", "kind": "speech", "speaker": r["speakers"],
             "title": r["title"], "url": "ECB speeches dataset", "text": clean(r["contents"])}
            for _, r in df.iterrows()]
    save(rows, "ecb_speeches")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    download_ecb_speeches()
    download_ecb_meetings()
    download_fed_meetings()
    download_fed_speeches()
