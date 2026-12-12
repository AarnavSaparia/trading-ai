"""Daily prices from the exchanges' own end-of-day files (bhavcopy) instead of Yahoo.

Why: Yahoo rate-limits GitHub servers, so refreshing 5,000+ shares is slow and patchy.
NSE and BSE publish one file per day with every share, which is one download each.

- NSE: sec_bhavdata_full_DDMMYYYY.csv (OHLC, volume, previous close, delivery %)
- BSE: BhavCopy_BSE_CM_0_0_0_YYYYMMDD_F_0000.CSV (OHLC, volume, previous close)

Bhavcopy prices are not adjusted for splits/bonuses. The exchange's "previous close"
on the ex-date IS adjusted, so when it differs from our stored close we rescale that
share's history by the same factor (same result as Yahoo's adjusted prices).
"""
import io, os, time, datetime as dt
import numpy as np
import pandas as pd
import requests

HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                         "(KHTML, like Gecko) Chrome/124.0 Safari/537.36", "Accept": "*/*"}
NSE_URL = "https://nsearchives.nseindia.com/products/content/sec_bhavdata_full_{dmy}.csv"
BSE_URL = "https://www.bseindia.com/download/BhavCopy/Equity/BhavCopy_BSE_CM_0_0_0_{ymd}_F_0000.CSV"
NSE_SERIES = {"EQ", "BE", "BZ", "SM", "ST"}
ADJ_TOL = 0.02          # previous close differing by more than 2% = split / bonus / rights


def _get(url):
    try:
        r = requests.get(url, headers=HEADERS, timeout=30)
        if r.status_code == 200 and len(r.content) > 200 and not r.content.lstrip().startswith(b"<"):
            return r.text
    except Exception:
        pass
    return None


def parse_nse(text):
    df = pd.read_csv(io.StringIO(text))
    df.columns = [c.strip().upper() for c in df.columns]
    df = df[df["SERIES"].astype(str).str.strip().isin(NSE_SERIES)].copy()
    num = lambda c: pd.to_numeric(df[c].astype(str).str.strip().replace({"-": np.nan, "": np.nan}), errors="coerce")
    out = pd.DataFrame({
        "ticker": df["SYMBOL"].astype(str).str.strip() + ".NS",
        "Open": num("OPEN_PRICE"), "High": num("HIGH_PRICE"), "Low": num("LOW_PRICE"),
        "Close": num("CLOSE_PRICE"), "Volume": num("TTL_TRD_QNTY"), "prev_close": num("PREV_CLOSE"),
        "deliv_per": num("DELIV_PER") if "DELIV_PER" in df else np.nan,
    })
    return out.dropna(subset=["Close"]).drop_duplicates("ticker", keep="first")


def parse_bse(text):
    df = pd.read_csv(io.StringIO(text))
    df.columns = [c.strip() for c in df.columns]
    if "FinInstrmTp" in df.columns:
        df = df[df["FinInstrmTp"].astype(str).str.strip() == "STK"]
        g = {"code": "FinInstrmId", "Open": "OpnPric", "High": "HghPric", "Low": "LwPric",
             "Close": "ClsPric", "Volume": "TtlTradgVol", "prev_close": "PrvsClsgPric"}
    else:
        g = {"code": "SC_CODE", "Open": "OPEN", "High": "HIGH", "Low": "LOW",
             "Close": "CLOSE", "Volume": "NO_OF_SHRS", "prev_close": "PREVCLOSE"}
    out = pd.DataFrame({k: (pd.to_numeric(df[v], errors="coerce") if k != "code" else df[v].astype(str).str.strip())
                        for k, v in g.items() if v in df.columns})
    out["ticker"] = out.pop("code") + ".BO"
    out["deliv_per"] = np.nan
    return out.dropna(subset=["Close"]).drop_duplicates("ticker", keep="first")


