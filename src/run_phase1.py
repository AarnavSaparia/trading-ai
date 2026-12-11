"""Phase 1: download all NSE + BSE prices, train the daily ranker, test it on unseen years, write a report.

Run:  python -m src.run_phase1            (real data, needs internet)
      python -m src.run_phase1 --synthetic (fake market, for testing the code)
"""
import os, sys, json, time, argparse
import numpy as np
import pandas as pd
import yaml

from src import data as D, features as F, backtest as B, model as M


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--synthetic", action="store_true")
    ap.add_argument("--shuffle-labels", action="store_true", help="sanity test: result must be ~zero")
    ap.add_argument("--max-tickers", type=int, default=0, help="limit shares (quick trial)")
    a = ap.parse_args()
    cfg = yaml.safe_load(open("config.yaml"))
    np.random.seed(cfg["seed"])
    os.makedirs("reports", exist_ok=True); os.makedirs("data", exist_ok=True)
    T0 = time.time()

    # 1. data
    if a.synthetic:
        prices, index = D.synthetic_prices()
        print("Synthetic market:", prices["Close"].shape[1], "shares")
    else:
        from src import universe as U
        uni = U.build_universe(cfg)
        tickers = uni["ticker"].tolist()
        if a.max_tickers:
            tickers = tickers[:a.max_tickers]
        prices = D.update_prices(tickers, cfg)
        import yfinance as yf
        try:
            index = yf.download("^NSEI", start=cfg["data"]["start_date"], auto_adjust=True, progress=False)["Close"].squeeze()
            index.index = pd.to_datetime(index.index).tz_localize(None)
        except Exception as e:
            print("WARNING: could not download Nifty index:", e); index = None
    close = prices["Close"]

    # 2. features, tradable filter, label
    tradable = F.tradable_mask(prices, cfg)
    feats = F.build_features(prices, index)
    H = cfg["model"]["horizon_days"]
    fwd = close.shift(-H) / close - 1
    fwd = fwd.where(tradable)
    fwd_rel = fwd.sub(fwd.mean(axis=1), axis=0)          # beat the average tradable share
    panel = F.to_panel(feats, tradable, fwd_rel)
    FEATS = list(feats.keys())
    panel = panel.dropna(subset=["ret_20", "vol_20"])
    if a.shuffle_labels:
        panel["y"] = panel.groupby(level="date")["y"].transform(lambda s: s.sample(frac=1, random_state=1).values)
    print(f"Tradable rows: {len(panel):,} | avg tradable shares per day: {tradable.sum(axis=1).mean():.0f} | features: {len(FEATS)}")

    # 3. learn year by year and score unseen years
    scores, folds = M.walk_forward(panel, FEATS, cfg)
    score = scores.unstack("ticker").reindex(columns=close.columns)
    start, end = score.index.min(), score.index.max()

    # 4. paper trade + comparisons
    cap = cfg["backtest"]["capital"]
    curve, trades, turn = B.paper_trade(score, close, tradable, cfg, start, end)
    rng = np.random.RandomState(cfg["seed"]); rand = []
    for _ in range(20):
        rs = pd.DataFrame(rng.rand(*score.shape), index=score.index, columns=score.columns)
        rand.append(B.paper_trade(rs, close, tradable, cfg, start, end)[0])
    rand_curve = pd.concat(rand, axis=1).mean(axis=1)
    ew = close.pct_change(fill_method=None).where(tradable.shift(1, fill_value=False)).reindex(curve.index).mean(axis=1).fillna(0)
    ew_curve = (1 + ew).cumprod()
    rows = [B.metrics(curve, "AI model (after costs)", cap),
            B.metrics(rand_curve, "Random picks (avg of 20)", cap),
            B.metrics(ew_curve, "All tradable shares, equal weight", cap)]
    idx = pd.Series(index).reindex(curve.index).ffill().bfill() if index is not None else pd.Series(dtype=float)
    idx_curve = None
    if idx.notna().all() and len(idx):
        idx_curve = idx / idx.iloc[0]
        rows.append(B.metrics(idx_curve, "Nifty 50 index", cap))
    else:
        print("WARNING: Nifty index data missing, comparing without it")
    table = pd.DataFrame(rows)

    # 5. final model on all history (for tomorrow's shortlist in later phases)
    best = max(folds, key=lambda f: f["test_year"])["params"]
    _, imp = M.train_final(panel, FEATS, best, cfg)

    # 6. report
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(10, 5))
    for c, n in ((curve, "AI model"), (rand_curve, "Random picks"), (ew_curve, "Equal weight"), (idx_curve, "Nifty 50")):
        if c is None:
            continue
        ax.plot(c.index, c.values * cap, label=n)
    ax.set_title(f"Paper trading on unseen years (start Rs {cap:,})"); ax.set_ylabel("Rs"); ax.legend(); ax.grid(alpha=.3)
    fig.savefig("reports/phase1_equity.png", dpi=110, bbox_inches="tight")
    table.to_csv("reports/phase1_results.csv", index=False)
    trades.to_csv("reports/phase1_trades.csv", index=False)
    json.dump(folds, open("reports/phase1_years.json", "w"), indent=1, default=str)
    m_, r_, i_ = table.iloc[0], table.iloc[1], table.iloc[-1]
    good = m_["CAGR_%"] > i_["CAGR_%"] and m_["Sharpe"] > r_["Sharpe"] + 0.3
    verdict = ("PASSED: the model beat random picks and the Nifty after costs on unseen years. "
               "Go to phase 2 (intraday data), but keep testing." if good else
               "NOT PASSED: the model did not clearly beat random picks and the Nifty after costs. "
               "Improve features/settings before trading it live.")
    yrs = max((curve.index[-1] - curve.index[0]).days / 365.25, 1)
    md = [f"# Phase 1 report - daily ranker ({'SYNTHETIC test data' if a.synthetic else 'real NSE + BSE data'})", "",
          f"Shares in study: {close.shape[1]:,} | avg tradable per day: {tradable.sum(axis=1).mean():.0f} | "
          f"test period: {start.date()} to {end.date()}", "",
          table.to_markdown(index=False), "",
          f"Average yearly turnover: {turn / yrs:.1f}x the portfolio", "",
          "## Year by year (IC = how well scores matched reality; above 0.02 is useful)", "",
          pd.DataFrame(folds).drop(columns="params").to_markdown(index=False), "",
          "## What the model looks at most", "", imp.head(10).round(0).to_markdown(), "",
          f"## Verdict\n\n{verdict}", "",
          "_Simulation only. Past paper results do not promise future profit._",
          f"\nRun time: {(time.time()-T0)/60:.1f} min"]
    open("reports/phase1_report.md", "w").write("\n".join(md))
    print(table.to_string(index=False)); print("\nVERDICT:", verdict)
    print(f"Done in {(time.time()-T0)/60:.1f} min. Report: reports/phase1_report.md")


if __name__ == "__main__":
    main()
