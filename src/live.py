"""Phase 4 (daily version): forward paper trading with Rs 50,000 pretend money.

Every trading day after the close:
  1. refresh prices (+ market mood / F&O if the saved model uses them)
  2. score every tradable share with the saved model (models/daily_ranker.txt)
  3. append today's scores to live/scores.parquet (never changed afterwards)
  4. replay the account from the live start date with the SAME simulator as the back-test
     (whole shares, 0.2% cost, 20% short-term tax, weekly rebalance, decide today / trade next close)
  5. write live/trades.csv, live/value.csv, live/holdings.csv, live/summary.md

No broker, no real orders. These files feed the Google Sheet view.
Run: python -m src.live            (real data)
     python -m src.live --synthetic (test with a fake market)
"""
import os, json, argparse
import numpy as np
import pandas as pd
import yaml

from src import data as D, features as F, backtest as B, fo as FO, delivery as DL
from src import candles as K, events as E, news_sentiment as NS, alpha158 as A158, blend as BL, learn as L

LIVE = "live"
HIST_DAYS = 600          # enough history for every rolling feature


def score_today(prices, market, fo, index, info, cfg, booster, dl=None, ev=None, sent=None):
    """Score the most recent day only. Returns Series ticker -> score."""
    # use the latest day that is complete (a half-filled last row would leave almost nothing tradable)
    cnt = prices["Close"].notna().sum(axis=1)
    full = cnt >= 0.6 * cnt.tail(30).median()
    lastfull = cnt.index[full.values][-1]
    print("Shares with a price, last 5 days:", {d.strftime("%Y-%m-%d"): int(n) for d, n in cnt.tail(5).items()})
    prices = {k: v.loc[:lastfull].tail(HIST_DAYS) for k, v in prices.items()}
    close = prices["Close"]
    tradable = F.tradable_mask(prices, cfg)
    stock_f, dated_f = F.build_features(prices, index, tradable)
    feats = info["features"]
    mood_f = F.market_features(market, close, tradable) if ("mood" in info["feature_set"] and len(market)) else {}
    fo_sf, fo_df = FO.fo_features(fo, close, tradable) if fo is not None else ({}, {})
    if dl is not None and len(dl):
        dl = dl[pd.to_datetime(dl["date"]) >= close.index[0]]
    dl_sf = DL.delivery_features(dl, close, tradable) if dl is not None else {}
    fs_name = info["feature_set"]
    cdl_f = K.candle_features(prices) if "candles" in fs_name else {}
    a158_f = A158.alpha158_features(prices) if "alpha158" in fs_name else {}
    ev_sf, ev_df = E.event_features(ev, close, prices["Volume"], tradable) if ("events" in fs_name and ev is not None) else ({}, {})
    nw_sf, nw_df = NS.news_features(sent, close) if ("news" in fs_name and sent is not None) else ({}, {})
    last = close.index[-1]
    print(f"Scoring day {last.date()}: {int(tradable.loc[last].sum())} tradable shares")
    mask = tradable.copy(); mask.loc[mask.index != last] = False
    allf = {**stock_f, **fo_sf, **dl_sf, **cdl_f, **a158_f, **ev_sf, **nw_sf}; alld = {**dated_f, **mood_f, **fo_df, **ev_df, **nw_df}
    allf = {k: v for k, v in allf.items() if k in feats}
    alld = {k: v for k, v in alld.items() if k in feats}
    panel = F.to_panel(allf, alld, mask)
    for f in feats:                       # a feature that could not be built today is left missing
        if f not in panel:
            panel[f] = np.nan
    if not len(panel):
        return last, pd.Series(dtype=float), tradable
    boosters = booster if isinstance(booster, list) else [booster]
    X = panel[feats].values
    preds = [pd.Series(b.predict(X), index=panel.index.get_level_values("ticker")) for b in boosters]
    s = sum(p.rank(pct=True) for p in preds) / len(preds) if len(preds) > 1 else preds[0]
    w = float(info.get("momentum_blend", 0) or 0)
    if w:
        s = BL.blend_today(s, close, tradable, w)
        print(f"Mixed with 12-month momentum: {int(round((1-w)*100))}% AI + {int(round(w*100))}% momentum")
    return last, s, tradable


