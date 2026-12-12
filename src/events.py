"""Company results and corporate events from NSE (2012 onwards), and the model inputs built from them.

Downloads (saved in events/, kept in the repository):
  results.parquet   - every financial-results filing: symbol, when it was published
  meetings.parquet  - board meetings: symbol, meeting date, purpose, when the meeting was announced
  actions.parquet   - dividends, bonus, splits: symbol, kind, ex-date

Model inputs (only information public at that day's close is used):
  days since last results, the share's reaction on results day (gap vs market, volume spike),
  drift since results, days until an announced results meeting, how busy results season is,
  days since a dividend / bonus / split.

Run: python -m src.events            (download or top up, ~10-20 min the first time)
     python -m src.events --days 60  (only the last 60 days, for the daily job)
"""
import os, time, argparse, datetime as dt
import numpy as np
import pandas as pd
import requests

OUT = "events"
BASES = ["https://www.nseindia.com", "https://www.nseindia.in"]
HEAD = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) "
                      "Chrome/124.0 Safari/537.36", "Accept": "application/json,text/plain,*/*",
        "Accept-Language": "en-US,en;q=0.9", "Referer": "https://www.nseindia.com/"}
EP = {"results": "/api/corporates-financial-results?index=equities&period=Quarterly&from_date={f}&to_date={t}",
      "meetings": "/api/corporate-board-meetings?index=equities&from_date={f}&to_date={t}",
      "actions": "/api/corporates-corporateActions?index=equities&from_date={f}&to_date={t}"}


class NSE:
    def __init__(self):
        self.s = requests.Session(); self.s.headers.update(HEAD); self.base = None

    def warm(self):
        for b in BASES:
            try:
                r = self.s.get(b + "/companies-listing/corporate-filings-financial-results", timeout=30)
                if r.status_code == 200:
                    self.base = r.url.split("/companies-listing")[0]; self.s.headers["Referer"] = self.base + "/"
                    return True
            except Exception as e:
                print("  warm-up failed:", b, type(e).__name__)
        return False

    def get(self, path):
        for attempt in range(3):
            try:
                r = self.s.get(self.base + path, timeout=40)
                if r.status_code in (401, 403):
                    self.warm(); time.sleep(2); continue
                r.raise_for_status()
                try:
                    j = r.json()
                except ValueError:
                    snip = " ".join(r.text[:160].split())
                    raise ValueError(f"not JSON (status {r.status_code}, {r.headers.get('content-type','?')}, {len(r.text)} bytes): {snip}")
                return j if isinstance(j, list) else (j.get("data") or [])
            except Exception as e:
                last = e; time.sleep(2 + 3 * attempt)
        raise last


BSE_API = "https://api.bseindia.com/BseIndiaAPI/api"
BSE_HEAD = {**HEAD, "Referer": "https://www.bseindia.com/", "Origin": "https://www.bseindia.com"}


def bse_code_map():
    """BSE scrip code -> our ticker (NSE ticker when the ISIN is also on NSE, else CODE.BO)."""
    from src import universe as U
    try:
        bse = U.parse_bse(U.latest_bse_bhavcopy())
    except Exception as e:
        print("  BSE list not available:", type(e).__name__); return {}
    try:                                                 # NSE list straight from NSE archives (works from GitHub)
        n = U.parse_nse(U._get(U.NSE_LIST_URL), ["EQ", "BE", "BZ", "SM", "ST"])
        nse = dict(zip(n["isin"], n["ticker"]))
    except Exception as e:
        print("  NSE list not available:", type(e).__name__)
        uni = pd.read_csv("data/universe.csv") if os.path.exists("data/universe.csv") else pd.DataFrame(columns=["ticker", "isin", "exchange"])
        nse = dict(zip(uni.loc[uni["exchange"] == "NSE", "isin"], uni.loc[uni["exchange"] == "NSE", "ticker"]))
    print(f"  NSE shares for matching: {len(nse):,}")
    return {t[:-3]: nse.get(i, t) for t, i in zip(bse["ticker"], bse["isin"])}


