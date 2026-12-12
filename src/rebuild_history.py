"""Rebuild the NSE price history from the exchange's own daily files, INCLUDING companies that were
later delisted - so the back-test no longer looks only at today's survivors.

Why: the share list used to come from today's NSE/BSE lists, so companies that went bust or were
delisted between 2012 and now were missing. Leaving the losers out flatters every back-test.

Sources (one file per trading day, every NSE share that traded that day):
  - up to 5 Jul 2024: cmDDMONYYYYbhav.csv.zip       (symbol, series, OHLC, prev close, volume, ISIN)
  - from 8 Jul 2024: BhavCopy_NSE_CM_0_0_0_YYYYMMDD_F_0000.csv.zip (new NSE format, same fields)

A company is followed through symbol changes (same ISIN) and through splits (ISIN changes, symbol
stays). Prices are adjusted for splits/bonuses with the exchange's own previous close on the
ex-date. BSE-only shares are kept from the existing data (BSE history files carry no ISIN).

Run (GitHub, see .github/workflows/rebuild.yml):
  python -m src.rebuild_history --year 2015     download one year  -> rebuild/raw_2015.parquet
  python -m src.rebuild_history --combine       build adjusted prices, compare with old, save if good
  python -m src.rebuild_history --selftest      offline test with made-up files
"""
import io, os, re, glob, time, zipfile, argparse, datetime as dt
import numpy as np
import pandas as pd
import requests

from src import data as D

HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                         "(KHTML, like Gecko) Chrome/124.0 Safari/537.36", "Accept": "*/*"}
OLD_URL = "https://nsearchives.nseindia.com/content/historical/EQUITIES/{y}/{mon}/cm{d}{mon}{y}bhav.csv.zip"
NEW_URL = "https://nsearchives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_{ymd}_F_0000.csv.zip"
SERIES = {"EQ", "BE", "BZ", "SM", "ST"}
ADJ_TOL = 0.02
GAP_DAYS = 40            # a symbol unused this many trading days may belong to a new company later
OUT = "rebuild"


def parse_cm(df):
    """Either NSE format -> date, symbol, isin, series, Open, High, Low, Close, Volume, prev_close."""
    df = df.rename(columns=lambda c: str(c).strip())
    if "TckrSymb" in df.columns:
        g = {"symbol": "TckrSymb", "isin": "ISIN", "series": "SctySrs", "Open": "OpnPric", "High": "HghPric",
             "Low": "LwPric", "Close": "ClsPric", "Volume": "TtlTradgVol", "prev_close": "PrvsClsgPric", "date": "TradDt"}
    else:
        g = {"symbol": "SYMBOL", "isin": "ISIN", "series": "SERIES", "Open": "OPEN", "High": "HIGH", "Low": "LOW",
             "Close": "CLOSE", "Volume": "TOTTRDQTY", "prev_close": "PREVCLOSE", "date": "TIMESTAMP"}
    out = pd.DataFrame({k: df[v] for k, v in g.items() if v in df.columns})
    for k in ("symbol", "isin", "series"):
        out[k] = out[k].astype(str).str.strip()
    for k in ("Open", "High", "Low", "Close", "Volume", "prev_close"):
        out[k] = pd.to_numeric(out[k], errors="coerce")
    out = out[out["series"].isin(SERIES)].dropna(subset=["Close"])
    out["date"] = pd.to_datetime(out["date"].astype(str).str.strip(), dayfirst=True, errors="coerce", format="mixed")
    return out.drop_duplicates("symbol", keep="first")


def fetch_day(day, sess):
    if day >= dt.date(2024, 7, 8):
        url = NEW_URL.format(ymd=day.strftime("%Y%m%d"))
    else:
        url = OLD_URL.format(y=day.year, mon=day.strftime("%b").upper(), d=day.strftime("%d"))
    for attempt in range(3):
        try:
            r = sess.get(url, timeout=40)
            if r.status_code == 200 and r.content[:2] == b"PK":
                with zipfile.ZipFile(io.BytesIO(r.content)) as z:
                    df = parse_cm(pd.read_csv(z.open(z.namelist()[0])))
                df["date"] = pd.Timestamp(day)            # trust the file's day, not its text date
                return df
            if r.status_code == 404:
                return None                                # holiday / no file
        except Exception:
            time.sleep(2 + 3 * attempt)
    return None


