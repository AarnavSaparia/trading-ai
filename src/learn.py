"""The learning loop: the model checks its own results and keeps itself up to date.

1. Every trading day (live.py): once 5 trading days have passed after a day's scores, compare those scores with
   what the shares really did (IC = rank match between score and 5-day return vs the market, and how much the
   top 10 beat the market). Saved to live/skill.csv.
2. Every week (retrain.py): re-learn from all data up to today. Before the new model is used, the same refit is
   tested on the last 3 months it has not seen; if it shows no skill there, the current model is kept.
3. If the live record shows the model has lost its skill (60+ measured days, average IC below zero), the weekly
   job asks for a full new model search (phase 1), which may pick different data and settings (at most once
   every 90 days). A full search also runs every quarter on its own.
"""
import os
import numpy as np
import pandas as pd

from src import model as M

SKILL = os.path.join("live", "skill.csv")
MIN_DAYS_FOR_RESEARCH = 60


def live_skill(scores, close, horizon=5, top_k=10):
    """scores: date x ticker (live scores). Returns one row per scored day whose result is known."""
    if scores is None or scores.empty:
        return pd.DataFrame(columns=["date", "ic", "shares", "top10_vs_market_%"])
    days = close.index
    rows = []
    for d, s in scores.iterrows():
        if d not in days:
            continue
        i = days.get_loc(d)
        if i + horizon >= len(days):
            continue                                     # result not known yet
        fwd = close.iloc[i + horizon] / close.iloc[i] - 1
        s = s.dropna()
        f = fwd.reindex(s.index)
        ok = f.notna() & np.isfinite(f)
        s, f = s[ok], f[ok]
        if len(s) < 50:
            continue
        rel = f - f.mean()
        ic = s.rank().corr(rel.rank())
        top = rel[s.sort_values(ascending=False).index[:top_k]].mean()
        rows.append({"date": d.strftime("%Y-%m-%d"), "ic": round(float(ic), 4), "shares": int(len(s)),
                     "top10_vs_market_%": round(float(top) * 100, 3)})
    return pd.DataFrame(rows)


def skill_summary(sk, window=MIN_DAYS_FOR_RESEARCH):
    """Plain-language status from the live skill record."""
    n = len(sk)
    if n == 0:
        return {"live_days_measured": 0, "live_skill_ic": "", "live_top10_vs_market_%": "",
                "learning_status": "Collecting results (first check 5 trading days after the first picks)"}
    last = sk.tail(window)
    ic = float(last["ic"].mean()); top = float(last["top10_vs_market_%"].mean())
    if n < 20:
        status = f"Learning - {n} days measured so far (needs 20+ for a fair read)"
    elif ic > 0.01:
        status = "Skill confirmed on live data"
    elif ic > 0:
        status = "Weak skill on live data - watching"
    elif n >= MIN_DAYS_FOR_RESEARCH:
        status = "Skill lost on live data - full model search requested"
    else:
        status = "Below zero so far - watching (needs 60 days before acting)"
    return {"live_days_measured": n, "live_skill_ic": round(ic, 4), "live_top10_vs_market_%": round(top, 3),
            "learning_status": status}


def needs_research(sk, info=None, cooldown_days=90):
    """Live skill below zero for 60+ measured days, and no model search in the last 90 days."""
    if not (len(sk) >= MIN_DAYS_FOR_RESEARCH and float(sk.tail(MIN_DAYS_FOR_RESEARCH)["ic"].mean()) < 0):
        return False
    chosen = (info or {}).get("chosen_on")
    if chosen and (pd.Timestamp.today() - pd.Timestamp(chosen)).days < cooldown_days:
        return False
    return True


def holdout_check(panel, feats, params, cfg, test_days=63):
    """Refit with the stored settings on data before the last ~3 months, score those months, return the IC.
    This tests the weekly refit itself on days it has not seen."""
    H = cfg["model"]["horizon_days"]
    lab = panel.dropna(subset=["y"])
    dates = pd.DatetimeIndex(sorted(lab.index.get_level_values("date").unique()))
    if len(dates) < test_days + 300:
        return float("nan"), None
    t0 = dates[-test_days]
    gap = pd.Timedelta(days=H * 3)
    d = lab.index.get_level_values("date")
    fit = lab[d < t0 - gap]; te = lab[d >= t0]
    preds = [M.make(p, cfg["seed"] + i).fit(fit[feats], fit["y"]).predict(te[feats]) for i, p in enumerate(params)]
    sc = M.average_ranks(preds, te.index)
    ic = M.daily_ic(sc.values, te["y"].values, te.index.get_level_values("date"))
    return float(ic), (t0.date(), dates[-1].date())
