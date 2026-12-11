"""Delivery % (share of traded quantity actually taken into demat) from NSE's daily file.

High delivery on a rising day is often read as "serious" buying; a sudden delivery spike
versus a share's usual level can mark accumulation. The model decides if it helps.

Stored in data/delivery.parquet (columns: date, ticker, deliv_per) - the daily bhavcopy
update in src/bhav.py appends to the same file.
"""
import os, time
import numpy as np
import pandas as pd

from src import bhav as BH

CACHE = "data/delivery.parquet"
MISSING = "data/delivery_missing.txt"


def update_delivery(trading_days, start="2012-01-01", pause=0.3, max_minutes=90):
    have = pd.read_parquet(CACHE) if os.path.exists(CACHE) else pd.DataFrame(columns=["date", "ticker", "deliv_per"])
    done = set(pd.to_datetime(have["date"]).dt.date) if len(have) else set()
    missing = set(open(MISSING).read().split()) if os.path.exists(MISSING) else set()
    todo = [d.date() for d in trading_days if d >= pd.Timestamp(start) and d.date() not in done
            and d.strftime("%Y-%m-%d") not in missing]
    print(f"Delivery days to download: {len(todo)} (already have {len(done)})", flush=True)
    rows, t0, new_missing, fails_in_row = [], time.time(), [], 0
    for i, day in enumerate(reversed(todo)):                     # newest first: most useful if time runs out
        if time.time() - t0 > max_minutes * 60:
            print("Delivery download time limit reached; the rest continues next run", flush=True); break
        txt = BH._get(BH.NSE_URL.format(dmy=day.strftime("%d%m%Y")))
        df = None
        if txt:
            try:
                df = BH.parse_nse(txt)[["ticker", "deliv_per"]].dropna()
            except Exception:
                df = None
        if df is None or not len(df):
            new_missing.append(day.strftime("%Y-%m-%d")); fails_in_row += 1
            if fails_in_row >= 60:
                if rows or done:                                  # archive does not go back further
                    print(f"  no NSE delivery files before {day}; stopping", flush=True)
                    new_missing += [d.strftime("%Y-%m-%d") for d in todo if d < day]
                else:                                             # NSE unreachable: try again next run
                    print("  NSE delivery files not reachable; skipping for now", flush=True)
                    new_missing = []
                break
        else:
            fails_in_row = 0
            df["date"] = pd.Timestamp(day); rows.append(df)
        if (i + 1) % 250 == 0:
            print(f"  delivery {i+1}/{len(todo)} days", flush=True)
        time.sleep(pause)
    if rows:
        new = pd.concat(rows, ignore_index=True)
        new["deliv_per"] = new["deliv_per"].astype("float32")
        have = pd.concat([have, new], ignore_index=True) if len(have) else new
        have = have.drop_duplicates(["date", "ticker"], keep="last")
        os.makedirs("data", exist_ok=True); have.to_parquet(CACHE, index=False)
    old = [d for d in new_missing if pd.Timestamp(d) < pd.Timestamp.today() - pd.Timedelta(days=7)]
    if old:
        open(MISSING, "a").write("\n".join(old) + "\n")
    n = pd.to_datetime(have["date"]).nunique() if len(have) else 0
    print(f"Delivery data: {n} days stored", flush=True)
    return have


def load_delivery():
    return pd.read_parquet(CACHE) if os.path.exists(CACHE) else None


def delivery_features(dl, close, tradable=None):
    """Returns stock features (name -> lazy date x ticker table)."""
    if dl is None or not len(dl):
        return {}
    dl = dl.copy(); dl["date"] = pd.to_datetime(dl["date"])
    w = dl.pivot_table(index="date", columns="ticker", values="deliv_per", aggfunc="last")
    dp = w.reindex(index=close.index, columns=close.columns).astype("float32")
    if dp.notna().sum().sum() == 0:
        return {}
    ret1 = close.pct_change(fill_method=None)
    m20, s20 = dp.rolling(20, min_periods=10).mean(), dp.rolling(20, min_periods=10).std()
    z = (dp - m20) / (s20 + 1e-6)
    return {
        "dl_pct": lambda: dp,
        "dl_avg5": lambda: dp.rolling(5, min_periods=3).mean(),
        "dl_z20": lambda: z,
        "dl_vs_60": lambda: dp.rolling(5, min_periods=3).mean() / (dp.rolling(60, min_periods=30).mean() + 1e-6),
        "dl_up_days": lambda: (z * np.sign(ret1)).rolling(5, min_periods=3).mean(),    # high delivery on up days
        "dl_rank": lambda: (dp.rolling(5, min_periods=3).mean().where(tradable) if tradable is not None
                            else dp.rolling(5, min_periods=3).mean()).rank(axis=1, pct=True),
    }


def synthetic_delivery(close, seed=11):
    rng = np.random.RandomState(seed)
    nse = [c for c in close.columns][: max(1, int(len(close.columns) * 0.7))]
    base = rng.uniform(25, 65, len(nse))
    vals = np.clip(base + rng.normal(0, 8, (len(close.index), len(nse))), 2, 100)
    w = pd.DataFrame(vals, index=close.index, columns=nse)
    w.iloc[: len(close.index) // 4] = np.nan                                   # history starts later
    out = w.stack().rename("deliv_per").reset_index()
    out.columns = ["date", "ticker", "deliv_per"]
    return out