def download_year(year, until=None):
    os.makedirs(OUT, exist_ok=True)
    sess = requests.Session(); sess.headers.update(HEADERS)
    first = dt.date(year, 1, 1); last = min(dt.date(year, 12, 31), until or dt.date.today())
    days = [first + dt.timedelta(days=i) for i in range((last - first).days + 1)]
    days = [d for d in days if d.weekday() < 5]
    parts, miss, t0 = [], 0, time.time()
    for i, d in enumerate(days):
        df = fetch_day(d, sess)
        if df is None or df.empty:
            miss += 1
        else:
            parts.append(df)
        if (i + 1) % 50 == 0:
            print(f"  {year}: {i+1}/{len(days)} days, {len(parts)} files, {(time.time()-t0)/60:.1f} min", flush=True)
        time.sleep(0.3)
    raw = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
    raw.to_parquet(os.path.join(OUT, f"raw_{year}.parquet"), index=False)
    print(f"{year}: {len(parts)} trading days, {raw['symbol'].nunique() if len(raw) else 0} symbols, "
          f"{miss} weekdays without a file, {(time.time()-t0)/60:.1f} min")
    return raw


def link_companies(raw):
    """Give every row a company id that survives symbol changes (same ISIN) and splits (same symbol)."""
    raw = raw.sort_values(["date", "symbol"]).reset_index(drop=True)
    days = np.sort(raw["date"].unique()); day_no = {d: i for i, d in enumerate(days)}
    by_sym, by_isin, last_seen, names = {}, {}, {}, {}
    ent = np.empty(len(raw), dtype=np.int64); nxt = 0
    for i, (d, s, isin) in enumerate(zip(raw["date"].values, raw["symbol"].values, raw["isin"].values)):
        k = day_no[d]
        e = by_sym.get(s)
        if e is not None and k - last_seen[e] > GAP_DAYS:
            e = None                                       # symbol re-used after a long gap: new company
        if e is None and isin and isin != "nan":
            e2 = by_isin.get(isin)
            if e2 is not None and k - last_seen[e2] <= GAP_DAYS:
                e = e2
        if e is None:
            e = nxt; nxt += 1
        by_sym[s] = e
        if isin and isin != "nan":
            by_isin[isin] = e
        last_seen[e] = k; names[e] = s
        ent[i] = e
    raw["company"] = ent
    # ticker = latest symbol; if two companies end with the same symbol, the older gets a suffix
    last_day = raw.groupby("company")["date"].max()
    latest = pd.Series(names)
    tick = {}
    for sym, grp in latest.groupby(latest):
        comps = sorted(grp.index, key=lambda c: last_day[c], reverse=True)
        for j, c in enumerate(comps):
            tick[c] = f"{sym}.NS" if j == 0 else f"{sym}_OLD{pd.Timestamp(last_day[c]).year}.NS"
    raw["ticker"] = raw["company"].map(tick)
    return raw


def action_factors(path="events/actions.parquet"):
    """Price factor for each NSE bonus / split, from the exchange's corporate-action list.
    'Bonus a:b' = a new shares for every b held -> prices before x b/(a+b); split Rs X -> Rs Y -> x Y/X."""
    if not os.path.exists(path):
        return pd.DataFrame(columns=["symbol", "ex_date", "fa"])
    a = pd.read_parquet(path)
    a = a[a["kind"].isin(["bonus", "split"])].dropna(subset=["ex_date"]).copy()
    out = []
    for t, subj, ex in zip(a["ticker"].astype(str), a["subject"].astype(str), pd.to_datetime(a["ex_date"])):
        f = 1.0
        for x, y in re.findall(r"bonus\s*(\d+)\s*:\s*(\d+)", subj, flags=re.I):
            x, y = float(x), float(y)
            if x > 0 and y > 0:
                f *= y / (x + y)
        m = re.search(r"split.*?(?:rs|re)\.?\s*(\d+(?:\.\d+)?)\s*/?-?.*?to\s*(?:rs|re)\.?\s*(\d+(?:\.\d+)?)", subj, flags=re.I)
        if m:
            fx, fy = float(m.group(1)), float(m.group(2))
            if fx > 0 and 0 < fy < fx:
                f *= fy / fx
        if f != 1.0:
            out.append((t[:-3] if t.endswith(".NS") else t, ex.normalize(), f))
    d = pd.DataFrame(out, columns=["symbol", "ex_date", "fa"])
    return d.groupby(["symbol", "ex_date"], as_index=False)["fa"].prod()


