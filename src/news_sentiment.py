"""Score recorded headlines as positive / negative / neutral with FinBERT and link them to shares.

FinBERT is a free, open-source finance language model (ProsusAI/finbert) that runs on the
GitHub computer itself - no ChatGPT, Claude or other hosted AI is used.

Matching a headline to a share:
  - NSE announcement / results feeds already carry the NSE symbol
  - other headlines: the company's name (without "Limited", "Ltd" ...) or its NSE symbol as a whole word

Saved to news/sentiment_YYYY-MM.parquet: time, source, title, ticker ("" = market-wide), positive, negative, score.
Run: python -m src.news_sentiment
"""
import os, re, glob
import numpy as np
import pandas as pd

NEWS = "news"
MODEL = "ProsusAI/finbert"
DROP = re.compile(r"\b(limited|ltd|the|company|co|corporation|corp|india|industries|enterprises|and|&)\b\.?", re.I)
COMMON = set("""THE AND FOR WITH FROM THIS THAT WILL HAVE BEEN INTO OVER MORE YEAR SALE SALES BANK BANKS GOLD OIL GAS
POWER STEEL AUTO IT TECH CASH CARE LIFE HOME BEST GOOD HIGH LOW NEW NEXT PLUS MAX ONE TOP UP DOWN WIN SBI IDEA""".split())


def aliases(universe_csv="data/universe.csv"):
    """phrase (lower case) -> ticker, and SYMBOL -> ticker."""
    if not os.path.exists(universe_csv):
        return {}, {}
    u = pd.read_csv(universe_csv)
    u = u[u["ticker"].astype(str).str.endswith(".NS")]
    names, syms = {}, {}
    for t, s, n in zip(u["ticker"], u["symbol"].astype(str), u["name"].astype(str)):
        clean = re.sub(r"\s+", " ", DROP.sub(" ", n.lower())).strip(" .,-")
        words = clean.split()
        if len(words) >= 2 or (len(words) == 1 and len(clean) >= 6):
            names.setdefault(clean, t)
        if len(s) >= 3 and s.upper() not in COMMON:
            syms[s.upper()] = t
    return names, syms


def match(title, symbol, names, syms):
    if symbol:
        t = syms.get(symbol.upper()) or (symbol.upper() + ".NS")
        return [t]
    low = " " + re.sub(r"[^a-z0-9& ]", " ", title.lower()) + " "
    found = [ph for ph in names if f" {ph} " in low]
    found = [ph for ph in found if not any(ph != o and f" {ph} " in f" {o} " for o in found)]   # "reliance power" beats "reliance"
    hits = {names[ph] for ph in found}
    for w in re.findall(r"\b[A-Z][A-Z0-9&]{2,}\b", title):
        if w in syms:
            hits.add(syms[w])
    return sorted(hits)


def scored_keys():
    keys = set()
    for f in glob.glob(os.path.join(NEWS, "sentiment_*.parquet")):
        d = pd.read_parquet(f, columns=["source", "title"])
        keys |= set(zip(d["source"], d["title"]))
    return keys


def run(batch=32):
    files = sorted(glob.glob(os.path.join(NEWS, "headlines_*.parquet")))
    if not files:
        print("No headlines recorded yet"); return
    h = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
    done = scored_keys()
    h = h[[(s, t) not in done for s, t in zip(h["source"], h["title"])]].reset_index(drop=True)
    if h.empty:
        print("All headlines already scored"); return
    from transformers import AutoTokenizer, AutoModelForSequenceClassification
    import torch
    tok = AutoTokenizer.from_pretrained(MODEL); mdl = AutoModelForSequenceClassification.from_pretrained(MODEL).eval()
    labels = [mdl.config.id2label[i].lower() for i in range(mdl.config.num_labels)]
    texts = (h["title"] + ". " + h["summary"].fillna("").str.slice(0, 300)).tolist()
    probs = []
    with torch.no_grad():
        for i in range(0, len(texts), batch):
            enc = tok(texts[i:i + batch], padding=True, truncation=True, max_length=128, return_tensors="pt")
            probs.append(torch.softmax(mdl(**enc).logits, dim=-1).numpy())
    P = np.vstack(probs)
    pos, neg = P[:, labels.index("positive")], P[:, labels.index("negative")]
    names, syms = aliases()
    rows = []
    for k, r in h.iterrows():
        tks = match(r["title"], r.get("symbol", ""), names, syms) or [""]
        for t in tks:
            rows.append({"time": r["time"], "source": r["source"], "title": r["title"], "ticker": t,
                         "positive": float(pos[k]), "negative": float(neg[k]), "score": float(pos[k] - neg[k])})
    out = pd.DataFrame(rows)
    out["month"] = pd.to_datetime(out["time"]).dt.strftime("%Y-%m")
    for m, part in out.groupby("month"):
        p = os.path.join(NEWS, f"sentiment_{m}.parquet"); part = part.drop(columns="month")
        if os.path.exists(p):
            part = pd.concat([pd.read_parquet(p), part], ignore_index=True)
        part.drop_duplicates(["source", "title", "ticker"]).sort_values("time").to_parquet(p, index=False)
    linked = (out["ticker"] != "").sum()
    print(f"Scored {len(h):,} new headlines; {linked:,} links to shares; average score {out['score'].mean():+.3f}")


def load():
    fs = sorted(glob.glob(os.path.join(NEWS, "sentiment_*.parquet")))
    return pd.concat([pd.read_parquet(f) for f in fs], ignore_index=True) if fs else pd.DataFrame()


def news_features(sent, close):
    """Per share: number of headlines and average tone over 5 and 20 days. Market-wide tone per day.
    A headline after 15:30 counts from the next trading day."""
    days = close.index
    if sent is None or sent.empty:
        return {}, {}
    s = sent.copy(); t = pd.to_datetime(s["time"])
    after = (t.dt.hour * 60 + t.dt.minute) >= 15 * 60 + 30
    pos = days.searchsorted((t.dt.normalize() + pd.to_timedelta(after.astype(int), unit="D")).values)
    s = s.assign(pos=pos)[pos < len(days)]
    s["day"] = days[s["pos"].values]
    per = s[s["ticker"] != ""].groupby(["day", "ticker"])["score"].agg(["sum", "count"])
    sm = per["sum"].unstack().reindex(index=days, columns=close.columns).fillna(0)
    ct = per["count"].unstack().reindex(index=days, columns=close.columns).fillna(0)
    mk = lambda df: (lambda: df.astype("float32"))
    feats = {}
    for n in (5, 20):
        c, v = ct.rolling(n, min_periods=1).sum(), sm.rolling(n, min_periods=1).sum()
        feats[f"news_count_{n}"] = mk(c); feats[f"news_tone_{n}"] = mk((v / c.where(c > 0)))
    mkt = s.groupby("day")["score"].mean().reindex(days)
    dated = {"news_market_tone_1": mkt.fillna(0).astype("float32"),
             "news_market_tone_5": mkt.rolling(5, min_periods=1).mean().astype("float32")}
    return feats, dated


if __name__ == "__main__":
    run()
