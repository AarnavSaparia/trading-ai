"""Paper-trading simulator and performance numbers."""
import numpy as np
import pandas as pd


def paper_trade(score, close, tradable, cfg, start, end):
    """score: date x ticker. Decide at the close of day t, trade at the close of day t+1 (no peeking).
    Holds the top_k tradable shares in equal amounts; costs charged on everything bought and sold."""
    b = cfg["backtest"]
    top_k, every, cost = b["top_k"], b["rebalance_days"], b["cost_per_side"]
    keep_rank = b.get("keep_rank", top_k)          # keep a held share while it stays in the top keep_rank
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
                ranked = s.sort_values(ascending=False)
                held = [t for t in w.index[w > 0] if t in ranked.index[:keep_rank]]
                picks = held + [t for t in ranked.index if t not in held][:max(top_k - len(held), 0)]
                picks = picks[:top_k]
                current = set(w.index[w > 0])
                if not current:
                    pending = pd.Series(0.0, index=cols); pending[picks] = 1.0 / top_k
                elif set(picks) != current:
                    pending = w.copy()                                  # only trade what changes
                    exits = [t for t in current if t not in picks]
                    entries = [t for t in picks if t not in current]
                    freed = float(pending[exits].sum()) + max(0.0, 1.0 - float(pending.sum()))
                    pending[exits] = 0.0
                    if entries:
                        pending[entries] = freed / len(entries)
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


# ---------------------------------------------------------------------------
# Realistic simulator: whole shares, cash, costs, yearly short-term capital gains tax, smart weights
# ---------------------------------------------------------------------------

def target_weights(scores, vols, method, max_w=0.25):
    """scores/vols: Series for the chosen shares. Returns weights summing to 1, none above max_w."""
    n = len(scores)
    if n == 0:
        return pd.Series(dtype=float)
    if method == "confidence":                        # higher score -> more money (rank based, stable)
        w = scores.rank()
    elif method == "risk":                            # steadier shares get more money
        w = 1.0 / vols.clip(lower=0.005)
    elif method == "confidence_risk":
        w = scores.rank() / vols.clip(lower=0.005)
    else:
        w = pd.Series(1.0, index=scores.index)
    w = w.fillna(w.median() if w.notna().any() else 1.0).clip(lower=1e-9)
    w = w / w.sum()
    for _ in range(20):                               # cap and spread the excess to the others
        over = w > max_w
        if not over.any():
            break
        excess = float((w[over] - max_w).sum())
        w[over] = max_w
        under = ~over
        if under.any():
            w[under] += excess * w[under] / w[under].sum()
    return w / w.sum()


def simulate(score, close, tradable, vol20, cfg, start, end, method="equal"):
    """Day-by-day account: cash + whole shares. Decide at day t close, trade at day t+1 close.
    Returns (value curve divided by capital, trade log DataFrame, turnover per year, tax paid)."""
    b = cfg["backtest"]
    cap = float(b["capital"]); top_k = b["top_k"]; keep_rank = b.get("keep_rank", top_k)
    every = b["rebalance_days"]; cost = b["cost_per_side"]
    tax_rate = b.get("stcg_tax", 0.20); whole = b.get("whole_shares", True); max_w = b.get("max_weight", 0.25)
    dates = close.index[(close.index >= start) & (close.index <= end)]
    px_all = close.ffill(limit=5)
    cash, shares, basis = cap, {}, {}                # basis = average buy price per share
    realised, carry_loss, tax_paid, traded = 0.0, 0.0, 0.0, 0.0
    curve, log, pending = [], [], None
    reb = set(dates[::every])
    year = dates[0].year if len(dates) else None

    def value(d):
        px = px_all.loc[d]
        return cash + sum(q * float(px.get(t, np.nan)) for t, q in shares.items() if np.isfinite(px.get(t, np.nan)))

    for d in dates:
        px = px_all.loc[d]
        # yearly tax on net short-term gains (losses carried forward)
        if d.year != year:
            net = realised - carry_loss
            if net > 0:
                tax = tax_rate * net; cash -= tax; tax_paid += tax; carry_loss = 0.0
            else:
                carry_loss = -net
            realised, year = 0.0, d.year
        # shares that stopped trading: sell at last known price
        for t in [t for t in shares if not np.isfinite(px.get(t, np.nan))]:
            last = float(close[t].loc[:d].dropna().iloc[-1]) if close[t].loc[:d].notna().any() else 0.0
            q = shares.pop(t); amt = q * last
            cash += amt * (1 - cost); traded += amt; realised += q * (last - basis.pop(t, last))
            log.append({"date": d.date().isoformat(), "ticker": t, "side": "SELL (stopped trading)", "shares": q, "price": round(last, 2)})
        if pending is not None:
            tot = value(d)
            want = {t: tot * w for t, w in pending.items()}
            # sells first (raise cash), then buys
            for t in list(shares):
                p = float(px.get(t, np.nan))
                if not np.isfinite(p) or p <= 0:
                    continue
                tgt_q = (np.floor(want.get(t, 0) / p) if whole else want.get(t, 0) / p)
                if t in want and abs(tgt_q - shares[t]) * p < 0.25 * want[t]:
                    continue                                          # close enough: don't churn
                if tgt_q < shares[t]:
                    q = shares[t] - tgt_q; amt = q * p
                    cash += amt * (1 - cost); traded += amt; realised += q * (p - basis[t])
                    shares[t] -= q
                    log.append({"date": d.date().isoformat(), "ticker": t, "side": "SELL", "shares": round(q, 4), "price": round(p, 2)})
                    if shares[t] <= 1e-9:
                        shares.pop(t); basis.pop(t, None)
            for t, amt_want in want.items():
                p = float(px.get(t, np.nan))
                if not np.isfinite(p) or p <= 0:
                    continue
                have = shares.get(t, 0.0)
                tgt_q = np.floor(amt_want / p) if whole else amt_want / p
                if have and abs(tgt_q - have) * p < 0.25 * amt_want:
                    continue
                q = tgt_q - have
                if q <= 0:
                    continue
                q = min(q, np.floor(cash / (p * (1 + cost))) if whole else cash / (p * (1 + cost)))
                if q <= 0:
                    continue
                amt = q * p; cash -= amt * (1 + cost); traded += amt
                basis[t] = (basis.get(t, 0.0) * have + amt) / (have + q); shares[t] = have + q
                log.append({"date": d.date().isoformat(), "ticker": t, "side": "BUY", "shares": round(q, 4), "price": round(p, 2)})
            pending = None
        curve.append(value(d) / cap)
        if d in reb and d in score.index:
            s = score.loc[d].where(tradable.loc[d]).dropna()
            if whole:                                            # skip shares one slot can't afford even 1 of
                slot = value(d) / top_k
                s = s[(px.reindex(s.index) <= slot) | s.index.isin(list(shares))]
            if len(s) >= top_k:
                ranked = s.sort_values(ascending=False)
                held = [t for t in shares if t in ranked.index[:keep_rank]]
                picks = (held + [t for t in ranked.index if t not in held])[:top_k]
                if set(picks) != set(shares) or not shares:
                    v = vol20.loc[d].reindex(picks) if vol20 is not None else pd.Series(0.02, index=picks)
                    pending = target_weights(s.reindex(picks), v, method, max_w).to_dict()
    curve = pd.Series(curve, index=dates)
    yrs = max((dates[-1] - dates[0]).days / 365.25, 1e-9) if len(dates) else 1
    avg_val = float(curve.mean() * cap) if len(curve) else cap
    return curve, pd.DataFrame(log), traded / avg_val / yrs, tax_paid