def adjusted_wide(raw, actions=None):
    """Wide adjusted OHLCV tables. Factor on an ex-date = exchange prev close / our previous close; where the
    exchange did not adjust its prev close (older files), the bonus/split list fills in when the price jumped."""
    raw = raw.sort_values(["ticker", "date"])
    prev = raw.groupby("ticker")["Close"].shift(1)
    ratio = (raw["prev_close"] / prev).where(prev > 0)
    f = ratio.where(((ratio - 1).abs() > ADJ_TOL) & (ratio > 0.02) & (ratio < 50), 1.0).fillna(1.0)
    if actions is not None and len(actions):
        r2 = raw[["symbol", "date"]].reset_index().assign(date=lambda d: pd.to_datetime(d["date"]).astype("datetime64[ns]")).sort_values("date")
        ac = actions.assign(ex_date=pd.to_datetime(actions["ex_date"]).astype("datetime64[ns]")).sort_values("ex_date")
        mt = pd.merge_asof(r2, ac, left_on="date", right_on="ex_date", by="symbol", direction="backward",
                           tolerance=pd.Timedelta(days=5)).set_index("index").reindex(raw.index)
        hit = mt["fa"]
        prev_date = pd.to_datetime(raw.groupby("ticker")["date"].shift(1))
        first = hit.notna() & ~(prev_date >= mt["ex_date"])          # first trading day on/after the ex-date
        obs = (raw["Close"] / prev).where(prev > 0)
        closer = (np.log(obs) - np.log(hit)).abs() < np.log(obs).abs()
        use = first & (f == 1.0) & closer.fillna(False)
        f = f.where(~use, hit)
        print(f"Bonus/split list used for {int(use.sum()):,} adjustments the exchange files did not carry")
    # each row's multiplier = product of factors on all LATER rows of the same ticker
    logf = np.log(f.values)
    raw["_lf"] = logf
    raw["_mult"] = np.exp(raw.groupby("ticker")["_lf"].transform(lambda s: s[::-1].cumsum()[::-1].shift(-1).fillna(0)))
    n_adj = int((f != 1.0).sum())
    out = {}
    for k in ("Open", "High", "Low", "Close"):
        out[k] = raw.assign(v=raw[k] * raw["_mult"]).pivot_table(index="date", columns="ticker", values="v", aggfunc="last")
    out["Volume"] = raw.assign(v=raw["Volume"] / raw["_mult"]).pivot_table(index="date", columns="ticker", values="v", aggfunc="last")
    return {k: v.astype("float32") for k, v in out.items()}, n_adj


def compare(new_close, old_close):
    common = [t for t in new_close.columns if t in old_close.columns]
    rn = new_close[common].pct_change(fill_method=None); ro = old_close[common].reindex(rn.index).pct_change(fill_method=None)
    corr = rn.corrwith(ro).dropna()
    big = (rn - ro).abs()
    return {"common_shares": len(common), "median_corr": float(corr.median()) if len(corr) else float("nan"),
            "share_corr_above_0.98": float((corr > 0.98).mean()) if len(corr) else float("nan"),
            "share_days_return_gap_over_5pct": float((big > 0.05).sum().sum() / max(big.notna().sum().sum(), 1))}


