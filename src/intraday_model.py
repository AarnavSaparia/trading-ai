"""Phase 3: intraday timing model.

The daily ranker decides WHAT to buy/sell (decided at yesterday's close). This model decides WHEN
during the day to do it, using the 5-minute bars recorded by Phase 2.

At every 5-minute bar it predicts the share's return from now until today's close.
- Buying: buy at the first bar where the model expects the price to RISE more than a threshold
  (buying now beats waiting); if that never happens, buy at the close as before.
- Selling: sell at the first bar where it expects the price to FALL more than a threshold.
Saving = how much better the fill is than the close price (in basis points, 1 bp = 0.01%).

Tested honestly: trained on the earlier days, judged only on later days it never saw;
thresholds are chosen on the training days only.

Run: python -m src.intraday_model            (needs intraday/*.parquet)
     python -m src.intraday_model --synthetic
"""
import os, glob, json, argparse, time
import numpy as np
import pandas as pd
import lightgbm as lgb

FEATS = ["ret_open", "r1", "r3", "r6", "r12", "dist_vwap", "pos_range", "tod", "vol_frac",
         "range_so_far", "gap", "prev_ret", "prev_range", "mkt_ret_open", "rel_mkt", "mkt_r3"]
PARAMS = dict(n_estimators=400, learning_rate=0.03, num_leaves=31, min_child_samples=2000,
              subsample=0.7, subsample_freq=1, colsample_bytree=0.8, reg_lambda=5.0, verbose=-1, n_jobs=-1)


def load_bars(folder="intraday"):
    files = sorted(glob.glob(os.path.join(folder, "5min_*.parquet")))
    if not files:
        raise SystemExit("No 5-minute bars found - run Phase 2 first")
    df = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
    return df.drop_duplicates(["time", "ticker"]).sort_values(["ticker", "time"]).reset_index(drop=True)


def synthetic_bars(n_tickers=120, n_days=60, seed=3, revert=0.85):
    """Fake 5-minute bars with a little mean reversion (so there is something to learn)."""
    rng = np.random.RandomState(seed)
    days = pd.bdate_range("2026-09-01", periods=n_days)
    times = pd.timedelta_range("09:15:00", "15:25:00", freq="5min")
    rows = []
    for t in range(n_tickers):
        px = 100 * np.exp(rng.normal(0, 0.3))
        for d in days:
            px *= np.exp(rng.normal(0, 0.012))
            dev, path = 0.0, []
            for _ in times:
                dev = revert * dev + rng.normal(0, 0.0015)       # revert<1: temporary moves partly revert
                path.append(px * np.exp(dev))
            path = np.array(path)
            rows.append(pd.DataFrame({"time": d + times, "ticker": f"S{t}.NS", "open": path * (1 + rng.normal(0, 3e-4, len(path))),
                                      "high": path * 1.001, "low": path * 0.999, "close": path,
                                      "volume": rng.lognormal(8, 0.5, len(path))}))
            px = path[-1]
    return pd.concat(rows, ignore_index=True)


def build(df):
    df = df[(df["time"].dt.time >= pd.Timestamp("09:15").time()) & (df["time"].dt.time <= pd.Timestamp("15:25").time())].copy()
    df = df[(df["close"] > 0) & df["close"].notna()]
    df["date"] = df["time"].dt.normalize()
    g = df.groupby(["ticker", "date"], sort=False)
    df["day_open"] = g["open"].transform("first")
    df["day_close"] = g["close"].transform("last")
    df["ret_open"] = df["close"] / df["day_open"] - 1
    for n in (1, 3, 6, 12):
        df[f"r{n}"] = g["close"].pct_change(n)
    pv = (df["close"] * df["volume"]).groupby([df["ticker"], df["date"]]).cumsum()
    cv = g["volume"].cumsum()
    df["dist_vwap"] = df["close"] / (pv / cv.replace(0, np.nan)) - 1
    hi, lo = g["high"].cummax(), g["low"].cummin()
    df["pos_range"] = (df["close"] - lo) / (hi - lo).replace(0, np.nan)
    df["range_so_far"] = hi / lo - 1
    mins = (df["time"].dt.hour * 60 + df["time"].dt.minute) - (9 * 60 + 15)
    df["tod"] = mins / 375.0
    # previous-day information (per share)
    daily = g.agg(d_open=("open", "first"), d_close=("close", "last"), d_high=("high", "max"),
                  d_low=("low", "min"), d_vol=("volume", "sum")).reset_index().sort_values(["ticker", "date"])
    dg = daily.groupby("ticker")
    daily["prev_close"] = dg["d_close"].shift(1)
    daily["prev_ret"] = daily["prev_close"] / dg["d_close"].shift(2) - 1
    daily["prev_range"] = dg["d_high"].shift(1) / dg["d_low"].shift(1) - 1
    daily["avg_vol5"] = dg["d_vol"].transform(lambda s: s.shift(1).rolling(5, min_periods=2).mean())
    df = df.merge(daily[["ticker", "date", "prev_close", "prev_ret", "prev_range", "avg_vol5"]], on=["ticker", "date"], how="left")
    df["gap"] = df["day_open"] / df["prev_close"] - 1
    df["vol_frac"] = df.groupby(["ticker", "date"])["volume"].cumsum() / df["avg_vol5"]
    m = df.groupby("time").agg(mkt_ret_open=("ret_open", "mean"), mkt_r3=("r3", "mean"))
    df = df.merge(m, left_on="time", right_index=True, how="left")
    df["rel_mkt"] = df["ret_open"] - df["mkt_ret_open"]
    df["y_abs"] = (df["day_close"] / df["close"] - 1).clip(-0.1, 0.1)      # return from now to the close
    # learn the share's own move vs the whole market (market direction for the rest of the day is mostly noise)
    df["y"] = df["y_abs"] - df.groupby("time")["y_abs"].transform("mean")
    for c in FEATS + ["y", "y_abs"]:
        df[c] = df[c].astype("float32")
    df = df.replace([np.inf, -np.inf], np.nan)
    return df


