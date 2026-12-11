"""Record market news headlines and NSE company announcements, every 2 hours.

Free news feeds only keep the latest few dozen items, so there is no free history
to back-test on. We start recording now; after a few months the model can learn how
shares react to news (matched to companies by name / NSE symbol at training time).

Saved to news/headlines_YYYY-MM.parquet (columns: time, source, title, summary, link, symbol).
Run: python -m src.news
"""
import os, re, html, glob
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
import pandas as pd
import requests

OUT_DIR = "news"
HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                         "(KHTML, like Gecko) Chrome/124.0 Safari/537.36", "Accept": "*/*"}
FEEDS = {
    "nse_announcements": "https://nsearchives.nseindia.com/content/RSS/Online_announcements.xml",
    "nse_results": "https://nsearchives.nseindia.com/content/RSS/Financial_Results.xml",
    "et_markets": "https://economictimes.indiatimes.com/markets/stocks/rssfeeds/2146842.cms",
    "et_stocks_news": "https://economictimes.indiatimes.com/markets/stocks/news/rssfeeds/2146843.cms",
    "moneycontrol_markets": "https://www.moneycontrol.com/rss/marketreports.xml",
    "moneycontrol_business": "https://www.moneycontrol.com/rss/business.xml",
    "livemint_markets": "https://www.livemint.com/rss/markets",
    "business_standard_markets": "https://www.business-standard.com/rss/markets-106.rss",
    "google_news_sensex": "https://news.google.com/rss/search?q=sensex+OR+nifty+when:1d&hl=en-IN&gl=IN&ceid=IN:en",
}
TAG = re.compile(r"<[^>]+>")


def clean(s):
    return re.sub(r"\s+", " ", html.unescape(TAG.sub(" ", s or ""))).strip()


def parse_time(s):
    try:
        t = pd.Timestamp(parsedate_to_datetime(s))
    except Exception:
        try:
            t = pd.Timestamp(s)
        except Exception:
            return pd.Timestamp.now(tz="Asia/Kolkata").tz_localize(None)
    if t.tzinfo is not None:
        t = t.tz_convert("Asia/Kolkata").tz_localize(None)
    return t


def parse_feed(text, source):
    root = ET.fromstring(text.encode() if isinstance(text, str) else text)
    rows = []
    for it in root.iter("item"):
        g = lambda k: (it.findtext(k) or "")
        title = clean(g("title"))
        if not title:
            continue
        symbol = ""
        if source.startswith("nse_"):                            # NSE titles look like "SYMBOL - Company Name"
            m = re.match(r"^([A-Z0-9&\-]+)\s*[-:]", title)
            symbol = m.group(1) if m else ""
        rows.append({"time": parse_time(g("pubDate")), "source": source, "title": title,
                     "summary": clean(g("description"))[:600], "link": g("link").strip(), "symbol": symbol})
    return rows


def fetch_all():
    rows, ok = [], []
    for name, url in FEEDS.items():
        try:
            r = requests.get(url, headers=HEADERS, timeout=30)
            r.raise_for_status()
            got = parse_feed(r.content, name)
            rows += got; ok.append(f"{name}:{len(got)}")
        except Exception as e:
            print(f"  {name}: failed ({type(e).__name__})")
    print("Feeds read:", ", ".join(ok) or "none")
    return pd.DataFrame(rows)


def save(df):
    os.makedirs(OUT_DIR, exist_ok=True)
    if df.empty:
        print("No headlines"); return
    df["month"] = df["time"].dt.strftime("%Y-%m")
    for m, part in df.groupby("month"):
        path = os.path.join(OUT_DIR, f"headlines_{m}.parquet")
        part = part.drop(columns="month")
        if os.path.exists(path):
            part = pd.concat([pd.read_parquet(path), part], ignore_index=True)
        part = part.drop_duplicates(["source", "title"], keep="first").sort_values("time")
        part.to_parquet(path, index=False)
    total = sum(len(pd.read_parquet(f, columns=["title"])) for f in glob.glob(os.path.join(OUT_DIR, "*.parquet")))
    print(f"News store: {total:,} headlines")


if __name__ == "__main__":
    save(fetch_all())