def diagnose(new_close, old_close, raw):
    """Where do the rebuilt and old prices disagree, and which side looks wrong?"""
    common = [t for t in new_close.columns if t in old_close.columns]
    rn = new_close[common].pct_change(fill_method=None); ro = old_close[common].reindex(rn.index).pct_change(fill_method=None)
    both = rn.notna() & ro.notna()
    corr = rn.corrwith(ro).dropna()
    live = both & (ro != 0) & (rn != 0)                      # leave out days one side shows no trade
    corr_live = rn.where(live).corrwith(ro.where(live)).dropna()
    gap = (rn - ro).abs().where(both)
    nj = (rn.abs() > 0.2) & (ro.abs() < 0.08) & (ro != 0) & both   # rebuilt jumps, old calm (old 0% = stale)
    oj = (ro.abs() > 0.2) & (rn.abs() < 0.08) & both          # old jumps, rebuilt calm
    bj = (gap > 0.2) & (rn.abs() > 0.2) & (ro.abs() > 0.2)
    n = max(int(both.sum().sum()), 1)
    # days since the share last traded on NSE (long gaps make one-day returns differ)
    td = raw.sort_values(["ticker", "date"]).assign(gapdays=lambda d: d.groupby("ticker")["date"].diff().dt.days)
    gd = td.pivot_table(index="date", columns="ticker", values="gapdays", aggfunc="last").reindex_like(rn)
    nj_after_gap = int((nj & (gd > 7)).sum().sum())
    st = nj.stack(); st = st[st]
    ex = [(t, d.date(), round(float(rn.at[d, t]) * 100, 1), round(float(ro.at[d, t]) * 100, 1)) for d, t in st.index[:25]]
    st2 = oj.stack(); st2 = st2[st2]
    ex2 = [(t, d.date(), round(float(rn.at[d, t]) * 100, 1), round(float(ro.at[d, t]) * 100, 1)) for d, t in st2.index[:15]]
    out = {"share_corr_above_0.98_on_days_both_traded": float((corr_live > 0.98).mean()) if len(corr_live) else float("nan"),
           "median_corr_on_days_both_traded": float(corr_live.median()) if len(corr_live) else float("nan"),
           "corr_deciles": [round(float(x), 3) for x in corr.quantile([.05, .1, .2, .3, .5]).values],
           "share_days_compared": n,
           "rebuilt_jumps_old_calm": int(nj.sum().sum()), "of_which_after_a_trading_gap": nj_after_gap,
           "old_jumps_rebuilt_calm": int(oj.sum().sum()), "both_jump_differently": int(bj.sum().sum()),
           "share_days_with_zero_old_return_but_rebuilt_moves": int((both & (ro == 0) & (rn.abs() > 0.01)).sum().sum())}
    return out, ex, ex2


def patch_with_old(new, old_close):
    """A big one-day jump in the NSE files on a day the old (Yahoo) prices were calm is almost always a
    corporate action the NSE list missed (demerger, rights, odd bonus). Adjust the earlier prices by it."""
    rn = new["Close"].pct_change(fill_method=None)
    common = [t for t in rn.columns if t in old_close.columns]
    ro = old_close[common].reindex(rn.index).pct_change(fill_method=None)
    rc = rn[common]
    nj = (rc.abs() > 0.2) & (ro.abs() < 0.08) & (ro != 0) & rc.notna() & ro.notna()   # old 0% = no trade that day
    fac = pd.DataFrame(1.0, index=rn.index, columns=rn.columns)
    fac.loc[:, common] = ((1 + rc) / (1 + ro)).where(nj, 1.0).values
    # earlier prices x product of factors on all later days
    mult = fac.iloc[::-1].cumprod().iloc[::-1].shift(-1).fillna(1.0)
    out = {k: (v * mult if k != "Volume" else v / mult).astype("float32") for k, v in new.items()}
    return out, int(nj.sum().sum())


def remap_side_data(raw, root="data"):
    """Delivery % and F&O rows are stored by the symbol of that day; map old symbols to the company ticker."""
    m = raw[["date", "symbol", "ticker"]].copy(); m["symbol"] = m["symbol"] + ".NS"
    p = os.path.join(root, "delivery.parquet")
    if os.path.exists(p):
        dl = pd.read_parquet(p); dl["date"] = pd.to_datetime(dl["date"])
        dl = dl.merge(m.rename(columns={"symbol": "ticker", "ticker": "company"}), on=["date", "ticker"], how="left")
        changed = int((dl["company"].notna() & (dl["company"] != dl["ticker"])).sum())
        dl["ticker"] = dl["company"].fillna(dl["ticker"]); dl = dl.drop(columns="company")
        dl.drop_duplicates(["date", "ticker"], keep="last").to_parquet(p, index=False)
        print(f"Delivery rows moved to their company's ticker: {changed:,}")
    p = os.path.join(root, "fo_daily.parquet")
    if os.path.exists(p):
        fo = pd.read_parquet(p); fo["date"] = pd.to_datetime(fo["date"])
        mm = m.assign(symbol=m["symbol"].str[:-3], new=m["ticker"].str[:-3])[["date", "symbol", "new"]]
        fo = fo.merge(mm, on=["date", "symbol"], how="left")
        stock = ~fo["is_index"].astype(bool)
        changed = int((stock & fo["new"].notna() & (fo["new"] != fo["symbol"])).sum())
        fo.loc[stock & fo["new"].notna(), "symbol"] = fo.loc[stock & fo["new"].notna(), "new"]
        fo.drop(columns="new").to_parquet(p, index=False)
        print(f"F&O rows moved to their company's ticker: {changed:,}")


