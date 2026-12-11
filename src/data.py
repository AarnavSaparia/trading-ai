"""Download and keep daily prices (open, high, low, close, volume) for every share.

Prices are stored as wide tables (date x ticker) in data/prices_<field>.parquet.
Re-running only fetches what is missing, so the nightly update is fast.
"""
import os, time
import numpy as np
import pandas as pd

FIELDS = ["Open", "High", "Low", "Close", "Volume"]


def _path(field, root="data"):
    return os.path.join(root, f"prices_{field.lower()}.parquet")


def load_prices(root="data"):
    out = {}
    for f in FIELDS:
        p = _path(f, root)
        if os.path.exists(p):
            out[f] = pd.read_parquet(p).astype("float32")
    return out


def save_prices(prices, root="data"):
    os.makedirs(root, exist_ok=True)
    for f, df in prices.items():
        df.astype("float32").to_parquet(_path(f, root))


RATE_LIMITED = set()      # tickers whose last failure was a rate limit, not "no data"


def _note_rate_limits(yf, tickers):
    try:
        errs = getattr(yf.shared, "_ERRORS", {}) or {}
    except Exception:
        errs = {}
    for t in tickers:
        if "rate" in str(errs.get(t, "")).lower():
            RATE_LIMITED.add(t)
        else:
            RATE_LIMITED.discard(t)


def _download_batch(yf, tickers, start):
    raw = yf.download(tickers, start=start, auto_adjust=True, progress=False,
                      group_by="column", threads=True)
    _note_rate_limits(yf, tickers)
    if raw is None or raw.empty:
        return {}
    res = {}
    for f in FIELDS:
        if isinstance(raw.columns, pd.MultiIndex):
            df = raw[f].copy() if f in raw.columns.get_level_values(0) else pd.DataFrame()
        else:                                   # single ticker returns flat columns
            df = raw[[f]].rename(columns={f: tickers[0]})
        res[f] = df
    return res


def update_prices(tickers, cfg, root="data"):
    import yfinance as yf, json
    d = cfg["data"]
    miss_path = os.path.join(root, "no_data_counts.json")
    miss = json.load(open(miss_path)) if os.path.exists(miss_path) else {}
    today = pd.Timestamp.today().normalize()
    if "_since" not in miss or (today - pd.Timestamp(miss["_since"])).days > 30:
        miss = {"_since": today.strftime("%Y-%m-%d")}            # forget the skip list monthly (rate limits can cause false misses)
    skipped = [t for t in tickers if t != "_since" and miss.get(t, 0) >= 2]               # Yahoo had nothing for these twice
    tickers = [t for t in tickers if miss.get(t, 0) < 2]
    if skipped:
        print(f"Skipping {len(skipped)} shares that Yahoo has no data for", flush=True)
    prices = load_prices(root)
    have = prices.get("Close")
    if have is not None and len(have):
        start = (have.index.max() - pd.Timedelta(days=7)).strftime("%Y-%m-%d")   # small overlap
        new_tickers = [t for t in tickers if t not in have.columns]
    else:
        start, new_tickers = d["start_date"], []
    inc = list(tickers)
    if have is not None and len(have) and d.get("use_bhavcopy", True):
        try:                                                    # exchange files first: no Yahoo rate limits
            from src import bhav as BH
            prices, added = BH.update_from_bhav(prices, root=root)
            if added:
                lastd = pd.Timestamp(added[-1])
                done = set(prices["Close"].columns[prices["Close"].loc[lastd].notna()])
                inc = [t for t in tickers if t not in done and t not in new_tickers]
                start = (lastd - pd.Timedelta(days=7)).strftime("%Y-%m-%d")
                print(f"Bhavcopy filled {len(added)} day(s) for {len(done):,} shares; "
                      f"Yahoo only for {len(inc):,} others + {len(new_tickers):,} new shares", flush=True)
            else:
                print("Bhavcopy: no new files (holiday or exchanges unreachable) - using Yahoo", flush=True)
        except Exception as e:
            print("Bhavcopy failed, using Yahoo:", e, flush=True)
    jobs = [(inc, start)] if inc else []
    if new_tickers and have is not None:
        jobs.append((new_tickers, d["start_date"]))                              # full history for new shares
    for tick_list, st in jobs:
        bs = d["download_batch"]
        for i in range(0, len(tick_list), bs):
            batch = tick_list[i:i + bs]
            for attempt in range(3):
                try:
                    got = _download_batch(yf, batch, st); break
                except Exception as e:
                    print(f"  retry {attempt+1} for batch {i//bs}: {e}"); time.sleep(10 * (attempt + 1)); got = {}
            for f, df in got.items():
                if df.empty:
                    continue
                df.index = pd.to_datetime(df.index).tz_localize(None)
                old = prices.get(f)
                prices[f] = df if old is None else df.combine_first(old)
            print(f"  downloaded {min(i+bs, len(tick_list))}/{len(tick_list)} (from {st})", flush=True)
            time.sleep(d["pause_seconds"])
    # retry shares that came back empty (Yahoo rate limits), slower and in small batches
    for rnd in range(2):
        got_cols = set(prices["Close"].columns[prices["Close"].notna().any()]) if "Close" in prices else set()
        retry = [t for t in tickers if t not in got_cols][:600]
        if not retry:
            break
        print(f"Retrying {len(retry)} shares that returned no data (round {rnd+1})", flush=True)
        time.sleep(60)
        for i in range(0, len(retry), 20):
            try:
                got = _download_batch(yf, retry[i:i + 20], d["start_date"])
            except Exception as e:
                print("  retry batch failed:", e); got = {}
            for f, df in got.items():
                if df.empty:
                    continue
                df.index = pd.to_datetime(df.index).tz_localize(None)
                old = prices.get(f)
                prices[f] = df if old is None else df.combine_first(old)
            time.sleep(d["pause_seconds"] * 3)
    got_cols = set(prices["Close"].columns[prices["Close"].notna().any()])
    for t in tickers:
        if t in got_cols:
            miss.pop(t, None)
        elif t not in RATE_LIMITED:              # only a real "no data" counts towards skipping
            miss[t] = miss.get(t, 0) + 1
    os.makedirs(root, exist_ok=True); json.dump(miss, open(miss_path, "w"))
    # drop shares with too little history
    close = prices["Close"].sort_index()
    keep = close.columns[close.notna().sum() >= d["min_history_days"]]
    prices = {f: df.sort_index().reindex(columns=keep).astype("float32") for f, df in prices.items()}
    save_prices(prices, root)
    print("Prices saved:", len(keep), "shares,", len(close), "days,",
          close.index.min().date(), "to", close.index.max().date())
    return prices


