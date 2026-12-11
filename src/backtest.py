"""Paper-trading simulator and performance numbers."""
import numpy as np
import pandas as pd


def paper_trade(score, close, tradable, cfg, start, end):
    """score: date x ticker. Decide at the close of day t, trade at the close of day t+1 (no peeking).
    Holds the top_k tradable shares in equal amounts; costs charged on everything bought and sold."""
    b = cfg["backtest"]
    top_k, every, cost = b["top_k"], b["rebalance_days"], b["cost_per_side"]
    dates = close.index[(close.index >= start) & (close.index <= end)]
    rets = close.pct_change(fill_method=None).reindex(dates)
    cols = close.columns
    w = pd.Series(0.0, index=cols)
    eq, curve, log, turn_total, pending = 1.0, [], [], 0.0, None
    reb_days = set(dates[::every])
    for d in dates:
        r = rets.loc[d]
        held_dead = (w > 0) & r.isna() & close.loc[d].isna()     # share stopped trading: exit at last price
        if held_dead.any():
            w[held_dead] = 0.0
        eq *= 1 + float((w * r.fillna(0)).sum())
        w = w * (1 + r.fillna(0))
        w = w / w.sum() if w.sum() > 0 else w
        if pending is not None:
            turnover = float((pending - w).abs().sum())
            eq *= 1 - cost * turnover
            turn_total += turnover
            log.append({"date": d.date().isoformat(), "turnover": round(turnover, 3),
                        "holdings": " ".join(pending.index[pending > 0])})
            w, pending = pending, None
        curve.append(eq)
        if d in reb_days and d in score.index:
            s = score.loc[d].where(tradable.loc[d]).dropna()
            if len(s) >= top_k:
                pending = pd.Series(0.0, index=cols)
                pending[s.nlargest(top_k).index] = 1.0 / top_k
    return pd.Series(curve, index=dates), pd.DataFrame(log), turn_total


def metrics(curve, name, capital):
    r = curve.pct_change().dropna()
    years = max((curve.index[-1] - curve.index[0]).days / 365.25, 1e-9)
    cagr = curve.iloc[-1] ** (1 / years) - 1
    return {"strategy": name,
            "final_value_rs": int(round(capital * curve.iloc[-1])),
            "total_return_%": round((curve.iloc[-1] - 1) * 100, 1),
            "CAGR_%": round(cagr * 100, 1),
            "Sharpe": round(float(np.sqrt(252) * r.mean() / (r.std() + 1e-12)), 2),
            "max_drawdown_%": round(float((curve / curve.cummax() - 1).min()) * 100, 1)}