def combine(cfg_start="2012-01-01", min_history=250, root="data", check_only=False):
    files = sorted(glob.glob(os.path.join(OUT, "raw_*.parquet")))
    raw = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
    raw = raw[raw["date"] >= pd.Timestamp(cfg_start)]
    print(f"Raw NSE rows: {len(raw):,} from {len(files)} yearly files, {raw['date'].nunique():,} trading days")
    raw = link_companies(raw)
    new, n_adj = adjusted_wide(raw, action_factors())
    keep = new["Close"].columns[new["Close"].notna().sum() >= min_history]
    new = {k: v.reindex(columns=keep) for k, v in new.items()}
    old = D.load_prices(root)
    lines = [f"# Price history rebuild ({pd.Timestamp.today().date()})", ""]
    last = new["Close"].apply(lambda s: s.last_valid_index())
    gone = last[last < new["Close"].index.max() - pd.Timedelta(days=60)]
    lines += [f"- NSE companies with at least {min_history} days: {len(keep):,}",
              f"- of which stopped trading (delisted / suspended) before the end: {len(gone):,}",
              f"- split / bonus adjustments applied: {n_adj:,}",
              f"- trading days: {new['Close'].shape[0]:,} ({new['Close'].index.min().date()} to {new['Close'].index.max().date()})", ""]
    ok = True
    if old and "Close" in old:
        new, n_fix = patch_with_old(new, old["Close"])
        lines += [f"- corporate actions missing from the NSE list, adjusted using the old prices: {n_fix:,}", ""]
        cmp = compare(new["Close"], old["Close"])
        lines += ["## Check against the old (Yahoo-based) prices", ""] + [f"- {k}: {v:.4f}" if isinstance(v, float) else f"- {k}: {v}" for k, v in cmp.items()] + [""]
        dg, ex, ex2 = diagnose(new["Close"], old["Close"], raw)
        lines += ["## Where the two disagree", ""] + [f"- {k}: {v}" for k, v in dg.items()] + [""]
        lines += ["Rebuilt jumps while old was calm (ticker, date, rebuilt %, old %):", ""] + [f"- {e}" for e in ex] + [""]
        lines += ["Old jumps while rebuilt was calm:", ""] + [f"- {e}" for e in ex2] + [""]
        # Accept when daily moves agree closely, and where they clash the rebuilt side is not the one making jumps
        # (a jump only in the rebuilt data would mean a missed split/bonus).
        clean = dg["rebuilt_jumps_old_calm"] - dg["of_which_after_a_trading_gap"]
        ok = (cmp["median_corr"] > 0.97 and cmp["share_days_return_gap_over_5pct"] < 0.003
              and (cmp["share_corr_above_0.98"] > 0.8 or dg["share_corr_above_0.98_on_days_both_traded"] > 0.8)
              and clean <= max(dg["old_jumps_rebuilt_calm"], 1) and clean / dg["share_days_compared"] < 2e-4)
        lines += [f"Unexplained rebuilt-only jumps: {clean} ({clean / dg['share_days_compared']:.6f} of share-days)", ""]
        if check_only:
            ok = False; lines += ["(check only - nothing saved)", ""]
        bse_only = [t for t in old["Close"].columns if t.endswith(".BO")]
        nse_missing = [t for t in old["Close"].columns if t.endswith(".NS") and t not in new["Close"].columns]
        lines += [f"- BSE-only shares kept from the old data: {len(bse_only):,}",
                  f"- old NSE tickers not in the rebuild (kept from old data): {len(nse_missing):,}", ""]
        if ok:
            idx = new["Close"].index.union(old["Close"].index)
            merged = {}
            for k in D.FIELDS:
                if k not in new:
                    continue
                extra = old[k][bse_only + nse_missing] if k in old else None
                merged[k] = pd.concat([new[k].reindex(idx), extra.reindex(idx)], axis=1) if extra is not None else new[k].reindex(idx)
            os.makedirs(os.path.join(root, "pre_rebuild"), exist_ok=True)
            for k, v in old.items():
                v.to_parquet(os.path.join(root, "pre_rebuild", f"prices_{k.lower()}.parquet"))
            D.save_prices(merged, root)
            remap_side_data(raw, root)
            raw[["date", "symbol", "isin", "ticker"]].to_parquet(os.path.join(root, "nse_symbol_map.parquet"), index=False)
            lines += [f"**Saved.** New price tables: {merged['Close'].shape[1]:,} shares. The old tables are kept in data/pre_rebuild/.", ""]
        else:
            lines += ["**NOT saved** - the rebuilt prices do not match the old ones closely enough; keeping the old data.", ""]
    else:
        D.save_prices(new, root); remap_side_data(raw, root)
        lines += ["**Saved** (no old data to compare with).", ""]
    os.makedirs("reports", exist_ok=True)
    open("reports/rebuild_report.md", "w").write("\n".join(lines))
    print("\n".join(lines))
    return ok


