"""Futures & options (F&O) data from NSE's daily derivatives bhavcopy files.

What traders are betting on, per share and for the Nifty:
- futures open interest (OI) and its change  -> money building up or leaving
- futures premium over the share price        -> bullish/bearish bets
- put-call ratio (PCR) of option OI            -> fear vs greed
Only ~200 shares have F&O; for the rest these values are blank (the model handles that).

Files are cached in data/fo_daily.parquet, so only new days are downloaded next time.
"""
import io, os, time, zipfile, datetime as dt
import numpy as np
import pandas as pd
import requests

HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                         "(KHTML, like Gecko) Chrome/124.0 Safari/537.36", "Accept": "*/*"}
OLD_URL = "https://nsearchives.nseindia.com/content/historical/DERIVATIVES/{y}/{mon}/fo{d}{mon}{y}bhav.csv.zip"
NEW_URL = "https://nsearchives.nseindia.com/content/fo/BhavCopy_NSE_FO_0_0_0_{ymd}_F_0000.csv.zip"
CACHE = "data/fo_daily.parquet"


def _unzip_csv(content):
    with zipfile.ZipFile(io.BytesIO(content)) as z:
        return pd.read_csv(z.open(z.namelist()[0]))


def _standardise(df):
    """Both NSE formats -> columns: kind(FUT/OPT), index(bool), symbol, expiry, opt(CE/PE/''), close, oi, chg_oi."""
    df.columns = [c.strip() for c in df.columns]
    if "FinInstrmTp" in df.columns:                                     # new UDiFF format (Jul 2024+)
        tp = df["FinInstrmTp"].astype(str).str.strip()
        out = pd.DataFrame({"kind": np.where(tp.isin(["STF", "IDF"]), "FUT", np.where(tp.isin(["STO", "IDO"]), "OPT", "")),
                            "index": tp.isin(["IDF", "IDO"]),
                            "symbol": df["TckrSymb"].astype(str).str.strip(),
                            "expiry": pd.to_datetime(df["XpryDt"], errors="coerce"),
                            "opt": df.get("OptnTp", pd.Series("", index=df.index)).fillna("").astype(str).str.strip(),
                            "close": pd.to_numeric(df["ClsPric"], errors="coerce"),
                            "oi": pd.to_numeric(df["OpnIntrst"], errors="coerce"),
                            "chg_oi": pd.to_numeric(df["ChngInOpnIntrst"], errors="coerce")})
    else:                                                               # old format
        ins = df["INSTRUMENT"].astype(str).str.strip()
        out = pd.DataFrame({"kind": np.where(ins.str.startswith("FUT"), "FUT", np.where(ins.str.startswith("OPT"), "OPT", "")),
                            "index": ins.isin(["FUTIDX", "OPTIDX"]),
                            "symbol": df["SYMBOL"].astype(str).str.strip(),
                            "expiry": pd.to_datetime(df["EXPIRY_DT"], format="%d-%b-%Y", errors="coerce"),
                            "opt": df["OPTION_TYP"].astype(str).str.strip().replace({"XX": ""}),
                            "close": pd.to_numeric(df["CLOSE"], errors="coerce"),
                            "oi": pd.to_numeric(df["OPEN_INT"], errors="coerce"),
                            "chg_oi": pd.to_numeric(df["CHG_IN_OI"], errors="coerce")})
    return out[out["kind"] != ""]


def summarise_day(raw, day):
    """One row per symbol: futures OI, near-month futures price, option put/call OI."""
    s = _standardise(raw)
    fut = s[s["kind"] == "FUT"]
    near = fut.sort_values("expiry").groupby("symbol").first()
    opt = s[s["kind"] == "OPT"]
    put = opt[opt["opt"] == "PE"].groupby("symbol")["oi"].sum()
    call = opt[opt["opt"] == "CE"].groupby("symbol")["oi"].sum()
    res = pd.DataFrame({"fut_oi": fut.groupby("symbol")["oi"].sum(),
                        "fut_close": near["close"],
                        "put_oi": put, "call_oi": call})
    res["is_index"] = s.groupby("symbol")["index"].max()
    res["date"] = pd.Timestamp(day)
    return res.reset_index()


def _fetch(day):
    if day >= dt.date(2024, 7, 8):
        urls = [NEW_URL.format(ymd=day.strftime("%Y%m%d"))]
    else:
        urls = [OLD_URL.format(y=day.year, mon=day.strftime("%b").upper(), d=day.strftime("%d"))]
    for u in urls:
        try:
            r = requests.get(u, headers=HEADERS, timeout=30)
            if r.status_code == 200 and r.content[:2] == b"PK":
                return _unzip_csv(r.content)
        except Exception:
            pass
    return None