def daily_ic(df, pred):
    t = pd.DataFrame({"p": pred, "y": df["y"].values, "t": df["time"].values})
    return float(t.groupby("t").apply(lambda g: g["p"].corr(g["y"], method="spearman") if len(g) > 20 else np.nan,
                                      include_groups=False).mean())


def timing_saving(df, pred, thr, side):
    """Average saving in bp vs trading at the close, if every share-day were a buy (or sell).
    Returns (saving, saving after removing the whole market's move at that moment, share of trades done early)."""
    d = df[["ticker", "date", "time", "close", "day_close", "tod"]].copy()
    d["p"] = pred
    d["rel"] = d["close"] / d["day_close"]
    d["mkt"] = d.groupby("time")["rel"].transform("mean")           # where the average share was vs its close
    d = d[(d["tod"] >= 15 / 375) & (d["tod"] <= 355 / 375)]            # trade between 09:30 and 15:10
    hit = d["p"] > thr if side == "buy" else d["p"] < -thr
    first = d[hit].groupby(["ticker", "date"], sort=False).head(1).set_index(["ticker", "date"])[["rel", "mkt"]]
    keys = d.groupby(["ticker", "date"], sort=False).size().index
    first = first.reindex(keys)
    early = first["rel"].notna().mean()
    rel = first["rel"].fillna(1.0); mkt = first["mkt"].fillna(1.0)
    if side == "buy":
        s_abs, s_adj = 1 - rel, mkt - rel
    else:
        s_abs, s_adj = rel - 1, rel - mkt
    return float(s_abs.mean() * 1e4), float(s_adj.mean() * 1e4), float(early)