def selftest():
    """Made-up files: a rename (same ISIN), a 1:2 split (new ISIN, same symbol), a delisting, a re-used symbol."""
    days = pd.bdate_range("2015-01-01", periods=400)
    rows = []
    for i, d in enumerate(days):
        # company A: symbol AAA until day 150 then renamed AAB (same ISIN); split 1:2 on day 250 (new ISIN)
        sym = "AAA" if i < 150 else "AAB"; isin = "INA1" if i < 250 else "INA2"
        px = 100 * 1.001 ** i; px_t = px / 2 if i >= 250 else px
        prev_t = (100 * 1.001 ** (i - 1)) / (2 if i >= 250 else 1)
        rows.append(dict(date=d, symbol=sym, isin=isin, series="EQ", Open=px_t, High=px_t, Low=px_t, Close=px_t, Volume=1000, prev_close=prev_t))
        if i < 200:      # company B delisted after day 200
            rows.append(dict(date=d, symbol="BBB", isin="INB1", series="EQ", Open=50, High=50, Low=50, Close=50 - i * 0.1, Volume=500, prev_close=50 - (i - 1) * 0.1))
        if i >= 300:     # company C re-uses symbol BBB much later
            rows.append(dict(date=d, symbol="BBB", isin="INC1", series="EQ", Open=10, High=10, Low=10, Close=10, Volume=100, prev_close=10))
    raw = link_companies(pd.DataFrame(rows))
    new, n = adjusted_wide(raw)
    c = new["Close"]
    r = c["AAB.NS"].pct_change().dropna()
    print("tickers:", sorted(c.columns), "| adjustments:", n)
    print("A continuous through rename+split:", bool((r.sub(0.001).abs() < 1e-4).all()), "| A days:", c["AAB.NS"].notna().sum())
    print("B delisted kept:", "BBB_OLD2015.NS" in c.columns, "| C new company:", c["BBB.NS"].notna().sum(), "days")
    old = pd.DataFrame({"AAB.NS": 100 * 1.001 ** np.arange(400)}, index=days)
    print("compare:", compare(c, old))
    # parser checks for both file formats
    oldfmt = pd.DataFrame({"SYMBOL": ["X"], "SERIES": ["EQ"], "OPEN": [1], "HIGH": [2], "LOW": [0.5], "CLOSE": [1.5], "LAST": [1.5],
                           "PREVCLOSE": [1.4], "TOTTRDQTY": [10], "TOTTRDVAL": [15], "TIMESTAMP": ["01-JAN-2015"], "TOTALTRADES": [3], "ISIN": ["INX"]})
    newfmt = pd.DataFrame({"TradDt": ["2024-07-08"], "TckrSymb": ["X"], "SctySrs": ["EQ"], "ISIN": ["INX"], "OpnPric": [1], "HghPric": [2],
                           "LwPric": [0.5], "ClsPric": [1.5], "PrvsClsgPric": [1.4], "TtlTradgVol": [10], "FinInstrmTp": ["STK"]})
    print(parse_cm(oldfmt).iloc[0].to_dict()); print(parse_cm(newfmt).iloc[0].to_dict())


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--year", type=int); ap.add_argument("--combine", action="store_true"); ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--check-only", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest()
    elif a.year:
        download_year(a.year)
    elif a.combine:
        import yaml
        cfg = yaml.safe_load(open("config.yaml"))
        combine(cfg["data"]["start_date"], cfg["data"]["min_history_days"], check_only=a.check_only)
