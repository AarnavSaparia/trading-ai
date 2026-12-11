"""Turn prices into the numbers the model learns from. Everything uses only past data."""
import numpy as np
import pandas as pd


def _rsi(close, n=14):
    d = close.diff()
    up = d.clip(lower=0).rolling(n).mean()
    dn = (-d.clip(upper=0)).rolling(n).mean()
    return 100 - 100 / (1 + up / (dn + 1e-9))


def tradable_mask(prices, cfg):
    t = cfg["tradable"]
    close, volume = prices["Close"], prices["Volume"]
    value_cr = (close * volume) / 1e7
    med = value_cr.rolling(20, min_periods=15).median()
    return (close >= t["min_price"]) & (med >= t["min_median_value_cr"])


def build_features(prices, index_close):
    close, volume, high, low = prices["Close"], prices["Volume"], prices["High"], prices["Low"]
    ret1 = close.pct_change(fill_method=None)
    f = {}
    for n in (1, 5, 10, 20, 60, 120):
        f[f"ret_{n}"] = close.pct_change(n, fill_method=None)
    f["vol_20"] = ret1.rolling(20).std()
    f["vol_60"] = ret1.rolling(60).std()
    f["rsi_14"] = _rsi(close)
    f["dist_ma50"] = close / close.rolling(50).mean() - 1
    f["dist_ma200"] = close / close.rolling(200).mean() - 1
    f["near_high_250"] = close / close.rolling(250, min_periods=120).max()
    f["range_20"] = ((high - low) / close).rolling(20).mean()
    f["vol_z_20"] = (volume - volume.rolling(20).mean()) / (volume.rolling(20).std() + 1e-9)
    f["log_value"] = np.log1p((close * volume).rolling(20).median())
    if index_close is not None and len(index_close):
        idx = index_close.reindex(close.index).ffill()
        f["rel_mkt_20"] = f["ret_20"].sub(idx.pct_change(20, fill_method=None), axis=0)
        f["mkt_ret_20"] = pd.DataFrame(np.repeat(idx.pct_change(20, fill_method=None).values[:, None], close.shape[1], 1),
                                       index=close.index, columns=close.columns)
    for k in ("ret_5", "ret_20", "ret_60", "vol_20", "log_value"):
        f[k + "_rank"] = f[k].rank(axis=1, pct=True)
    return f


def to_panel(feats, mask, fwd_rel=None):
    """Long table: one row per (date, ticker) that is tradable that day."""
    m = mask.stack()
    m = m[m]
    idx = m.index
    cols = {k: v.stack(future_stack=True).reindex(idx).astype("float32") for k, v in feats.items()}
    panel = pd.DataFrame(cols, index=idx)
    if fwd_rel is not None:
        panel["y"] = fwd_rel.stack(future_stack=True).reindex(idx).astype("float32")
    panel.index.names = ["date", "ticker"]
    return panel.replace([np.inf, -np.inf], np.nan)


def market_features(market, close):
    """Market-wide mood, same value for every share on a day.
    Global series are shifted one day: we only use what was known before India's close."""
    idx = close.index
    m = market.reindex(idx.union(market.index)).sort_index().ffill().reindex(idx)
    m = m.shift(1)                                           # no peeking at same-day foreign closes
    cols = {}
    for c in m.columns:
        for n in (1, 5, 20):
            cols[f"mkt_{c}_ret{n}"] = m[c].pct_change(n, fill_method=None)
        cols[f"mkt_{c}_z60"] = (m[c] - m[c].rolling(60).mean()) / (m[c].rolling(60).std() + 1e-9)
    ret1 = close.pct_change(fill_method=None)
    cols["breadth_up"] = (ret1 > 0).sum(axis=1) / ret1.notna().sum(axis=1).clip(lower=1)
    cols["breadth_up_10"] = cols["breadth_up"].rolling(10).mean()
    above = (close > close.rolling(200).mean())
    cols["breadth_ma200"] = above.sum(axis=1) / close.rolling(200).mean().notna().sum(axis=1).clip(lower=1)
    out = {}
    for k, v in cols.items():
        out[k] = pd.DataFrame(np.repeat(v.values[:, None], close.shape[1], 1), index=idx, columns=close.columns)
    return out
