"""Mix the AI score with a simple 12-month momentum rank.

The validation showed plain 12-month momentum (skip the last month) made more money than the AI alone,
while the AI ranks shares in a different way. Mixing the two ranks can beat both. The mix weight is
chosen honestly: each year uses only the weight that worked best in the years before it, and the mix is
kept only if that walk-forward result is at least as good as the AI alone on both return and Sharpe.
"""
import numpy as np
import pandas as pd

from src import backtest as B

WEIGHTS = (0.0, 0.25, 0.5, 0.75)


def momentum(close):
    """12-month return, skipping the most recent month (same rule as in the validation)."""
    return close.shift(21) / close.shift(252) - 1


def blend(score, close, tradable, w):
    """(1-w) * AI percentile rank + w * momentum percentile rank, within each day, tradable shares only."""
    if not w:
        return score
    sc = score.where(tradable.reindex_like(score).fillna(False).astype(bool))
    mom = momentum(close).reindex_like(sc).where(sc.notna())
    ra = sc.rank(axis=1, pct=True)
    rm = mom.rank(axis=1, pct=True)
    rm = rm.where(rm.notna(), 0.5).where(ra.notna())       # no 12-month history -> neutral momentum
    return (1 - w) * ra + w * rm


def blend_today(s, close, tradable, w):
    """Same mix for one day (live trading). s: Series ticker -> AI score for the last day of close."""
    if not w or not len(s):
        return s
    last = close.index[-1]
    m = momentum(close).loc[last].reindex(s.index)
    ra = s.rank(pct=True)
    rm = m.rank(pct=True).fillna(0.5)
    return (1 - w) * ra + w * rm


def _sharpe(r):
    r = r.dropna()
    return float(r.mean() / (r.std() + 1e-12) * np.sqrt(252)) if len(r) > 20 else -np.inf


def choose(score, close, tradable, cfg, start, end, cap, weights=WEIGHTS, min_years=2):
    """Returns (weight to use live, table of results, walk-forward curve)."""
    curves = {w: B.paper_trade(blend(score, close, tradable, w), close, tradable, cfg, start, end)[0]
              for w in weights}
    rets = pd.DataFrame({w: c.pct_change().fillna(0) for w, c in curves.items()})
    years = sorted(set(rets.index.year))
    wf, used = [], {}
    for y in years:
        past = rets[rets.index.year < y]
        if len(set(past.index.year)) < min_years:
            w = 0.0
        else:
            w = max(weights, key=lambda k: (_sharpe(past[k]), -k))
        used[y] = w
        wf.append(rets.loc[rets.index.year == y, w])
    wf_curve = (1 + pd.concat(wf)).cumprod()

    rows = [dict(B.metrics(curves[w], f"AI {int(round((1-w)*100))}% + momentum {int(round(w*100))}%", cap), weight=w)
            for w in weights]
    rows.append(dict(B.metrics(wf_curve, "Walk-forward mix (weight picked from earlier years only)", cap), weight=np.nan))
    table = pd.DataFrame(rows)
    ai = table.iloc[0]; wfm = table.iloc[-1]
    honest_ok = (wfm["CAGR_%"] >= ai["CAGR_%"]) and (wfm["Sharpe"] >= ai["Sharpe"])
    full_best = max(weights, key=lambda k: (_sharpe(rets[k]), -k))
    w_live = full_best if honest_ok else 0.0
    table["years_used"] = ""
    table.loc[table.index[-1], "years_used"] = ", ".join(f"{y}:{used[y]}" for y in years)
    return float(w_live), table, curves[w_live] if w_live in curves else curves[0.0], honest_ok