def fetch_day(day):
    """All shares for one trading day (NSE + BSE). Empty DataFrame if neither file exists (holiday)."""
    parts = []
    t = _get(NSE_URL.format(dmy=day.strftime("%d%m%Y")))
    if t:
        try:
            parts.append(parse_nse(t))
        except Exception as e:
            print(f"  NSE file {day} unreadable: {e}")
    t = _get(BSE_URL.format(ymd=day.strftime("%Y%m%d")))
    if t:
        try:
            parts.append(parse_bse(t))
        except Exception as e:
            print(f"  BSE file {day} unreadable: {e}")
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()


def apply_day(prices, day, df, log=None):
    """Add one day's rows to the wide price tables, rescaling history on corporate actions.
    Returns number of shares updated."""
    close = prices["Close"]
    ts = pd.Timestamp(day)
    df = df[df["ticker"].isin(close.columns)].set_index("ticker")
    if df.empty:
        return 0
    before = close.loc[close.index < ts]
    last = before.ffill().iloc[-1] if len(before) else pd.Series(dtype=float)
    # corporate actions: exchange prev close (adjusted) vs our last close
    pc = df["prev_close"].reindex(df.index)
    lc = last.reindex(df.index)
    ratio = pc / lc
    adj = ratio[(ratio - 1).abs() > ADJ_TOL].dropna()
    adj = adj[(adj > 0.02) & (adj < 50)]
    for t, f in adj.items():
        m = prices["Close"].index < ts
        for k in ("Open", "High", "Low", "Close"):
            prices[k].loc[m, t] = (prices[k].loc[m, t] * f).astype("float32")
        prices["Volume"].loc[m, t] = (prices["Volume"].loc[m, t] / f).astype("float32")
        if log is not None:
            log.append({"date": day, "ticker": t, "factor": round(float(f), 5)})
    if ts not in close.index:
        for k in prices:
            prices[k].loc[ts] = np.nan
            prices[k] = prices[k].sort_index()
    for k in ("Open", "High", "Low", "Close", "Volume"):
        prices[k].loc[ts, df.index] = df[k].astype("float32").values
    return len(df)


def update_from_bhav(prices, max_days=20, until=None, root="data"):
    """Fill the days after the last stored date from bhavcopy files.
    Returns (prices, days_added) - days_added is empty if the exchanges could not be reached."""
    close = prices["Close"]
    cnt = close.notna().sum(axis=1)                              # re-fill a half-complete last day too
    full = cnt.index[(cnt >= 0.6 * cnt.tail(30).median()).values]
    last = (full[-1] if len(full) else close.index.max()).date()
    until = until or dt.date.today()
    days = [last + dt.timedelta(days=i) for i in range(1, (until - last).days + 1)]
    days = [d for d in days if d.weekday() < 5][-max_days:]
    added, adj_log, deliv = [], [], []
    for d in days:
        df = fetch_day(d)
        if df.empty:
            continue                                       # holiday or not published yet
        n = apply_day(prices, d, df, adj_log)
        if n:
            added.append(d)
            dv = df[["ticker", "deliv_per"]].dropna()
            if len(dv):
                dv["date"] = pd.Timestamp(d); deliv.append(dv)
            print(f"  bhavcopy {d}: {n:,} shares")
        time.sleep(0.5)
    if adj_log:
        print(f"  adjusted history for {len(adj_log)} splits/bonuses:",
              ", ".join(f"{a['ticker']} x{a['factor']}" for a in adj_log[:10]))
        p = os.path.join(root, "corporate_actions.csv")
        pd.DataFrame(adj_log).to_csv(p, mode="a", header=not os.path.exists(p), index=False)
    if deliv:
        p = os.path.join(root, "delivery.parquet")
        new = pd.concat(deliv, ignore_index=True)
        if os.path.exists(p):
            new = pd.concat([pd.read_parquet(p), new]).drop_duplicates(["date", "ticker"], keep="last")
        new.to_parquet(p, index=False)
    return prices, added