def synthetic_prices(n=600, years=14, seed=1):
    """Fake but realistic market for testing the code (no internet needed).
    Includes illiquid penny stocks, late listings and delistings."""
    r = np.random.RandomState(seed)
    dates = pd.bdate_range("2012-01-02", periods=years * 250)
    T = len(dates)
    mkt = r.normal(0.0004, 0.011, T)
    close, vol = {}, {}
    for i in range(n):
        drift = np.zeros(T); dlt = 0.0
        shocks = r.normal(0, 0.0003, T)
        for t in range(T):
            dlt = 0.97 * dlt + shocks[t]; drift[t] = dlt
        beta = r.uniform(0.5, 1.4); idio = r.uniform(0.01, 0.03)
        ret = beta * mkt + drift + r.normal(0, idio, T)
        p0 = r.choice([5, 30, 150, 800, 3000])
        c = p0 * np.exp(np.cumsum(ret))
        v = r.lognormal(np.log(r.choice([2e3, 5e4, 5e5, 3e6])), 0.5, T)
        start = r.randint(0, T // 3) if r.rand() < 0.3 else 0                    # late listing
        end = r.randint(T // 2, T) if r.rand() < 0.08 else T                      # delisted
        c[:start] = np.nan; c[end:] = np.nan; v[:start] = np.nan; v[end:] = np.nan
        tk = f"S{i:03d}.NS"; close[tk] = c; vol[tk] = v
    C = pd.DataFrame(close, index=dates); V = pd.DataFrame(vol, index=dates)
    noise = lambda k: C * (1 + r.normal(0, k, C.shape))
    prices = {"Close": C, "Open": noise(0.004), "High": C * 1.01, "Low": C * 0.99, "Volume": V}
    index = pd.Series(100 * np.exp(np.cumsum(mkt)), index=dates, name="NIFTY")
    return prices, index


MARKET_TICKERS = {"nifty": "^NSEI", "india_vix": "^INDIAVIX", "sp500": "^GSPC", "nasdaq": "^IXIC",
                  "crude": "CL=F", "usdinr": "INR=X", "us10y": "^TNX", "gold": "GC=F"}


def download_market(cfg):
    """Daily closes of market-mood series. Returns DataFrame (date x name); missing ones are skipped."""
    import yfinance as yf
    out = {}
    for name, tk in MARKET_TICKERS.items():
        try:
            s = yf.download(tk, start=cfg["data"]["start_date"], auto_adjust=True, progress=False)["Close"].squeeze()
            s.index = pd.to_datetime(s.index).tz_localize(None)
            if len(s) > 250:
                out[name] = s
        except Exception as e:
            print("  market series failed:", name, e)
    print("Market series downloaded:", list(out))
    return pd.DataFrame(out)


def synthetic_market(index):
    """Fake market-mood series for code tests."""
    r = np.random.RandomState(3)
    df = pd.DataFrame({"nifty": index})
    for n in ["india_vix", "sp500", "crude", "usdinr"]:
        df[n] = 100 * np.exp(np.cumsum(r.normal(0, 0.01, len(index))))
    return df
