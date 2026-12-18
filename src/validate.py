"""Proper validation of the daily ranker: is the edge real, or luck / a back-test mistake?

Re-creates the model's unseen-year scores with the SAME settings phase 1 chose (no new tuning),
then tests them against fair benchmarks, higher costs, slower execution, random luck and
the "tried many things" problem. Writes reports/validation_report.md.

Run:  python -m src.validate              (real data from the saved cache)
      python -m src.validate --synthetic  (fake market, code test)
"""
import os, json, time, argparse, copy
import numpy as np
import pandas as pd
import yaml
from math import erf, sqrt, log, e

from src import data as D, features as F, backtest as B, model as M, fo as FO, delivery as DL
from src import candles as K, events as E, news_sentiment as NS, alpha158 as A158, blend as BL

NAMES = {"equal": "Equal split", "confidence": "More money in higher-scored picks",
         "risk": "More money in steadier shares", "confidence_risk": "Score + steadiness combined"}


def phi(x):
    return 0.5 * (1 + erf(x / sqrt(2)))


def phi_inv(p):                      # inverse normal (Acklam approximation)
    a = [-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02, 1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00]
    b = [-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02, 6.680131188771972e+01, -1.328068155288572e+01]
    c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00, -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00]
    d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00, 3.754408661907416e+00]
    if p < 0.02425:
        q = sqrt(-2 * log(p)); return (((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1)
    if p > 1 - 0.02425:
        q = sqrt(-2 * log(1 - p)); return -(((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1)
    q = p - 0.5; r = q * q
    return (((((a[0]*r+a[1])*r+a[2])*r+a[3])*r+a[4])*r+a[5])*q / (((((b[0]*r+b[1])*r+b[2])*r+b[3])*r+b[4])*r+1)


def deflated_sharpe(daily_ret, n_trials):
    """Probability that the true Sharpe is above zero after allowing for n_trials tries (Bailey & Lopez de Prado)."""
    r = daily_ret.dropna(); T = len(r)
    sr = r.mean() / (r.std() + 1e-12)
    g3 = float(((r - r.mean()) ** 3).mean() / r.std() ** 3); g4 = float(((r - r.mean()) ** 4).mean() / r.std() ** 4)
    sd_sr = sqrt(1.0 / T)
    gamma = 0.5772156649
    sr0 = sd_sr * ((1 - gamma) * phi_inv(1 - 1.0 / n_trials) + gamma * phi_inv(1 - 1.0 / (n_trials * e))) if n_trials > 1 else 0.0
    z = (sr - sr0) * sqrt(T - 1) / sqrt(max(1 - g3 * sr + (g4 - 1) / 4 * sr ** 2, 1e-9))
    return phi(z), sr * sqrt(252), sr0 * sqrt(252)


def load_everything(a, cfg):
    fcfg = cfg.get("features", {})
    if a.synthetic:
        prices, index = D.synthetic_prices(n=250, years=10)
        market = D.synthetic_market(index); fo = FO.synthetic_fo(prices["Close"]); dl = DL.synthetic_delivery(prices["Close"])
        extra_idx = {}
    else:
        from src import universe as U
        uni = U.build_universe(cfg)
        prices = D.update_prices(uni["ticker"].tolist(), cfg)
        market = D.download_market(cfg)
        index = market["nifty"] if "nifty" in market else None
        fo = dl = None
        if fcfg.get("fo"):
            try: fo = FO.update_fo(prices["Close"].index, max_minutes=20)
            except Exception as ex: print("F&O not available:", ex)
        if fcfg.get("delivery"):
            try: dl = DL.update_delivery(prices["Close"].index, max_minutes=20)
            except Exception as ex: print("delivery not available:", ex)
        extra_idx = {}
        import yfinance as yf
        # Yahoo dropped the old ^CNXMIDCAP / ^CNXSC daily series; try each code in turn and keep the first with real history
        for nm, tks in (("Nifty 500", ["^CRSLDX"]),
                        ("Nifty Midcap", ["^NSEMDCP50", "NIFTYMIDCAP150.NS", "^CNXMIDCAP"]),
                        ("Nifty Smallcap", ["NIFTYSMLCAP250.NS", "^CNXSC"])):
            for tk in tks:
                try:
                    s = yf.download(tk, start=cfg["data"]["start_date"], auto_adjust=True, progress=False)["Close"].squeeze()
                    s.index = pd.to_datetime(s.index).tz_localize(None)
                    if len(s) > 500: extra_idx[f"{nm} ({tk})"] = s; break
                except Exception as ex:
                    print("index failed", nm, tk, ex)
        print("Extra indices:", list(extra_idx))
    return prices, index, market, fo, dl, extra_idx


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--synthetic", action="store_true")
    ap.add_argument("--random-portfolios", type=int, default=60)
    a = ap.parse_args()
    cfg = yaml.safe_load(open("config.yaml")); fcfg = cfg.get("features", {})
    T0 = time.time(); os.makedirs("reports", exist_ok=True)
    cap = cfg["backtest"]["capital"]; H = cfg["model"]["horizon_days"]

    prices, index, market, fo, dl, extra_idx = load_everything(a, cfg)
    tradable = F.tradable_mask(prices, cfg)
    ever = tradable.any(axis=0)
    prices = {k: v.loc[:, ever] for k, v in prices.items()}; tradable = tradable.loc[:, ever]
    close = prices["Close"]

    # ---- 0. survivorship check: does the data contain shares that later stopped trading? ----
    last_day = close.apply(lambda s: s.last_valid_index())
    end_all = close.index[-1]
    stopped = last_day[last_day < end_all - pd.Timedelta(days=60)]
    stopped_by_year = stopped.dt.year.value_counts().sort_index()
    print(f"Shares that stopped trading before the end: {len(stopped)} of {close.shape[1]}", flush=True)

    # ---- 1. features and label exactly as phase 1 ----
    stock_f, dated_f = F.build_features(prices, index, tradable)
    mood_f = F.market_features(market, close, tradable) if (fcfg.get("market_mood") and len(market)) else {}
    fo_sf, fo_df = FO.fo_features(fo, close, tradable) if (fcfg.get("fo") and fo is not None) else ({}, {})
    dl_sf = DL.delivery_features(dl, close, tradable) if (fcfg.get("delivery") and dl is not None) else {}
    set_hint = (json.load(open("models/daily_ranker_info.json")).get("feature_set", "") if os.path.exists("models/daily_ranker_info.json") else "")
    cdl_f = K.candle_features(prices) if "candles" in set_hint else {}
    a158_f = A158.alpha158_features(prices) if "alpha158" in set_hint else {}
    ev_sf, ev_df = E.event_features(E.load(), close, prices["Volume"], tradable) if ("events" in set_hint and not a.synthetic) else ({}, {})
    nw_sf, nw_df = NS.news_features(NS.load(), close) if ("news" in set_hint and not a.synthetic) else ({}, {})
    fwd = (close.shift(-H) / close - 1).where(tradable)
    fwd_rel = fwd.sub(fwd.mean(axis=1), axis=0); del fwd
    panel = F.to_panel({**stock_f, **fo_sf, **dl_sf, **cdl_f, **a158_f, **ev_sf, **nw_sf}, {**dated_f, **mood_f, **fo_df, **ev_df, **nw_df},
                       tradable, fwd_rel).dropna(subset=["ret_20", "vol_20"])
    price_feats = list(stock_f) + list(dated_f)
    groups = {"market mood": list(mood_f), "F&O": list(fo_sf) + list(fo_df), "delivery": list(dl_sf),
              "candles": list(cdl_f), "alpha158": list(a158_f), "events": list(ev_sf) + list(ev_df), "news": list(nw_sf) + list(nw_df)}

    # ---- 2. which model / settings did phase 1 choose? ----
    info = json.load(open("models/daily_ranker_info.json")) if os.path.exists("models/daily_ranker_info.json") and not a.synthetic else {}
    years_json = json.load(open("reports/phase1_years.json")) if os.path.exists("reports/phase1_years.json") and not a.synthetic else {}
    set_name = info.get("feature_set", "Price + market mood")
    feats = list(price_feats)
    for g, cols in groups.items():
        if g in set_name: feats += cols
    feats = [f for f in feats if f in panel.columns]
    folds = {f["test_year"]: (f.get("params_list") or [f["params"]]) for f in years_json.get(set_name, [])}
    n_trials = max(len(years_json), 1) * 4 if years_json else 24      # data sets compared x money-split methods
    split = info.get("best_split", "equal")
    print(f"Model: {set_name} | {len(feats)} inputs | money split: {split} | folds from phase 1: {sorted(folds)}", flush=True)

    # ---- 3. rebuild unseen-year scores with the stored settings (no new tuning) ----
    dates = panel.index.get_level_values("date")
    gap = pd.Timedelta(days=H * 3); seed = cfg["seed"]
    default = [{"n_estimators": 300, "learning_rate": 0.05, "num_leaves": 31, "min_child_samples": 500,
                "reg_lambda": 1.0, "colsample_bytree": 0.8}]
    scores = []
    for ty in sorted(set(dates.year)):
        if ty < cfg["model"]["first_test_year"]: continue
        fit = (dates < pd.Timestamp(f"{ty-1}-01-01") - gap) | ((dates.year == ty - 1) & (dates < pd.Timestamp(f"{ty}-01-01") - gap))
        te = dates.year == ty
        d_fit = panel.loc[fit, feats + ["y"]].dropna(subset=["y"]); d_te = panel.loc[te, feats + ["y"]]
        if len(d_fit) < 20000 or len(d_te) == 0: continue
        plist = folds.get(ty, folds[max(folds)] if folds else default)
        preds = [M.make(p, seed + i).fit(d_fit[feats], d_fit["y"]).predict(d_te[feats]) for i, p in enumerate(plist)]
        scores.append(M.average_ranks(preds, d_te.index))
        print(f"  {ty}: {len(plist)} models refit ({(time.time()-T0)/60:.0f} min)", flush=True)
        del d_fit
    sc = pd.concat(scores)
    score = sc.unstack("ticker").reindex(columns=close.columns)
    start, end = score.index.min(), score.index.max()

    # ---- 4. skill of the scores: daily IC, non-overlapping weekly t-stat ----
    y = panel["y"].reindex(sc.index)
    ic_d = pd.DataFrame({"s": sc, "y": y}).dropna().groupby(level="date").apply(lambda g: g["s"].corr(g["y"], method="spearman"))
    ic_w = ic_d.iloc[::H]
    t_ic = ic_w.mean() / (ic_w.std() + 1e-12) * sqrt(len(ic_w))
    ic_year = ic_d.groupby(ic_d.index.year).agg(["mean", "count"])
    ic_year["t_stat"] = ic_w.groupby(ic_w.index.year).apply(lambda s: s.mean() / (s.std() + 1e-12) * sqrt(len(s)))
    ic_year["share_of_weeks_positive_%"] = ic_w.groupby(ic_w.index.year).apply(lambda s: 100 * (s > 0).mean())

    # the traded score: the AI mixed with 12-month momentum if phase 1 chose a mix (skill/IC above is the AI's own)
    mom_w = float(info.get("momentum_blend", 0) or 0)
    if mom_w:
        score = BL.blend(score, close, tradable, mom_w)
        print(f"Testing the traded mix: {int(round((1-mom_w)*100))}% AI + {int(round(mom_w*100))}% momentum", flush=True)

    # ---- 5. realistic account: model vs simple rules, same simulator, same costs ----
    vol20 = close.pct_change(fill_method=None).rolling(20).std()
    def sim(sco, c=None, method=split):
        return B.simulate(sco, close, tradable, vol20, c or cfg, start, end, method)
    curves, rows = {}, []
    def add(name, res):
        cv, lg, tv, tx = res; curves[name] = cv
        m = B.metrics(cv, name, cap); m["turnover_x_per_year"] = round(tv, 1); m["tax_paid_rs"] = int(tx); rows.append(m)
    add(f"AI model ({NAMES[split]})" + (f" + {int(round(mom_w*100))}% momentum" if mom_w else ""), sim(score))
    print("model simulated", flush=True)
    rules = {
        "Simple rule: 12-month momentum (skip last month)": close.shift(21) / close.shift(252) - 1,
        "Simple rule: 6-month momentum": close.shift(5) / close.shift(126) - 1,
        "Simple rule: near 52-week high": close / close.rolling(252, min_periods=200).max(),
        "Simple rule: low volatility": -close.pct_change(fill_method=None).rolling(60).std(),
    }
    for nm, s in rules.items():
        add(nm, sim(s.reindex(index=score.index)))
        print(nm, "done", flush=True)
    dts = curves[rows[0]["strategy"]].index
    ew = close.pct_change(fill_method=None).where(tradable.shift(1, fill_value=False)).reindex(dts).mean(axis=1).fillna(0)
    curves["All tradable shares, equal weight (no costs/tax)"] = (1 + ew).cumprod()
    rows.append(B.metrics(curves["All tradable shares, equal weight (no costs/tax)"], "All tradable shares, equal weight (no costs/tax)", cap))
    bench = {}
    if index is not None:
        bench["Nifty 50 index"] = pd.Series(index)
    bench.update(extra_idx)
    for nm, s in bench.items():
        s = s.reindex(dts).ffill().bfill()
        if s.notna().all():
            curves[nm] = s / s.iloc[0]; rows.append(B.metrics(curves[nm], nm + " (no costs/tax)", cap))
    table = pd.DataFrame(rows)

    # ---- 6. robustness: costs, slower execution, number of shares ----
    rob = []
    for c in (0.001, 0.003, 0.005):
        k = copy.deepcopy(cfg); k["backtest"]["cost_per_side"] = c
        m = B.metrics(sim(score, k)[0], f"Cost {c*100:.1f}% per buy/sell (base 0.2%)", cap); rob.append(m)
    for lag, lab in ((1, "Orders placed one day late (2 days after the signal)"), (2, "Orders placed two days late (3 days after the signal)")):
        m = B.metrics(sim(score.shift(lag))[0], lab, cap); rob.append(m)
    for k_ in (5, 20):
        k = copy.deepcopy(cfg); k["backtest"]["top_k"] = k_; k["backtest"]["keep_rank"] = 3 * k_
        if k_ == 20: k["backtest"]["max_weight"] = 0.10
        rob.append(B.metrics(sim(score, k)[0], f"Hold {k_} shares instead of 10", cap))
    k = copy.deepcopy(cfg); k["backtest"]["capital"] = 500000
    rob.append(B.metrics(sim(score, k)[0], "Rs 5 lakh account instead of Rs 50,000", 500000))
    rob = pd.DataFrame(rob)
    print("robustness done", flush=True)

    # ---- 7. luck tests ----
    model_cv = curves[rows[0]["strategy"]]
    mr = model_cv.pct_change().fillna(0)
    rng = np.random.RandomState(seed)
    rand_cagr = []
    for i in range(a.random_portfolios):
        rs = pd.DataFrame(rng.rand(*score.shape), index=score.index, columns=score.columns)
        cv = sim(rs)[0]; rand_cagr.append(B.metrics(cv, "r", cap)["CAGR_%"])
    rand_cagr = np.array(rand_cagr)
    pct_beaten = float((rand_cagr < rows[0]["CAGR_%"]).mean() * 100)
    ex = (mr - ew).fillna(0)
    yrs = (dts[-1] - dts[0]).days / 365.25
    ir = ex.mean() / (ex.std() + 1e-12) * sqrt(252)
    t_ex = ir * sqrt(yrs)
    mom_name = "Simple rule: 12-month momentum (skip last month)"
    momr = curves[mom_name].pct_change().fillna(0)
    def boot(diff_ret, n=2000, block=20):
        arr = diff_ret.values; L = len(arr); out = []
        for _ in range(n):
            idx = np.concatenate([np.arange(s, min(s + block, L)) for s in rng.randint(0, L, L // block + 1)])[:L]
            out.append(arr[idx].mean())
        return float((np.array(out) > 0).mean() * 100)
    p_beat_ew = boot(mr - ew); p_beat_mom = boot(mr - momr)
    if mom_w: n_trials *= len(BL.WEIGHTS)                    # the mix weights tried count as extra trials
    dsr, sr_ann, sr0_ann = deflated_sharpe(mr, n_trials)
    nifty = curves.get("Nifty 50 index")
    beta = alpha = None
    if nifty is not None:
        nr = nifty.pct_change().fillna(0); cov = np.cov(mr, nr)
        beta = cov[0, 1] / cov[1, 1]; alpha = (mr.mean() - beta * nr.mean()) * 252 * 100

    # ---- 8. recent years and rolling 1-year excess ----
    yearly = {}
    for nm in [rows[0]["strategy"], mom_name, "All tradable shares, equal weight (no costs/tax)", "Nifty 50 index"]:
        if nm in curves:
            cv = curves[nm]; yearly[nm] = cv.groupby(cv.index.year).last() / cv.groupby(cv.index.year).first() - 1
    yearly = (pd.DataFrame(yearly) * 100).round(1); yearly.index.name = "year"
    roll = (model_cv / model_cv.shift(252)) / (curves["All tradable shares, equal weight (no costs/tax)"] / curves["All tradable shares, equal weight (no costs/tax)"].shift(252)) - 1
    roll = roll.dropna()
    roll_pos = float((roll > 0).mean() * 100) if len(roll) else float("nan")

    # ---- 9. can the orders actually be filled? ----
    val = (close * prices["Volume"]).rolling(20).median()
    cap_rows = []
    reb_days = [d for d in score.index[::cfg["backtest"]["rebalance_days"]]]
    pick_vals = []
    for d in reb_days:
        s = score.loc[d].where(tradable.loc[d]).dropna().sort_values(ascending=False).head(10)
        pick_vals += list(val.loc[d].reindex(s.index).dropna().values)
    pv = np.array(pick_vals)
    for acct in (50000, 500000, 5000000):
        order = acct / 10
        share = order / pv * 100
        cap_rows.append({"account_rs": acct, "order_per_share_rs": int(order),
                         "median_%_of_day_traded_value": round(float(np.median(share)), 3),
                         "worst_5%_of_orders_%": round(float(np.percentile(share, 95)), 3)})
    cap_df = pd.DataFrame(cap_rows)

    # ---- 10. report ----
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    fig, ax = plt.subplots(2, 1, figsize=(10, 8))
    for nm in [rows[0]["strategy"], mom_name, "All tradable shares, equal weight (no costs/tax)", "Nifty 50 index", "Nifty 500"]:
        if nm in curves: ax[0].plot(curves[nm].index, curves[nm].values * cap, label=nm)
    ax[0].set_yscale("log"); ax[0].legend(fontsize=8); ax[0].grid(alpha=.3); ax[0].set_title("Rs 50,000 on unseen years (log scale)")
    if len(roll): ax[1].plot(roll.index, roll.values * 100); ax[1].axhline(0, color="k", lw=.8)
    ax[1].set_title("AI model minus equal-weight, rolling 1-year %"); ax[1].grid(alpha=.3)
    fig.savefig("reports/validation_chart.png", dpi=110, bbox_inches="tight")

    checks = []
    def chk(ok, text): checks.append(("PASS" if ok else "FAIL") + " - " + text); return ok
    ai = rows[0]
    mom = next(r for r in rows if r["strategy"] == mom_name)
    ew_m = next(r for r in rows if r["strategy"].startswith("All tradable"))
    c1 = chk(t_ic > 2, f"Scores have real skill overall (weekly IC t-stat {t_ic:.1f}, need > 2)")
    rec = ic_year.loc[ic_year.index >= end.year - 2, "mean"]
    c2 = chk(rec.mean() > 0.01, f"Skill still present in the last 3 years (avg IC {rec.mean():.4f}, need > 0.01)")
    c3 = chk(ai["CAGR_%"] > mom["CAGR_%"] and ai["Sharpe"] >= mom["Sharpe"], f"Beats a simple 12-month momentum rule ({ai['CAGR_%']}% vs {mom['CAGR_%']}%, Sharpe {ai['Sharpe']} vs {mom['Sharpe']})")
    c4 = chk(p_beat_ew >= 90, f"Beats equal-weight in {p_beat_ew:.0f}% of reshuffled histories (need 90%)")
    c5 = chk(pct_beaten >= 95, f"Beats {pct_beaten:.0f}% of {a.random_portfolios} random portfolios (need 95%)")
    c6 = chk(dsr >= 0.9, f"Probability skill is real after allowing for {n_trials} tries: {dsr*100:.0f}% (need 90%)")
    hi = rob[rob["strategy"].str.startswith("Cost 0.5")]["CAGR_%"].iloc[0]
    c7 = chk(hi > ew_m["CAGR_%"] - 2, f"Survives 0.5% costs ({hi}% CAGR)")
    lag1 = rob[rob["strategy"].str.startswith("Orders placed one day")]["CAGR_%"].iloc[0]
    c8 = chk(lag1 > ai["CAGR_%"] - 3, f"Survives placing orders a day late ({lag1}% vs {ai['CAGR_%']}%) - the plan trades at the close of the day after the signal")
    c9 = chk(len(stopped) > 0.05 * close.shape[1], f"Data includes shares that later stopped trading ({len(stopped)} of {close.shape[1]}); if not, results are flattered (survivorship bias)")
    passed = sum(c.startswith("PASS") for c in checks)
    verdict = ("STRONG: the edge looks real and robust." if passed >= 8 else
               "MIXED: some real signal, but not proven enough for real money yet." if passed >= 5 else
               "WEAK: the back-test result is not reliable evidence of skill.")

    md = [f"# Validation report - {set_name} ({'SYNTHETIC' if a.synthetic else 'real data'})", "",
          f"Unseen period {start.date()} to {end.date()} ({yrs:.1f} years). Same settings phase 1 chose, refit year by year; "
          f"realistic account (whole shares, {cfg['backtest']['cost_per_side']*100:.1f}% cost per side, 20% STCG tax).", "",
          f"## Verdict: {verdict} ({passed}/{len(checks)} checks passed)", "", "\n".join(f"- {c}" for c in checks), "",
          "## Model vs simple rules and indices (same period)", "", table.to_markdown(index=False), "",
          "Simple rules use the same simulator, costs and tax as the AI model. Index rows pay no costs or tax.", "",
          "## Skill by year (IC = how well scores matched next-week winners; 0.02+ is useful)", "",
          ic_year.round(4).to_markdown(), "",
          "## Calendar-year returns %", "", yearly.to_markdown(), "",
          f"AI model ahead of equal-weight over rolling 1-year windows {roll_pos:.0f}% of the time; latest 1-year gap {roll.iloc[-1]*100:+.1f}%." if len(roll) else "", "",
          "## Robustness", "", rob.to_markdown(index=False), "",
          "## Luck tests", "",
          f"- Random portfolios (same rules, random picks): model beat {pct_beaten:.0f}% of {a.random_portfolios}; random median CAGR {np.median(rand_cagr):.1f}%, best {rand_cagr.max():.1f}%",
          f"- Extra return over equal-weight: {ex.mean()*252*100:.1f}%/yr, information ratio {ir:.2f}, t-stat {t_ex:.1f}",
          f"- Block bootstrap: model ahead of equal-weight in {p_beat_ew:.0f}% and of 12-month momentum in {p_beat_mom:.0f}% of reshuffled histories",
          f"- Sharpe {sr_ann:.2f}; Sharpe a no-skill strategy could reach by luck after {n_trials} tries {sr0_ann:.2f}; deflated probability {dsr*100:.0f}%",
          (f"- Beta to Nifty 50 {beta:.2f}; alpha after beta {alpha:.1f}%/yr" if beta is not None else ""), "",
          "## Survivorship check", "",
          f"Shares in the data that stopped trading before the end: {len(stopped):,} of {close.shape[1]:,}. By year they stopped:", "",
          stopped_by_year.rename("shares").to_frame().to_markdown() if len(stopped_by_year) else "(none)", "",
          ("Prices were rebuilt from NSE's daily files, so companies that were later delisted or suspended are included "
           "(no survivorship bias for NSE shares)." if len(stopped) >= 100 else
           "The share list is built from today's NSE/BSE lists. Companies that were delisted earlier are missing, "
           "so past results look better than reality (they skip the losers that later vanished)."), "",
          "## Can orders be filled? (order size vs the share's typical daily traded value)", "", cap_df.to_markdown(index=False), "",
          "_Simulation only. Past paper results do not promise future profit._", f"\nRun time {(time.time()-T0)/60:.1f} min"]
    open("reports/validation_report.md", "w").write("\n".join(md))
    json.dump({"verdict": verdict, "passed": passed, "checks": checks, "table": rows, "robust": rob.to_dict("records"),
               "ic_t": t_ic, "dsr": dsr, "pct_random_beaten": pct_beaten, "p_beat_ew": p_beat_ew, "p_beat_mom": p_beat_mom},
              open("reports/validation.json", "w"), indent=1, default=str)
    print("\n".join(md[:8])); print(table.to_string(index=False))
    print(f"Done in {(time.time()-T0)/60:.1f} min")


if __name__ == "__main__":
    main()
