"""The AI model: LightGBM learns to rank shares by their expected next-week return."""
import random, time
import numpy as np
import pandas as pd
import lightgbm as lgb


def sample_params(rng):
    return {"n_estimators": rng.choice([150, 300, 500]), "learning_rate": rng.choice([0.02, 0.05, 0.1]),
            "num_leaves": rng.choice([15, 31, 63]), "min_child_samples": rng.choice([200, 500, 1000]),
            "reg_lambda": rng.choice([0.0, 1.0, 10.0]), "colsample_bytree": rng.choice([0.6, 0.8, 1.0])}


def make(params, seed):
    return lgb.LGBMRegressor(subsample=0.8, subsample_freq=1, verbose=-1, random_state=seed, n_jobs=-1, **params)


def daily_ic(pred, y, dates):
    """Average day-by-day rank correlation between the model's scores and what really happened."""
    df = pd.DataFrame({"p": pred, "y": y, "d": dates})
    return float(df.groupby("d").apply(lambda g: g["p"].corr(g["y"], method="spearman"), include_groups=False).mean())


def ensemble_params(tried_list, n):
    """The n best settings found (repeat the best ones if fewer were tried). Each gets its own random seed."""
    ps = [p for p, _ in tried_list[:max(n, 1)]]
    while len(ps) < n:
        ps.append(ps[len(ps) % max(len(tried_list), 1)])
    return ps


def average_ranks(preds, index):
    """Average several models: turn each model's scores into within-day ranks (0..1), then average."""
    dates = index.get_level_values("date")
    rk = [pd.Series(p, index=index).groupby(dates).rank(pct=True) for p in preds]
    return sum(rk) / len(rk) if len(rk) > 1 else pd.Series(preds[0], index=index)


def walk_forward(panel, feats, cfg, log=print, budget_minutes=None):
    m = cfg["model"]; seed = cfg["seed"]; rng = random.Random(seed)
    H = m["horizon_days"]
    dates = panel.index.get_level_values("date")
    years = sorted(set(dates.year))
    test_years = [y for y in years if y >= m["first_test_year"]]
    budget_end = time.time() + (budget_minutes or m["time_budget_minutes"]) * 60
    scores, folds = [], []
    for k, ty in enumerate(test_years):
        fold_end = time.time() + max((budget_end - time.time()) / (len(test_years) - k), 5)
        gap = pd.Timedelta(days=H * 3)                                   # embargo: labels never overlap the next period
        tr = (dates < pd.Timestamp(f"{ty-1}-01-01") - gap)
        va = (dates.year == ty - 1) & (dates < pd.Timestamp(f"{ty}-01-01") - gap)
        te = dates.year == ty
        if tr.sum() < 20000 or te.sum() == 0:
            continue
        cols = list(feats) + ["y"]
        d_tr = panel.loc[tr, cols].dropna(subset=["y"]); d_va = panel.loc[va, cols].dropna(subset=["y"])
        tried_list, tried = [], 0
        while True:
            p = sample_params(rng)
            mdl = make(p, seed).fit(d_tr[feats], d_tr["y"])
            ic = daily_ic(mdl.predict(d_va[feats]), d_va["y"].values, d_va.index.get_level_values("date"))
            tried += 1
            if p not in [q for q, _ in tried_list]:
                tried_list.append((p, ic))
            if time.time() > fold_end or tried >= m["max_settings_per_year"]:
                break
        tried_list.sort(key=lambda t: -t[1])
        best, best_ic = tried_list[0]
        plist = ensemble_params(tried_list, m.get("ensemble", 1))
        d_fit = pd.concat([d_tr, d_va]); del d_tr, d_va
        d_te = panel.loc[te, cols]
        preds = [make(pp, seed + i).fit(d_fit[feats], d_fit["y"]).predict(d_te[feats]) for i, pp in enumerate(plist)]
        del d_fit
        scores.append(average_ranks(preds, d_te.index))
        test_ic = daily_ic(scores[-1].values, d_te["y"].values, d_te.index.get_level_values("date")) if d_te["y"].notna().any() else float("nan")
        folds.append({"test_year": ty, "settings_tried": tried, "validation_IC": round(best_ic, 4),
                      "test_IC": round(test_ic, 4), "params": best, "params_list": plist})
        log(f"  {ty}: tried {tried} settings | validation IC {best_ic:.4f} | unseen-year IC {test_ic:.4f}")
    return pd.concat(scores), folds


def train_final(panel, feats, params, cfg, path="models/daily_ranker.txt"):
    """Model(s) trained on ALL history, used for tomorrow's real shortlist.
    params may be one settings dict or a list (ensemble). Returns (list of saved files, importance)."""
    import os, glob
    os.makedirs(os.path.dirname(path), exist_ok=True)
    plist = params if isinstance(params, list) else [params]
    for old in glob.glob(path.replace(".txt", "_*.txt")):
        os.remove(old)
    d = panel.loc[:, list(feats) + ["y"]].dropna(subset=["y"])
    files, imp = [], None
    for i, p in enumerate(plist):
        mdl = make(p, cfg["seed"] + i).fit(d[feats], d["y"])
        f = path if i == 0 else path.replace(".txt", f"_{i}.txt")
        mdl.booster_.save_model(f); files.append(f)
        g = pd.Series(mdl.booster_.feature_importance("gain"), index=feats)
        imp = g if imp is None else imp + g
    return files, (imp / len(plist)).sort_values(ascending=False)