def bse_get(s, path):
    r = s.get(BSE_API + path, timeout=40)
    r.raise_for_status()
    try:
        return r.json()
    except ValueError:
        raise ValueError(f"BSE not JSON (status {r.status_code}, {len(r.text)} bytes): {' '.join(r.text[:120].split())}")


def bse_month(s, kind, a, b, codes):
    """One month of BSE results announcements or corporate actions, as normalised rows with a ticker column."""
    f, t = a.strftime("%Y%m%d"), b.strftime("%Y%m%d"); out = []
    if kind == "results":                                # one day at a time: ~7x faster per page than a month range
        day = a
        while day <= b:
            ds = day.strftime("%Y%m%d"); page, pages = 1, 1
            while page <= pages and page <= 60:
                j = bse_get(s, f"/AnnSubCategoryGetData/w?pageno={page}&strCat=Result&strPrevDate={ds}&strScrip=&strSearch=P&strToDate={ds}&strType=C&subcategory=-1")
                rows = j.get("Table", []) if isinstance(j, dict) else []
                if page == 1:
                    try:
                        total = int((j.get("Table1") or [{}])[0].get("ROWCNT") or len(rows))
                    except Exception:
                        total = len(rows)
                    pages = max(1, -(-total // 50))
                if not rows:
                    break
                for r in rows:
                    tk = codes.get(str(r.get("SCRIP_CD", "")).strip())
                    if tk:
                        out.append({"ticker": tk, "published": pd.to_datetime(r.get("DissemDT") or r.get("NEWS_DT"), errors="coerce"),
                                    "period_end": pd.NaT, "consolidated": "", "audited": ""})
                page += 1; time.sleep(0.15)
            day += dt.timedelta(days=1)
    elif kind == "actions":
        j = bse_get(s, f"/DefaultData/w?Fdate={f}&Purposecode=&TDate={t}&ddlcategorys=E&ddlindustrys=&scripcode=&segment=0&strSearch=S")
        rows = j if isinstance(j, list) else (j.get("Table", []) if isinstance(j, dict) else [])
        for r in rows:
            tk = codes.get(str(r.get("scrip_code", "")).strip())
            if not tk:
                continue
            subj = str(r.get("Purpose", "")); x = subj.lower()
            kindx = "bonus" if "bonus" in x else "split" if ("split" in x or "sub-division" in x) else "dividend" if "dividend" in x else "other"
            out.append({"ticker": tk, "kind": kindx, "subject": subj[:150], "ex_date": pd.to_datetime(r.get("Ex_date"), errors="coerce")})
    return pd.DataFrame(out)


def _pick(row, *names):
    low = {k.lower(): v for k, v in row.items()}
    for n in names:
        if n.lower() in low and low[n.lower()] not in (None, "", "-"):
            return low[n.lower()]
    return None


def _ts(s):
    try:
        return pd.to_datetime(s, dayfirst=True)
    except Exception:
        return pd.NaT


def normalise(kind, rows):
    out = []
    for r in rows:
        sym = _pick(r, "symbol", "bm_symbol", "sm_symbol")
        if not sym:
            continue
        tk = str(sym).strip() + ".NS"
        if kind == "results":
            out.append({"ticker": tk, "published": _ts(_pick(r, "broadCastDate", "broadcastDate", "filingDate", "exchdisstime")),
                        "period_end": _ts(_pick(r, "toDate", "to_date")), "consolidated": str(_pick(r, "consolidated") or ""),
                        "audited": str(_pick(r, "audited") or "")})
        elif kind == "meetings":
            purpose = str(_pick(r, "bm_purpose", "purpose") or "") + " " + str(_pick(r, "bm_desc", "desc") or "")
            out.append({"ticker": tk, "meeting": _ts(_pick(r, "bm_date", "meetingDate", "date")),
                        "announced": _ts(_pick(r, "bm_timestamp", "broadcastDate", "attchmntDate")), "purpose": purpose[:200]})
        else:
            subj = str(_pick(r, "subject", "purpose") or "")
            s = subj.lower()
            kindx = "bonus" if "bonus" in s else "split" if ("split" in s or "sub-division" in s or "sub division" in s) \
                else "dividend" if "dividend" in s else "rights" if "rights" in s else "buyback" if "buy back" in s or "buyback" in s else "other"
            out.append({"ticker": tk, "kind": kindx, "subject": subj[:150], "ex_date": _ts(_pick(r, "exDate", "ex_date"))})
    return pd.DataFrame(out)


def download(start="2012-01-01", days=None, pause=0.6, step_days=30):
    os.makedirs(OUT, exist_ok=True)
    nse = NSE(); nse_ok = nse.warm()
    if not nse_ok:
        print("NSE website not reachable - will try BSE")
    bse_s = requests.Session(); bse_s.headers.update(BSE_HEAD); codes = None
    end = dt.date.today()
    first = end - dt.timedelta(days=days) if days else dt.date.fromisoformat(start)
    any_ok = False
    for kind, ep in EP.items():
        path = os.path.join(OUT, f"{kind}.parquet")
        old = pd.read_parquet(path) if os.path.exists(path) else pd.DataFrame()
        if not days and len(old) and "ticker" in old and kind in ("results", "actions") and \
                not old["ticker"].astype(str).str.endswith(".NS").any():
            print(f"  {kind}: saved file looks incomplete (old download) - fetching again from {start}")
            old = pd.DataFrame()
        a0 = first
        if not days and len(old):                       # top up from the last month already saved
            col = {"results": "published", "meetings": "announced", "actions": "ex_date"}[kind]
            last = pd.to_datetime(old[col]).max()
            if pd.notna(last):
                a0 = max(first, (last - pd.Timedelta(days=45)).date())
        sources = (["NSE"] if nse_ok else []) + (["BSE"] if kind in ("results", "actions") else [])
        new = pd.DataFrame()
        for src in sources:
            if src == "BSE" and codes is None:
                codes = bse_code_map(); print(f"  BSE code map: {len(codes):,} shares")
            parts, fails, streak, got, t0, a = [], 0, 0, 0, time.time(), a0
            step = step_days if src == "NSE" else 31
            while a <= end:
                b = min(a + dt.timedelta(days=step - 1), end)
                try:
                    if src == "NSE":
                        d = normalise(kind, nse.get(ep.format(f=a.strftime("%d-%m-%Y"), t=b.strftime("%d-%m-%Y"))))
                    else:
                        d = bse_month(bse_s, kind, a, b, codes)
                    parts.append(d); got += len(d); streak = 0
                    if len(parts) % 12 == 0 and got:          # save progress so a time-out keeps what was fetched
                        pd.concat([old] + parts, ignore_index=True).drop_duplicates().to_parquet(path, index=False)
                except Exception as e:
                    fails += 1; streak += 1
                    if fails <= 2:
                        print(f"  {src} {kind} {a}..{b} failed: {type(e).__name__}: {str(e)[:220]}")
                    if streak >= 4 and got == 0:
                        print(f"  {src} {kind}: giving up after {streak} failures in a row"); break
                a = b + dt.timedelta(days=1); time.sleep(pause)
            print(f"  {src} {kind}: {got:,} rows, {fails} failed requests, {(time.time()-t0)/60:.1f} min", flush=True)
            if got:
                new = pd.concat(parts, ignore_index=True); break
        allr = pd.concat([old, new], ignore_index=True) if len(old) else new
        if len(allr):
            any_ok = True
            allr = allr.drop_duplicates().reset_index(drop=True)
            allr.to_parquet(path, index=False)
        print(f"{kind}: +{len(new):,} rows, {len(allr):,} saved", flush=True)
    return any_ok


def load():
    ev = {}
    for k in EP:
        p = os.path.join(OUT, f"{k}.parquet")
        ev[k] = pd.read_parquet(p) if os.path.exists(p) else pd.DataFrame()
    return ev


def _effective_day(ts, days):
    """First trading day on whose close the event was public: same day if before 15:30, else next day.
    Dates without a time are treated as after-market (safer)."""
    ts = pd.to_datetime(ts)
    has_time = (ts.dt.hour + ts.dt.minute) > 0
    same = has_time & ((ts.dt.hour * 60 + ts.dt.minute) < 15 * 60 + 30)
    d = ts.dt.normalize() + pd.to_timedelta(np.where(same, 0, 1), unit="D")
    pos = days.searchsorted(d.values)
    return pos                                          # index into days (len(days) = not yet)


def event_features(ev, close, volume, tradable=None):
    """Returns (stock_features, date_features) like features.build_features."""
    days = close.index; T, N = close.shape
    col_of = {t: j for j, t in enumerate(close.columns)}

    def tick(df):                                        # older files had an NSE "symbol" column only
        if len(df) and "ticker" not in df:
            df = df.assign(ticker=df["symbol"].astype(str) + ".NS")
        return df
    ret = close.pct_change(fill_method=None)
    mret = ret.where(tradable.shift(1, fill_value=False) if tradable is not None else ret.notna()).mean(axis=1)
    rel = ret.sub(mret, axis=0).values
    vmed = volume.shift(1).rolling(20, min_periods=10).median().values
    vol = volume.values
    cum_rel = np.nancumsum(np.nan_to_num(rel), axis=0)

    since_res = np.full((T, N), np.nan, "float32"); gap = np.full((T, N), np.nan, "float32")
    vspike = np.full((T, N), np.nan, "float32"); drift = np.full((T, N), np.nan, "float32")
    to_meet = np.full((T, N), np.nan, "float32")
    since_div = np.full((T, N), np.nan, "float32"); since_bs = np.full((T, N), np.nan, "float32")
    res_day = np.zeros(T, "float32")
    idx_t = np.arange(T)

    r = ev.get("results", pd.DataFrame())
    if len(r):
        r = tick(r)[["ticker", "published"]]
    # NSE's old results feed thins out from 2025 (new filing format), so a results board meeting with no
    # results filing within a week counts as the results day too (taken as known the day after the meeting)
    m0 = ev.get("meetings", pd.DataFrame())
    if len(m0):
        m0 = tick(m0)
        m0 = m0[m0["purpose"].str.contains("result", case=False, na=False)].dropna(subset=["meeting"])
        m0 = pd.DataFrame({"ticker": m0["ticker"], "published": pd.to_datetime(m0["meeting"]).dt.normalize()}).drop_duplicates()
        if len(r):
            rr = r.assign(published=pd.to_datetime(r["published"])).dropna().sort_values("published")
            mm = m0.sort_values("published")
            near = pd.merge_asof(mm, rr.rename(columns={"published": "pr"}), left_on="published", right_on="pr",
                                 by="ticker", direction="nearest", tolerance=pd.Timedelta(days=7))
            m0 = mm[near["pr"].isna().values]
            r = pd.concat([rr, m0], ignore_index=True)
        else:
            r = m0
    if len(r):
        r = r[r["ticker"].isin(col_of)].dropna(subset=["published"])
        r = r.assign(pos=_effective_day(r["published"], days)).query("pos < @T")
        for sym, g in r.groupby("ticker"):
            j = col_of[sym]; ps = np.unique(g["pos"].values)
            res_day[ps] += 1
            last = np.full(T, -1); last[ps] = ps
            last = np.maximum.accumulate(last)
            ok = last >= 0
            since_res[ok, j] = np.minimum(idx_t[ok] - last[ok], 200)
            win = ok & (idx_t - last <= 63)
            gap[win, j] = rel[last[win], j]
            vspike[win, j] = (vol[last[win], j] / np.maximum(vmed[last[win], j], 1))
            base = cum_rel[np.maximum(last[win] - 1, 0), j]
            drift[win, j] = cum_rel[win, j] - base
    m = ev.get("meetings", pd.DataFrame())
    if len(m):
        m = tick(m); m = m[m["ticker"].isin(col_of) & m["purpose"].str.contains("result", case=False, na=False)].dropna(subset=["meeting"])
        m = m.assign(known=_effective_day(m["announced"].fillna(m["meeting"] - pd.Timedelta(days=2)), days),
                     mpos=days.searchsorted(m["meeting"].dt.normalize().values))
        for sym, g in m.groupby("ticker"):
            j = col_of[sym]
            for kp, mp in zip(g["known"].values, g["mpos"].values):
                if kp < mp and kp < T:
                    seg = slice(kp, min(mp, T))
                    v = (mp - idx_t[seg]).astype("float32")
                    cur = to_meet[seg, j]
                    to_meet[seg, j] = np.where(np.isnan(cur), v, np.minimum(cur, v))
    a = ev.get("actions", pd.DataFrame())
    if len(a):
        a = tick(a); a = a[a["ticker"].isin(col_of)].dropna(subset=["ex_date"])
        a = a.assign(pos=days.searchsorted(a["ex_date"].dt.normalize().values)).query("pos < @T")
        for (sym, kind), g in a.groupby(["ticker", "kind"]):
            if kind not in ("dividend", "bonus", "split"):
                continue
            j = col_of[sym]; tgt = since_div if kind == "dividend" else since_bs
            last = np.full(T, -1); last[np.unique(g["pos"].values)] = np.unique(g["pos"].values)
            last = np.maximum.accumulate(last); ok = last >= 0
            v = np.minimum(idx_t[ok] - last[ok], 250).astype("float32")
            tgt[ok, j] = np.where(np.isnan(tgt[ok, j]), v, np.minimum(tgt[ok, j], v))

    mk = lambda arr: (lambda: pd.DataFrame(arr, index=days, columns=close.columns))
    n_tr = (tradable.sum(axis=1) if tradable is not None else close.notna().sum(axis=1)).clip(lower=1)
    season = pd.Series(res_day, index=days).rolling(10, min_periods=1).sum() / n_tr
    stock = {"ev_days_since_results": mk(since_res), "ev_results_gap": mk(gap), "ev_results_vol_spike": mk(vspike),
             "ev_results_drift": mk(drift), "ev_days_to_results_meeting": mk(to_meet),
             "ev_days_since_dividend": mk(since_div), "ev_days_since_bonus_split": mk(since_bs)}
    return stock, {"ev_results_season": season.astype("float32")}


def synthetic_events(close, seed=13):
    """Fake results / meetings / dividends for code tests."""
    r = np.random.RandomState(seed); rows_r, rows_m, rows_a = [], [], []
    for t in close.columns:
        if not t.endswith(".NS"):
            continue
        s = t; off = r.randint(0, 60)
        for d in close.index[off::63]:
            pub = d + pd.Timedelta(hours=r.choice([11, 17]))
            rows_r.append({"ticker": s, "published": pub, "period_end": d - pd.Timedelta(days=40), "consolidated": "", "audited": ""})
            rows_m.append({"ticker": s, "meeting": d, "announced": d - pd.Timedelta(days=10), "purpose": "Financial Results"})
        for d in close.index[off::250]:
            rows_a.append({"ticker": s, "kind": "dividend", "subject": "Dividend", "ex_date": d})
    return {"results": pd.DataFrame(rows_r), "meetings": pd.DataFrame(rows_m), "actions": pd.DataFrame(rows_a)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=None)
    a = ap.parse_args()
    download(days=a.days)
