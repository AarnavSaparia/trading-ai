"""Weekly refresh of the live model (part of the learning loop, see src/learn.py): same data set and settings that phase 1 chose, refit on ALL
history up to today, so the model keeps learning from the newest market behaviour.

No new model search (that is phase 1's job); this only re-learns the weights. The previous model
files are kept as models/previous/ so a bad refresh can be rolled back.
Run: python -m src.retrain             (real data from the saved cache)
     python -m src.retrain --synthetic (code test)
"""
import os, json, shutil, argparse, time
import pandas as pd
import yaml

from src import features as F, model as M, fo as FO, delivery as DL
from src import candles as K, events as E, news_sentiment as NS, alpha158 as A158
from src.validate import load_everything
from src import learn as L


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--synthetic", action="store_true")
    a = ap.parse_args()
    T0 = time.time()
    cfg = yaml.safe_load(open("config.yaml")); fcfg = cfg.get("features", {})
    info = json.load(open("models/daily_ranker_info.json"))
    name, feats_all, params = info["feature_set"], info["features"], info["params"]
    print(f"Refreshing '{name}' with {len(params)} model(s), {len(feats_all)} inputs")

    prices, index, market, fo, dl, _ = load_everything(a, cfg)
    tradable = F.tradable_mask(prices, cfg)
    ever = tradable.any(axis=0)
    prices = {k: v.loc[:, ever] for k, v in prices.items()}; tradable = tradable.loc[:, ever]
    close = prices["Close"]
    stock_f, dated_f = F.build_features(prices, index, tradable)
    mood_f = F.market_features(market, close, tradable) if ("mood" in name and len(market)) else {}
    fo_sf, fo_df = FO.fo_features(fo, close, tradable) if ("F&O" in name and fo is not None) else ({}, {})
    dl_sf = DL.delivery_features(dl, close, tradable) if ("delivery" in name and dl is not None) else {}
    cdl_f = K.candle_features(prices) if "candles" in name else {}
    a158_f = A158.alpha158_features(prices) if "alpha158" in name else {}
    ev = E.synthetic_events(close) if a.synthetic else E.load()
    ev_sf, ev_df = E.event_features(ev, close, prices["Volume"], tradable) if ("events" in name and len(ev.get("results", []))) else ({}, {})
    nw_sf, nw_df = NS.news_features(NS.load(), close) if ("news" in name and not a.synthetic) else ({}, {})
    H = cfg["model"]["horizon_days"]
    fwd = (close.shift(-H) / close - 1).where(tradable)
    fwd_rel = fwd.sub(fwd.mean(axis=1), axis=0); del fwd
    sf = {k: v for k, v in {**stock_f, **fo_sf, **dl_sf, **cdl_f, **a158_f, **ev_sf, **nw_sf}.items() if k in feats_all}
    df = {k: v for k, v in {**dated_f, **mood_f, **fo_df, **ev_df, **nw_df}.items() if k in feats_all}
    panel = F.to_panel(sf, df, tradable, fwd_rel).dropna(subset=["ret_20", "vol_20"])
    feats = [f for f in feats_all if f in panel.columns]
    if len(feats) < len(feats_all):
        print(f"WARNING: {len(feats_all) - len(feats)} inputs could not be built today; refitting without them:",
              [f for f in feats_all if f not in feats][:10])
    print(f"Training rows: {len(panel):,} up to {panel.index.get_level_values('date').max().date()}")

    # 1. did the live model keep its skill? if not for 60+ days, ask for a full new model search
    sk = pd.read_csv(L.SKILL) if os.path.exists(L.SKILL) else pd.DataFrame()
    summ = L.skill_summary(sk)
    research = L.needs_research(sk, info)
    if research:
        open("research_requested", "w").write("live skill lost\n")
    # 2. test this refit on the last ~3 months it has not seen before using it
    ic, span = L.holdout_check(panel, feats, params, cfg)
    print(f"Unseen-months check: IC {ic:.4f} on {span}")
    rep = [f"# Weekly re-learning - {pd.Timestamp.today().date()}", "",
           f"Model: {name} ({len(feats)} inputs). Training rows: {len(panel):,}.", "",
           f"- Refit tested on the last 3 months it had not seen ({span[0]} to {span[1]}): IC {ic:.4f}" if span else
           "- Not enough history for the unseen-months test",
           f"- Live record: {summ['learning_status']} ({summ['live_days_measured']} days, avg IC {summ['live_skill_ic']})",
           "- Full model search requested (phase 1), because live skill stayed below zero for 60+ days" if research else ""]
    os.makedirs("reports", exist_ok=True)
    if span and not (ic > 0):
        rep += ["", "**Kept the current model** - the refit showed no skill on the unseen months, so it was not used."]
        open("reports/retrain_report.md", "w").write("\n".join(rep) + "\n")
        print("\n".join(rep)); return

    if os.path.exists("models/daily_ranker.txt"):
        os.makedirs("models/previous", exist_ok=True)
        for f in info.get("model_files", []) + ["models/daily_ranker_info.json"]:
            if os.path.exists(f):
                shutil.copy(f, os.path.join("models/previous", os.path.basename(f)))
    files, imp = M.train_final(panel, feats, params, cfg)
    info.update({"features": feats, "model_files": files, "retrained_on": pd.Timestamp.today().strftime("%Y-%m-%d"),
                 "retrained_rows": int(len(panel))})
    json.dump(info, open("models/daily_ranker_info.json", "w"), indent=1, default=str)
    rep += ["", f"**Model updated** with all data up to {panel.index.get_level_values('date').max().date()}. "
            "Previous model kept in models/previous/.", "", "Top inputs now: " + ", ".join(imp.head(8).index)]
    open("reports/retrain_report.md", "w").write("\n".join(rep) + "\n")
    print("Top inputs now:", ", ".join(imp.head(8).index))
    print(f"Done in {(time.time() - T0) / 60:.1f} min - {len(files)} model file(s) refreshed")


if __name__ == "__main__":
    main()