def benchmarks(df):
    d = df.groupby(["ticker", "date"], sort=False).agg(o=("day_open", "first"), c=("day_close", "last"))
    vw = df.assign(pv=df["close"] * df["volume"]).groupby(["ticker", "date"], sort=False)
    vwap = vw["pv"].sum() / vw["volume"].sum()
    return {"buy_open": float(((d["c"] - d["o"]) / d["c"]).mean() * 1e4),
            "buy_vwap": float(((d["c"] - vwap) / d["c"]).mean() * 1e4)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--synthetic", action="store_true")
    a = ap.parse_args()
    t0 = time.time()
    raw = synthetic_bars() if a.synthetic else load_bars()
    print(f"Bars: {len(raw):,} | shares: {raw['ticker'].nunique()} | days: {raw['time'].dt.date.nunique()}", flush=True)
    df = build(raw); del raw
    days = np.array(sorted(df["date"].unique()))
    n_train = max(int(len(days) * 0.6), min(30, len(days) - 5))
    tr_days, te_days = days[:n_train], days[n_train:]
    usable = df.dropna(subset=["y"]) .loc[lambda x: x["tod"] < 370 / 375]
    tr = usable[usable["date"].isin(tr_days)]; te = usable[usable["date"].isin(te_days)]
    print(f"Training days: {len(tr_days)} ({pd.Timestamp(tr_days[0]).date()} to {pd.Timestamp(tr_days[-1]).date()}) | "
          f"test days: {len(te_days)} ({pd.Timestamp(te_days[0]).date()} to {pd.Timestamp(te_days[-1]).date()})", flush=True)
    # thresholds are chosen on the last quarter of the training days, with a model that did not see them
    k = int(len(tr_days) * 0.75)
    fit_d, val_d = tr[tr["date"].isin(tr_days[:k])], tr[tr["date"].isin(tr_days[k:])]
    inner = lgb.LGBMRegressor(random_state=7, **PARAMS).fit(fit_d[FEATS], fit_d["y"])
    p_val = inner.predict(val_d[FEATS])
    mdl = lgb.LGBMRegressor(random_state=7, **PARAMS).fit(tr[FEATS], tr["y"])
    p_te = mdl.predict(te[FEATS])
    ic_te = daily_ic(te, p_te)
    print(f"Unseen-days IC (per 5-min bar, across shares): {ic_te:.4f}", flush=True)
    qs = np.quantile(np.abs(p_val), [0.5, 0.7, 0.8, 0.9, 0.95, 0.98, 0.99])
    res = {}
    for side in ("buy", "sell"):
        best = max(qs, key=lambda q: timing_saving(val_d, p_val, q, side)[1])
        s_tr, a_tr, _ = timing_saving(val_d, p_val, best, side)
        s_te, a_te, used = timing_saving(te, p_te, best, side)
        res[side] = {"threshold": float(best), "train_saving_bp": round(s_tr, 2), "unseen_saving_bp": round(s_te, 2),
                     "train_adj_bp": round(a_tr, 2), "unseen_adj_bp": round(a_te, 2), "share_of_trades_done_early": round(used, 3)}
        print(f"{side}: unseen-days saving vs close {s_te:+.2f} bp, market-adjusted {a_te:+.2f} bp "
              f"(check days {a_tr:+.2f}), done before close in {used:.0%} of trades", flush=True)
    bm = benchmarks(te)
    # final model on all days
    final = lgb.LGBMRegressor(random_state=7, **PARAMS).fit(usable[FEATS], usable["y"])
    os.makedirs("models", exist_ok=True); os.makedirs("reports", exist_ok=True)
    final.booster_.save_model("models/intraday_timing.txt")
    json.dump({"features": FEATS, "thresholds": {k: v["threshold"] for k, v in res.items()}, "test": res,
               "unseen_IC": ic_te, "train_days": len(tr_days), "test_days": len(te_days)},
              open("models/intraday_timing_info.json", "w"), indent=1)
    imp = pd.Series(final.booster_.feature_importance("gain"), index=FEATS).sort_values(ascending=False)
    worth = res["buy"]["unseen_adj_bp"] > 3 and res["sell"]["unseen_adj_bp"] > 3 and ic_te > 0.01
    lines = ["# Phase 3 report - intraday timing model", "",
             f"5-minute bars: {df['ticker'].nunique()} shares, {len(days)} trading days. "
             f"Trained on the first {len(tr_days)} days, tested on the last {len(te_days)} days it never saw.", "",
             f"Accuracy on unseen days (IC, rank correlation of predicted vs actual rest-of-day return): **{ic_te:.4f}**", "",
             "## Does timing beat trading at the close?", "",
             "Saving per trade in basis points (100 bp = 1%), averaged over every share-day in the unseen days. "
             "Positive = better price than the close.", "",
             "Market-adjusted = the share's own timing gain after removing what the whole market did at that moment "
             "(with only a few weeks of test days, the market's direction can swamp the raw number).", "",
             "| | Unseen days (raw) | Unseen days (market-adjusted) | Check days (market-adjusted) | Trades done before the close |",
             "|---|---|---|---|---|",
             f"| Buy with timing model | {res['buy']['unseen_saving_bp']:+.2f} bp | **{res['buy']['unseen_adj_bp']:+.2f} bp** | {res['buy']['train_adj_bp']:+.2f} bp | {res['buy']['share_of_trades_done_early']:.0%} |",
             f"| Sell with timing model | {res['sell']['unseen_saving_bp']:+.2f} bp | **{res['sell']['unseen_adj_bp']:+.2f} bp** | {res['sell']['train_adj_bp']:+.2f} bp | {res['sell']['share_of_trades_done_early']:.0%} |",
             f"| (for reference) Buy at the open | {bm['buy_open']:+.2f} bp | | | 100% |",
             f"| (for reference) Buy at the day's VWAP | {bm['buy_vwap']:+.2f} bp | | | |", "",
             "Our round-trip trading cost is 40 bp (0.2% each side), so even 5-10 bp per trade is a real saving.", "",
             "## What the model looks at most", "", imp.round(0).to_frame("gain").to_markdown(), "",
             "## Verdict", "",
             ("USEFUL: timing improved both buys and sells on unseen days. It can be switched on for live paper trading."
              if worth else
              "NOT YET: the saving on unseen days is too small or not consistent. Keep trading at the close and retrain as more 5-minute days are recorded."),
             "", f"_Only {len(days)} days of 5-minute data so far; results get more reliable every week as Phase 2 keeps recording._",
             "", f"Run time: {(time.time() - t0) / 60:.1f} min"]
    open("reports/phase3_report.md", "w").write("\n".join(lines) + "\n")
    print("\n".join(lines[-8:]))


if __name__ == "__main__":
    main()
