"""Phase 1: download all NSE + BSE prices (+ market mood), train the daily ranker, test it on unseen years, write a report.

Run:  python -m src.run_phase1            (real data, needs internet)
      python -m src.run_phase1 --synthetic (fake market, for testing the code)
"""
import os, json, time, argparse
import numpy as np
import pandas as pd
import yaml

from src import data as D, features as F, backtest as B, model as M, fo as FO, delivery as DL
from src import candles as K, events as E, news_sentiment as NS, alpha158 as A158, blend as BL


def evaluate(name, panel, FEATS, close, tradable, cfg, budget=None):
    """Train year by year on one feature set, paper trade the unseen years."""
    print(f"\n=== {name}: {len(FEATS)} features ===", flush=True)
    scores, folds = M.walk_forward(panel, FEATS, cfg, budget_minutes=budget)
    score = scores.unstack("ticker").reindex(columns=close.columns)
    start, end = score.index.min(), score.index.max()
    curve, trades, turn = B.paper_trade(score, close, tradable, cfg, start, end)
    return {"name": name, "FEATS": FEATS, "score": score, "folds": folds,
            "curve": curve, "trades": trades, "turn": turn, "start": start, "end": end}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--synthetic", action="store_true")
    ap.add_argument("--shuffle-labels", action="store_true", help="sanity test: result must be ~zero")
    ap.add_argument("--max-tickers", type=int, default=0, help="limit shares (quick trial)")
    ap.add_argument("--prepare", action="store_true", help="parallel mode step 1: only download / top up data, then stop")
    ap.add_argument("--offline", action="store_true", help="use the data saved by --prepare (no downloads)")
    ap.add_argument("--set-index", type=int, default=-1, help="parallel mode step 2: train and test only data set number N")
    ap.add_argument("--combine", action="store_true", help="parallel mode step 3: combine the saved data-set results")
    a = ap.parse_args()
    cfg = yaml.safe_load(open("config.yaml"))
    fcfg = cfg.get("features", {})
    np.random.seed(cfg["seed"])
    os.makedirs("reports", exist_ok=True); os.makedirs("data", exist_ok=True)
    T0 = time.time()

    # 1. data
    if a.synthetic:
        prices, index = D.synthetic_prices()
        market = D.synthetic_market(index) if fcfg.get("market_mood") else pd.DataFrame()
        fo = FO.synthetic_fo(prices["Close"]) if fcfg.get("fo") else None
        dl = DL.synthetic_delivery(prices["Close"]) if fcfg.get("delivery") else None
        print("Synthetic market:", prices["Close"].shape[1], "shares")
    elif a.offline:                                      # parallel mode: every machine uses the identical saved data
        prices = D.load_prices()
        market = pd.read_parquet("data/market.parquet") if os.path.exists("data/market.parquet") else pd.DataFrame()
        index = market["nifty"] if "nifty" in market else None
        fo = pd.read_parquet(FO.CACHE) if (fcfg.get("fo") and os.path.exists(FO.CACHE)) else None
        dl = DL.load_delivery() if fcfg.get("delivery") else None
        print(f"Offline data: {prices['Close'].shape[1]:,} shares, {len(prices['Close']):,} days, market series {list(market.columns)}")
    else:
        from src import universe as U
        uni = U.build_universe(cfg)
        tickers = uni["ticker"].tolist()
        if a.max_tickers:
            tickers = tickers[:a.max_tickers]
        prices = D.update_prices(tickers, cfg)
        market = D.download_market(cfg)
        index = market["nifty"] if "nifty" in market else None
        fo, dl = None, None
        if fcfg.get("fo"):
            try:
                fo = FO.update_fo(prices["Close"].index, max_minutes=fcfg.get("fo_download_minutes", 120))
            except Exception as e:
                print("WARNING: F&O data not available:", e)
        if fcfg.get("delivery"):
            try:
                dl = DL.update_delivery(prices["Close"].index, max_minutes=fcfg.get("delivery_download_minutes", 90))
            except Exception as e:
                print("WARNING: delivery data not available:", e)
        if len(market):
            market.to_parquet("data/market.parquet")         # saved so parallel machines use exactly the same series
        if a.prepare:
            print(f"Data ready for parallel training ({(time.time()-T0)/60:.1f} min)"); return
    close = prices["Close"]

    # 2. features, tradable filter, label
    tradable = F.tradable_mask(prices, cfg)
    ever = tradable.any(axis=0)                          # drop shares that are never tradable (saves memory)
    if (~ever).sum():
        print(f"Dropping {int((~ever).sum()):,} shares that never meet the price/liquidity rule", flush=True)
        prices = {k: v.loc[:, ever] for k, v in prices.items()}
        tradable = tradable.loc[:, ever]
    close = prices["Close"]
    stock_f, dated_f = F.build_features(prices, index, tradable)
    use_mood = bool(fcfg.get("market_mood")) and len(market) > 0
    mood_f = F.market_features(market, close, tradable) if use_mood else {}
    fo_sf, fo_df = FO.fo_features(fo, close, tradable) if fcfg.get("fo") else ({}, {})
    use_fo = len(fo_sf) > 0
    dl_sf = DL.delivery_features(dl, close, tradable) if fcfg.get("delivery") else {}
    use_dl = len(dl_sf) > 0
    cdl_f = K.candle_features(prices) if fcfg.get("candles") else {}
    a158_f = A158.alpha158_features(prices) if fcfg.get("alpha158") else {}
    ev_sf, ev_df = {}, {}
    if fcfg.get("events"):
        ev = E.synthetic_events(close) if a.synthetic else E.load()
        if len(ev.get("results", [])):
            ev_sf, ev_df = E.event_features(ev, close, prices["Volume"], tradable)
            print(f"Company results on file: {len(ev['results']):,} | meetings {len(ev['meetings']):,} | actions {len(ev['actions']):,}")
        else:
            print("WARNING: no company results on file yet (run the 'Download company results' workflow)")
    nw_sf, nw_df = NS.news_features(NS.load(), close) if (fcfg.get("news") and not a.synthetic) else ({}, {})
    H = cfg["model"]["horizon_days"]
    fwd = (close.shift(-H) / close - 1).where(tradable)
    fwd_rel = fwd.sub(fwd.mean(axis=1), axis=0)          # beat the average tradable share
    del fwd
    print(f"Shares: {close.shape[1]:,} | avg tradable per day: {tradable.sum(axis=1).mean():.0f}", flush=True)
    panel = F.to_panel({**stock_f, **fo_sf, **dl_sf, **cdl_f, **a158_f, **ev_sf, **nw_sf}, {**dated_f, **mood_f, **fo_df, **ev_df, **nw_df}, tradable, fwd_rel).dropna(subset=["ret_20", "vol_20"])
    del fwd_rel
    if a.shuffle_labels:
        panel["y"] = panel.groupby(level="date")["y"].transform(lambda s: s.sample(frac=1, random_state=1).values)
    print(f"Tradable rows: {len(panel):,} | memory {panel.memory_usage().sum()/1e9:.2f} GB", flush=True)
    price_feats = list(stock_f) + list(dated_f)
    mood_feats, fo_feats = list(mood_f), list(fo_sf) + list(fo_df)
    dl_feats = list(dl_sf)
    extra = [(n, fs) for n, fs in (("candles", list(cdl_f)), ("alpha158", list(a158_f)), ("events", list(ev_sf) + list(ev_df)), ("news", list(nw_sf) + list(nw_df))) if fs]
    base_name = "Price" + (" + market mood" if use_mood else "") + (" + F&O" if use_fo else "") + (" + delivery" if use_dl else "")
    base = price_feats + (mood_feats if use_mood else []) + (fo_feats if use_fo else []) + (dl_feats if use_dl else [])
    sets = [("Price only", price_feats)] if (fcfg.get("compare_with_price_only", True) and base_name != "Price") else []
    if not extra:                                       # no new data groups: compare each data group on its own
        if use_mood:
            sets.append(("Price + market mood", price_feats + mood_feats))
        if use_fo:
            sets.append(("Price + F&O", price_feats + fo_feats))
        if use_dl:
            sets.append(("Price + delivery", price_feats + dl_feats))
        if use_mood and use_fo:
            sets.append(("Price + market mood + F&O", price_feats + mood_feats + fo_feats))
    if extra and use_fo and base_name != "Price + F&O":     # the smaller set that won before stays in the race
        sets.append(("Price + F&O", price_feats + fo_feats))
    sets.append((base_name, base))
    for n, fs in extra:                                 # each new data group added to the base on its own
        sets.append((f"{base_name} + {n}", base + fs))
    if len(extra) > 1:
        sets.append((base_name + "".join(f" + {n}" for n, _ in extra), base + [f for _, fs in extra for f in fs]))
    each = cfg["model"]["time_budget_minutes"] / len(sets)
    full = cfg["model"]["time_budget_minutes"]           # parallel: each data set has its own machine, so it gets the whole
                                                         # search budget (never less than the one-machine run; max_settings_per_year still caps it)
    if a.set_index >= 0:
        if a.set_index >= len(sets):
            print(f"Only {len(sets)} data sets this time - nothing to do for number {a.set_index}"); return
        n, fs = sets[a.set_index]
        print(f"Parallel job {a.set_index}: '{n}', {len(fs)} features, up to {full:.0f} min of model search", flush=True)
        r = evaluate(n, panel, fs, close, tradable, cfg, budget=full)
        os.makedirs("reports/parts", exist_ok=True)
        pd.to_pickle(r, f"reports/parts/set_{a.set_index}.pkl")
        print(f"Saved reports/parts/set_{a.set_index}.pkl ({(time.time()-T0)/60:.1f} min)"); return
    if a.combine:
        runs = []
        for i, (n, fs) in enumerate(sets):
            pth = f"reports/parts/set_{i}.pkl"
            r = pd.read_pickle(pth) if os.path.exists(pth) else None
            if r is not None and r["name"] == n and list(r["FEATS"]) == list(fs):
                runs.append(r); print(f"Combined result for '{n}'")
            else:
                print(f"WARNING: no matching parallel result for '{n}' - training it here", flush=True)
                runs.append(evaluate(n, panel, fs, close, tradable, cfg, budget=full))
    else:
        print(f"Comparing {len(sets)} data sets, about {each:.0f} min of model search each", flush=True)
        runs = [evaluate(n, panel, fs, close, tradable, cfg, budget=each) for n, fs in sets]

    # 3. comparisons on the same unseen period
    cap = cfg["backtest"]["capital"]
    start, end = runs[-1]["start"], runs[-1]["end"]
    ref = runs[-1]["score"]
    rng = np.random.RandomState(cfg["seed"]); rand = []
    for _ in range(20):
        rs = pd.DataFrame(rng.rand(*ref.shape), index=ref.index, columns=ref.columns)
        rand.append(B.paper_trade(rs, close, tradable, cfg, start, end)[0])
    rand_curve = pd.concat(rand, axis=1).mean(axis=1)
    dates = runs[-1]["curve"].index
    ew = close.pct_change(fill_method=None).where(tradable.shift(1, fill_value=False)).reindex(dates).mean(axis=1).fillna(0)
    ew_curve = (1 + ew).cumprod()
    rows = [B.metrics(r["curve"], f"AI model - {r['name']} (after costs)", cap) for r in runs]
    rows += [B.metrics(rand_curve, "Random picks (avg of 20)", cap),
             B.metrics(ew_curve, "All tradable shares, equal weight (no costs)", cap)]
    idx_curve = None
    if index is not None and len(index):
        idx = pd.Series(index).reindex(dates).ffill().bfill()
        if idx.notna().all():
            idx_curve = idx / idx.iloc[0]
            rows.append(B.metrics(idx_curve, "Nifty 50 index", cap))
    table = pd.DataFrame(rows)

    # 4. pick the best feature set. Not by skill score (IC) alone - a set can rank shares slightly better on
    #    average yet make less money. Each set gets points for 4 things on the unseen years (after costs):
    #    smoothness (Sharpe), yearly return (CAGR), average IC, and IC in the last 3 years. Most points wins,
    #    among the sets that beat buying all tradable shares equally (if none do, among all).
    def avg_ic(r):
        return float(np.nanmean([f["test_IC"] for f in r["folds"]]))
    def recent_ic(r):
        fs = sorted(r["folds"], key=lambda f: f["test_year"])[-3:]
        return float(np.nanmean([f["test_IC"] for f in fs]))
    ew_m = B.metrics(ew_curve, "ew", cap)
    perf = pd.DataFrame({"name": [r["name"] for r in runs],
                         "Sharpe": [rows[i]["Sharpe"] for i in range(len(runs))],
                         "CAGR": [rows[i]["CAGR_%"] for i in range(len(runs))],
                         "avg_IC": [avg_ic(r) for r in runs], "recent_IC": [recent_ic(r) for r in runs]})
    perf["points"] = perf[["Sharpe", "CAGR", "avg_IC", "recent_IC"]].rank().sum(axis=1)
    perf["beats_equal_weight"] = (perf["CAGR"] > ew_m["CAGR_%"]) & (perf["Sharpe"] > ew_m["Sharpe"])
    pool = perf[perf["beats_equal_weight"]] if perf["beats_equal_weight"].any() else perf
    pick = pool.sort_values(["points", "Sharpe"], ascending=False).index[0]
    best = runs[pick]
    print("Choosing the model:\n" + perf.round(4).to_string(index=False), flush=True)
    last_fold = max(best["folds"], key=lambda f: f["test_year"])
    params = last_fold.get("params_list") or [last_fold["params"]]
    files, imp = M.train_final(panel, best["FEATS"], params, cfg)
    json.dump({"feature_set": best["name"], "features": best["FEATS"], "params": params, "model_files": files,
               "chosen_on": pd.Timestamp.today().strftime("%Y-%m-%d")},
              open("models/daily_ranker_info.json", "w"), indent=1, default=str)

    # 4a. mix with 12-month momentum? weight picked year by year from earlier years only; kept only if that honest
    #     walk-forward result is at least as good as the AI alone on both return and Sharpe
    mom_w, mix_table, _, mix_ok = BL.choose(best["score"], close, tradable, cfg, start, end, cap)
    print("Momentum mix:\n" + mix_table.to_string(index=False), "\nUsing weight", mom_w, flush=True)
    trade_score = BL.blend(best["score"], close, tradable, mom_w)
    info = json.load(open("models/daily_ranker_info.json")); info["momentum_blend"] = mom_w
    json.dump(info, open("models/daily_ranker_info.json", "w"), indent=1, default=str)

    # 4b. realistic account for the chosen model: whole shares, costs, 20% short-term gains tax, 4 ways to split money
    vol20 = close.pct_change(fill_method=None).rolling(20).std()
    real_rows, real_curves = [], {}
    for meth, label in (("equal", "Equal split"), ("confidence", "More money in higher-scored picks"),
                        ("risk", "More money in steadier shares"), ("confidence_risk", "Score + steadiness combined")):
        c, lg, tv, tx = B.simulate(trade_score, close, tradable, vol20, cfg, start, end, meth)
        real_curves[meth] = (c, lg)
        row = B.metrics(c, label, cap); row["tax_paid_rs"] = int(round(tx)); row["turnover_per_year"] = round(tv, 1)
        real_rows.append(row)
    real_table = pd.DataFrame(real_rows)
    best_split = max(real_rows, key=lambda r: r["Sharpe"])["strategy"]
    meth_of = {"Equal split": "equal", "More money in higher-scored picks": "confidence",
               "More money in steadier shares": "risk", "Score + steadiness combined": "confidence_risk"}
    real_curves[meth_of[best_split]][1].to_csv("reports/phase1_real_trades.csv", index=False)
    rc = (real_curves[meth_of[best_split]][0] * cap).round(2).rename("account_value_rs").to_frame()
    if idx_curve is not None:
        rc["nifty_same_money_rs"] = (idx_curve.reindex(rc.index).ffill() * cap).round(2)
    rc.to_csv("reports/phase1_real_curve.csv", index_label="date")
    real_table.to_csv("reports/phase1_real_account.csv", index=False)
    info = json.load(open("models/daily_ranker_info.json")); info["best_split"] = meth_of[best_split]
    json.dump(info, open("models/daily_ranker_info.json", "w"), indent=1, default=str)

    # 5. report
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(10, 5))
    for r in runs:
        ax.plot(r["curve"].index, r["curve"].values * cap, label=f"AI: {r['name']}")
    for c, n in ((rand_curve, "Random picks"), (ew_curve, "Equal weight"), (idx_curve, "Nifty 50")):
        if c is not None:
            ax.plot(c.index, c.values * cap, label=n, alpha=.7)
    ax.set_title(f"Paper trading on unseen years (start Rs {cap:,})"); ax.set_ylabel("Rs"); ax.legend(); ax.grid(alpha=.3)
    fig.savefig("reports/phase1_equity.png", dpi=110, bbox_inches="tight")
    table.to_csv("reports/phase1_results.csv", index=False)
    best["trades"].to_csv("reports/phase1_trades.csv", index=False)
    json.dump({r["name"]: r["folds"] for r in runs}, open("reports/phase1_years.json", "w"), indent=1, default=str)

    m_ = B.metrics(best["curve"], "best", cap)
    ew_m = B.metrics(ew_curve, "ew", cap); r_m = B.metrics(rand_curve, "rand", cap)
    good = m_["CAGR_%"] > ew_m["CAGR_%"] and m_["Sharpe"] > ew_m["Sharpe"] and m_["Sharpe"] > r_m["Sharpe"] + 0.3
    verdict = (f"PASSED: '{best['name']}' beat random picks AND buying all tradable shares equally, after costs, on unseen years."
               if good else
               f"NOT YET: '{best['name']}' did not beat buying all tradable shares equally after costs. "
               "It needs better data or lower trading before going live.")
    yrs = max((dates[-1] - dates[0]).days / 365.25, 1)
    ic_table = pd.DataFrame({r["name"]: {f["test_year"]: f["test_IC"] for f in r["folds"]} for r in runs})
    ic_table.index.name = "unseen year"
    md = [f"# Phase 1 report - daily ranker ({'SYNTHETIC test data' if a.synthetic else 'real NSE + BSE data'})", "",
          f"Shares in study: {close.shape[1]:,} | avg tradable per day: {tradable.sum(axis=1).mean():.0f} | "
          f"test period: {start.date()} to {end.date()} | holding {cfg['backtest']['top_k']} shares, "
          f"kept while in top {cfg['backtest'].get('keep_rank', cfg['backtest']['top_k'])}", "",
          table.to_markdown(index=False), "",
          "## Trading activity", "",
          "\n".join(f"- {r['name']}: portfolio turned over {r['turn']/yrs:.1f}x a year" for r in runs), "",
          "## How well scores matched reality on unseen years (IC; above 0.02 is useful)", "",
          ic_table.round(4).to_markdown(), "",
          "Average: " + ", ".join(f"{r['name']} {avg_ic(r):.4f}" for r in runs), "",
          "## How the model was chosen", "",
          "Points for smoothness (Sharpe), yearly return, average IC and IC in the last 3 years (higher rank = more points); "
          "only sets that beat buying all tradable shares equally can win.", "",
          perf.round(4).to_markdown(index=False), "",
          "## Mixing the AI with simple 12-month momentum", "",
          "Each mix ranks shares by (AI rank x share) + (momentum rank x share). The walk-forward row picks each year's mix "
          "using only earlier years, so it is an honest test. The mix is used only if that row beats the AI alone on "
          "both yearly return and Sharpe.", "",
          mix_table.to_markdown(index=False), "",
          f"Chosen: **{int(round((1-mom_w)*100))}% AI + {int(round(mom_w*100))}% momentum**"
          + ("" if mix_ok else " (the honest test did not show a gain, so the AI is used alone)"), "",
          f"## Realistic account for the chosen model ({best['name']}, with the mix above)", "",
          f"Whole shares only (leftover stays as cash), {cfg['backtest']['cost_per_side']*100:.2f}% cost per buy/sell, "
          f"{cfg['backtest'].get('stcg_tax', 0.2)*100:.0f}% short-term capital gains tax each year on net profit (losses carried forward), "
          f"no share above {cfg['backtest'].get('max_weight', 0.25)*100:.0f}% of the account.", "",
          real_table.to_markdown(index=False), "",
          f"Best way to split money (smoothest growth, by Sharpe): **{best_split}**. Its trades: reports/phase1_real_trades.csv", "",
          "Note: the Nifty and equal-weight rows above pay no tax because they never sell; a buy-and-hold investor pays tax only on selling.", "",
          f"## What the chosen model ({best['name']}) looks at most", "", imp.head(12).round(0).to_markdown(), "",
          f"## Verdict\n\n{verdict}", "",
          "_Simulation only. Past paper results do not promise future profit._",
          f"\nRun time: {(time.time()-T0)/60:.1f} min"]
    open("reports/phase1_report.md", "w").write("\n".join(md))
    print(table.to_string(index=False)); print("\nVERDICT:", verdict)
    print(f"Done in {(time.time()-T0)/60:.1f} min. Report: reports/phase1_report.md")


if __name__ == "__main__":
    main()