def update_fo(trading_days, start="2012-01-01", pause=0.35, max_minutes=120):
    """Download any missing days (only market days we already have prices for)."""
    have = pd.read_parquet(CACHE) if os.path.exists(CACHE) else pd.DataFrame()
    done = set(pd.to_datetime(have["date"]).dt.date) if len(have) else set()
    missing_marker = "data/fo_missing.txt"
    missing = set(open(missing_marker).read().split()) if os.path.exists(missing_marker) else set()
    todo = [d.date() for d in trading_days if d >= pd.Timestamp(start) and d.date() not in done
            and d.strftime("%Y-%m-%d") not in missing]
    print(f"F&O days to download: {len(todo)} (already have {len(done)})", flush=True)
    rows, t0, new_missing = [], time.time(), []
    for i, day in enumerate(todo):
        if time.time() - t0 > max_minutes * 60:
            print("F&O download time limit reached; the rest continues next run", flush=True); break
        raw = _fetch(day)
        if raw is None:
            new_missing.append(day.strftime("%Y-%m-%d"))
        else:
            try:
                rows.append(summarise_day(raw, day))
            except Exception as e:
                print("  could not read", day, e); new_missing.append(day.strftime("%Y-%m-%d"))
        if (i + 1) % 250 == 0:
            print(f"  F&O {i+1}/{len(todo)} days", flush=True)
        time.sleep(pause)
    if rows:
        have = pd.concat([have] + rows, ignore_index=True) if len(have) else pd.concat(rows, ignore_index=True)
        have.to_parquet(CACHE)
    # remember days with no file only if they are older than a week (recent ones may appear later)
    old = [d for d in new_missing if pd.Timestamp(d) < pd.Timestamp.today() - pd.Timedelta(days=7)]
    if old:
        open(missing_marker, "a").write("\n".join(old) + "\n")
    print(f"F&O data: {have['date'].nunique() if len(have) else 0} days stored", flush=True)
    return have


def fo_features(fo, close, tradable=None):
    """Turn daily F&O summaries into model features.
    Returns (stock_features: name -> date x ticker table, dated_features: name -> Series)."""
    if fo is None or not len(fo):
        return {}, {}
    fo = fo.copy()
    fo["date"] = pd.to_datetime(fo["date"])
    stk = fo[~fo["is_index"].astype(bool)].copy()
    stk["ticker"] = stk["symbol"] + ".NS"
    def wide(col):
        w = stk.pivot_table(index="date", columns="ticker", values=col, aggfunc="last")
        return w.reindex(index=close.index, columns=close.columns)
    fut_oi, fut_close = wide("fut_oi"), wide("fut_close")
    put_oi, call_oi = wide("put_oi"), wide("call_oi")
    pcr = put_oi / call_oi.replace(0, np.nan)
    ret5 = close.pct_change(5, fill_method=None)
    sf = {
        "fo_oi_chg5": lambda: fut_oi.pct_change(5, fill_method=None),
        "fo_oi_chg20": lambda: fut_oi.pct_change(20, fill_method=None),
        "fo_basis": lambda: fut_close / close - 1,
        "fo_pcr": lambda: pcr,
        "fo_pcr_chg5": lambda: pcr - pcr.shift(5),
        "fo_buildup": lambda: np.sign(ret5) * fut_oi.pct_change(5, fill_method=None),   # + long build-up, - short build-up
    }
    idx = fo[fo["is_index"].astype(bool) & (fo["symbol"] == "NIFTY")].set_index("date").sort_index()
    dated = {}
    if len(idx):
        npcr = (idx["put_oi"] / idx["call_oi"].replace(0, np.nan)).reindex(close.index).ffill()
        noi = idx["fut_oi"].reindex(close.index).ffill()
        dated = {"fo_nifty_pcr": npcr.astype("float32"),
                 "fo_nifty_pcr_z60": ((npcr - npcr.rolling(60).mean()) / (npcr.rolling(60).std() + 1e-9)).astype("float32"),
                 "fo_nifty_oi_chg5": noi.pct_change(5, fill_method=None).astype("float32")}
    return sf, dated


def synthetic_fo(close, n_fo=40, seed=5):
    """Fake F&O summaries for code tests: first n_fo shares have F&O, plus a NIFTY index row."""
    r = np.random.RandomState(seed)
    rows = []
    syms = [c.replace(".NS", "") for c in close.columns[:n_fo]]
    for j, s in enumerate(syms):
        c = close.iloc[:, j]
        oi = 1e6 * np.exp(np.cumsum(r.normal(0, 0.03, len(c))))
        rows.append(pd.DataFrame({"date": close.index, "symbol": s, "fut_oi": oi,
                                  "fut_close": c * (1 + r.normal(0.002, 0.003, len(c))),
                                  "put_oi": oi * r.uniform(0.5, 1.5, len(c)), "call_oi": oi, "is_index": False}))
    rows.append(pd.DataFrame({"date": close.index, "symbol": "NIFTY", "fut_oi": 1e7 * np.exp(np.cumsum(r.normal(0, 0.02, len(close)))),
                              "fut_close": np.nan, "put_oi": r.uniform(0.7, 1.4, len(close)) * 1e7, "call_oi": 1e7, "is_index": True}))
    return pd.concat(rows, ignore_index=True)