def load_scores():
    p = os.path.join(LIVE, "scores.parquet")
    return pd.read_parquet(p) if os.path.exists(p) else pd.DataFrame()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--synthetic", action="store_true")
    ap.add_argument("--method", default=None, help="money split (default: best from the back-test report)")
    a = ap.parse_args()
    cfg = yaml.safe_load(open("config.yaml"))
    os.makedirs(LIVE, exist_ok=True)
    import lightgbm as lgb
    info = json.load(open("models/daily_ranker_info.json"))
    files = info.get("model_files") or ["models/daily_ranker.txt"]
    booster = [lgb.Booster(model_file=f) for f in files]
    print(f"Using {len(booster)} model(s) averaged")
    feats = info["features"]
    need_fo = "F&O" in info["feature_set"]
    need_dl = "delivery" in info["feature_set"]
    ev = sent = None

    if a.synthetic:
        prices, index = D.synthetic_prices()
        market = D.synthetic_market(index)
        fo = FO.synthetic_fo(prices["Close"]) if need_fo else None
        dl = DL.synthetic_delivery(prices["Close"]) if need_dl else None
        ev = E.synthetic_events(prices["Close"]) if "events" in info["feature_set"] else None
    else:
        from src import universe as U
        tickers = U.build_universe(cfg)["ticker"].tolist()
        prices = D.update_prices(tickers, cfg)
        market = D.download_market(cfg)
        index = market["nifty"] if "nifty" in market else None
        fo = None
        if need_fo:
            try:
                fo = FO.update_fo(prices["Close"].index, max_minutes=20)
            except Exception as e:
                print("WARNING: F&O data not available today:", e)
        dl = None
        if need_dl:
            try:
                dl = DL.update_delivery(prices["Close"].index[-HIST_DAYS:], max_minutes=15)
            except Exception as e:
                print("WARNING: delivery data not available today:", e)
        if "events" in info["feature_set"]:
            ev = E.load()
        if "news" in info["feature_set"]:
            sent = NS.load()
    cnt = prices["Close"].notna().sum(axis=1)                 # ignore a half-filled last day everywhere
    lastfull = cnt.index[(cnt >= 0.6 * cnt.tail(30).median()).values][-1]
    prices = {k: v.loc[:lastfull] for k, v in prices.items()}
    close = prices["Close"]

    day, s, _ = score_today(prices, market, fo, index, info, cfg, booster, dl, ev, sent)
    print(f"Scored {len(s)} tradable shares for {day.date()}")
    scores = load_scores()
    if len(s):
        row = s.rename(day).to_frame().T
        row.index.name = "date"
        if not scores.empty:
            scores = scores[(scores.index != day) & (scores.notna().sum(axis=1) >= 50)]   # drop any broken earlier day
        scores = row if scores.empty else pd.concat([scores, row]).sort_index()
        scores.to_parquet(os.path.join(LIVE, "scores.parquet"))

    # learning loop: how good were the scores from 5+ trading days ago, now that the results are known?
    sk = L.live_skill(scores, close, cfg["model"]["horizon_days"], cfg["backtest"]["top_k"])
    sk.to_csv(L.SKILL, index=False)
    learn = L.skill_summary(sk)
    print("Learning check:", learn)

    # replay the account since the first live day with the back-test simulator
    method = a.method or info.get("best_split", "equal")
    tradable = F.tradable_mask(prices, cfg)
    vol20 = close.pct_change(fill_method=None).rolling(20).std()
    start = scores.index.min(); end = close.index[-1]
    sc = scores.reindex(columns=close.columns)
    curve, log, _, tax = B.simulate(sc, close, tradable, vol20, cfg, start, end, method)
    cap = cfg["backtest"]["capital"]
    val = (curve * cap).round(2).rename("account_value_rs").to_frame()
    nifty = market["nifty"].reindex(val.index).ffill() if "nifty" in market else None
    if nifty is not None and nifty.notna().any():
        val["nifty_same_money_rs"] = (cap * nifty / nifty.dropna().iloc[0]).round(2)
    val.to_csv(os.path.join(LIVE, "value.csv"), index_label="date")
    log.to_csv(os.path.join(LIVE, "trades.csv"), index=False)

    # holdings now (from the trade log)
    hold = {}
    for _, r in log.iterrows():
        q = r["shares"] if r["side"] == "BUY" else -r["shares"]
        hold[r["ticker"]] = hold.get(r["ticker"], 0) + q
    px = close.ffill().iloc[-1]
    h = pd.DataFrame([{"ticker": t, "shares": q, "last_price": round(float(px.get(t, np.nan)), 2),
                       "value_rs": round(q * float(px.get(t, np.nan)), 2)} for t, q in hold.items() if q > 1e-9])
    h.to_csv(os.path.join(LIVE, "holdings.csv"), index=False)
    # account facts for the Google Sheet (all P&L figures there are worked out by sheet formulas)
    pd.DataFrame([["capital", cap], ["start_date", start.strftime("%Y-%m-%d")], ["last_update", day.strftime("%Y-%m-%d")],
                  ["tax_paid", round(float(tax), 2)], ["cost_per_side", cfg["backtest"]["cost_per_side"]],
                  ["money_split", method], ["model", info.get("feature_set", "")],
                  ["account_value_close", round(float(curve.iloc[-1] * cap), 2)]]
                 + [[k, v] for k, v in learn.items()] + [["model_retrained_on", info.get("retrained_on", "")]],
                 columns=["key", "value"]).to_csv(os.path.join(LIVE, "account.csv"), index=False)
    top15 = s.sort_values(ascending=False).head(15)
    pd.DataFrame({"rank": range(1, len(top15) + 1), "ticker": top15.index, "score": top15.values.round(5)}).to_csv(
        os.path.join(LIVE, "picks.csv"), index=False)

    top = s.sort_values(ascending=False).head(15)
    last_val = float(val["account_value_rs"].iloc[-1])
    lines = [f"# Live paper trading - {day.date()}", "",
             f"Started {start.date()} with Rs {cap:,.0f} pretend money. Money split: {method}.", "",
             f"**Account value: Rs {last_val:,.0f}** ({(last_val / cap - 1) * 100:+.2f}%)"]
    if "nifty_same_money_rs" in val:
        nv = float(val["nifty_same_money_rs"].iloc[-1])
        lines.append(f"Same money in Nifty 50: Rs {nv:,.0f} ({(nv / cap - 1) * 100:+.2f}%)")
    lines += ["", f"Tax set aside so far: Rs {tax:,.0f}", "", "## Holdings", "",
              h.to_markdown(index=False) if len(h) else "(none yet - first buys happen at the next close)",
              "", "## Today's top 15 by model score", "",
              pd.DataFrame({"ticker": top.index, "score": top.values.round(4)}).to_markdown(index=False),
              "", "## Learning check (scores vs what really happened 5 trading days later)", "",
              f"Status: **{learn['learning_status']}**", "",
              f"Days measured: {learn['live_days_measured']} | average IC (last 60): {learn['live_skill_ic']} | "
              f"top 10 vs market per 5 days: {learn['live_top10_vs_market_%']}% | model last re-learned: {info.get('retrained_on', 'phase 1')}",
              "", "## Last 20 trades", "", log.tail(20).to_markdown(index=False) if len(log) else "(none yet)"]
    open(os.path.join(LIVE, "summary.md"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines[:8]))


if __name__ == "__main__":
    main()
