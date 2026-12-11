"""Phase 2: record 5-minute bars for the most traded NSE shares, every trading day.

Yahoo keeps 5-minute bars for about 60 days only, so we save them ourselves and the
history grows day by day. One file per month: intraday/5min_YYYY-MM.parquet
(columns: time, ticker, open, high, low, close, volume), committed to the repository.

Run: python -m src.intraday            (default: 800 most traded shares)
     python -m src.intraday --top 300 --days 5
"""
import os, io, glob, time, argparse
import numpy as np
import pandas as pd
import requests

OUT_DIR = "intraday"
NIFTY500_URL = "https://niftyindices.com/IndexConstituent/ind_nifty500list.csv"
HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                         "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"}


def pick_shares(top, root="data"):
    """Most traded shares by 20-day median traded value, from the saved daily prices;
    falls back to the Nifty 500 list if no saved prices are available."""
    try:
        from src import data as D
        p = D.load_prices(root)
        if p and "Close" in p and len(p["Close"].columns) > 50:
            val = (p["Close"] * p["Volume"]).tail(20).median()
            val = val[val.index.str.endswith(".NS")]          # intraday from NSE (BSE-only shares are too thin)
            picks = val.dropna().sort_values(ascending=False).head(top).index.tolist()
            print(f"Picked {len(picks)} most traded NSE shares from saved prices")
            return picks
    except Exception as e:
        print("Saved prices not usable:", e)
    txt = requests.get(NIFTY500_URL, headers=HEADERS, timeout=30).text
    df = pd.read_csv(io.StringIO(txt))
    picks = (df["Symbol"].astype(str).str.strip() + ".NS").tolist()[:top]
    print(f"Picked {len(picks)} shares from the Nifty 500 list")
    return picks


def to_long(raw, tickers):
    if raw is None or raw.empty:
        return pd.DataFrame()
    if not isinstance(raw.columns, pd.MultiIndex):
        raw.columns = pd.MultiIndex.from_product([raw.columns, tickers[:1]])
    fields = {"Open": "open", "High": "high", "Low": "low", "Close": "close", "Volume": "volume"}
    parts = []
    for f, name in fields.items():
        if f not in raw.columns.get_level_values(0):
            continue
        s = raw[f].stack(future_stack=True).rename(name)
        parts.append(s)
    df = pd.concat(parts, axis=1).dropna(subset=["close"]).reset_index()
    df.columns = ["time", "ticker"] + list(df.columns[2:])
    t = pd.to_datetime(df["time"])
    t = t.dt.tz_convert("Asia/Kolkata") if t.dt.tz is not None else t.dt.tz_localize("UTC").dt.tz_convert("Asia/Kolkata")
    df["time"] = t.dt.tz_localize(None)
    for c in ["open", "high", "low", "close", "volume"]:
        if c in df:
            df[c] = df[c].astype("float32")
    return df


def download(tickers, days, batch=50, pause=3):
    import yfinance as yf
    out, failed = [], []
    for i in range(0, len(tickers), batch):
        tk = tickers[i:i + batch]
        for attempt in range(3):
            try:
                raw = yf.download(tk, period=f"{days}d", interval="5m", auto_adjust=False,
                                  progress=False, group_by="column", threads=True)
                df = to_long(raw, tk)
                break
            except Exception as e:
                print("  retry after error:", e)
                df = pd.DataFrame(); time.sleep(30)
        got = set(df["ticker"]) if len(df) else set()
        failed += [t for t in tk if t not in got]
        if len(df):
            out.append(df)
        print(f"  {min(i + batch, len(tickers))}/{len(tickers)} shares")
        time.sleep(pause)
    if failed:                                                  # one slow retry for rate-limited shares
        print(f"Retrying {len(failed)} shares slowly")
        time.sleep(60)
        for i in range(0, len(failed), 10):
            try:
                df = to_long(yf.download(failed[i:i + 10], period=f"{days}d", interval="5m",
                                         progress=False, group_by="column"), failed[i:i + 10])
                if len(df):
                    out.append(df)
            except Exception:
                pass
            time.sleep(10)
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame()


def save(df):
    os.makedirs(OUT_DIR, exist_ok=True)
    if df.empty:
        print("No bars downloaded"); return
    df["month"] = df["time"].dt.strftime("%Y-%m")
    for m, part in df.groupby("month"):
        path = os.path.join(OUT_DIR, f"5min_{m}.parquet")
        part = part.drop(columns="month")
        if os.path.exists(path):
            part = pd.concat([pd.read_parquet(path), part], ignore_index=True)
        part = part.drop_duplicates(["time", "ticker"], keep="last").sort_values(["ticker", "time"])
        part.to_parquet(path, index=False)
        print(f"{path}: {part['ticker'].nunique()} shares, {part['time'].dt.date.nunique()} days, {len(part):,} bars")


def summary():
    files = sorted(glob.glob(os.path.join(OUT_DIR, "5min_*.parquet")))
    if not files:
        return
    days = set(); shares = set(); bars = 0
    for f in files:
        d = pd.read_parquet(f, columns=["time", "ticker"])
        days |= set(d["time"].dt.date); shares |= set(d["ticker"]); bars += len(d)
    print(f"Intraday store: {len(days)} trading days, {len(shares)} shares, {bars:,} bars, "
          f"{min(days)} to {max(days)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=800)
    ap.add_argument("--days", type=int, default=5, help="how many recent days to fetch (max ~59)")
    a = ap.parse_args()
    tickers = pick_shares(a.top)
    df = download(tickers, a.days)
    print(f"Downloaded {len(df):,} bars for {df['ticker'].nunique() if len(df) else 0} shares")
    save(df)
    summary()


if __name__ == "__main__":
    main()
