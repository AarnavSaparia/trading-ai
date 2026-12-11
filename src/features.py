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


def build_features(prices, index_close, tradable=None):
    """Returns (stock_features, date_features).
    stock_features: name -> function that builds a date x ticker table (built one at a time to save memory).
    date_features:  name -> Series by date (same value for every share that day)."""
    close, volume, high, low = prices["Close"], prices["Volume"], prices["High"], prices["Low"]
    ret1 = lambda: close.pct_change(fill_method=None)
    f = {}
    for n in (1, 5, 10, 20, 60, 120):
        f[f"ret_{n}"] = (lambda n=n: close.pct_change(n, fill_method=None))
    f["vol_20"] = lambda: ret1().rolling(20).std()
    f["vol_60"] = lambda: ret1().rolling(60).std()
    f["rsi_14"] = lambda: _rsi(close)
    f["dist_ma50"] = lambda: close / close.rolling(50).mean() - 1
    f["dist_ma200"] = lambda: close / close.rolling(200).mean() - 1
    f["near_high_250"] = lambda: close / close.rolling(250, min_periods=120).max()
    f["range_20"] = lambda: ((high - low) / close).rolling(20).mean()
    f["vol_z_20"] = lambda: (volume - volume.rolling(20).mean()) / (volume.rolling(20).std() + 1e-9)
    f["log_value"] = lambda: np.log1p((close * volume).rolling(20).median())
    dated = {}
    if index_close is not None and len(index_close):
        idx = index_close.reindex(close.index).ffill()
        mret = idx.pct_change(20, fill_method=None)
        f["rel_mkt_20"] = lambda: close.pct_change(20, fill_method=None).sub(mret, axis=0)
        dated["mkt_ret_20"] = mret
    for k in ("ret_5", "ret_20", "ret_60", "vol_20", "log_value"):
        f[k + "_rank"] = (lambda k=k: (f[k]().where(tradable) if tradable is not None else f[k]()).rank(axis=1, pct=True))
    return f, dated


def to_panel(stock_feats, dated_feats, mask, fwd_rel=None):
    """Long table: one row per (date, ticker) that is tradable that day.
    Builds features one by one and picks only tradable cells (low memory)."""
    mv = mask.fillna(False).values.astype(bool)
    ri, ci = np.nonzero(mv)
    dates, tickers = mask.index[ri], mask.columns[ci]
    cols = {}
    for k, fn in stock_feats.items():
        wide = fn()
        cols[k] = wide.reindex(index=mask.index, columns=mask.columns).values[ri, ci].astype("float32")
        del wide
    for k, ser in dated_feats.items():
        cols[k] = ser.reindex(mask.index).values[ri].astype("float32")
    if fwd_rel is not None:
        cols["y"] = fwd_rel.reindex(index=mask.index, columns=mask.columns).values[ri, ci].astype("float32")
    panel = pd.DataFrame(cols, index=pd.MultiIndex.from_arrays([dates, tickers], names=["date", "ticker"]))
    return panel.replace([np.inf, -np.inf], np.nan)


def market_features(market, close, tradable=None):
    """Market-wide mood, same value for every share on a day (returned per date, not per share).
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
    if tradable is not None:                                # breadth among shares tradable that day only
        ret1 = ret1.where(tradable.shift(1, fill_value=False))
    cols["breadth_up"] = (ret1 > 0).sum(axis=1) / ret1.notna().sum(axis=1).clip(lower=1)
    cols["breadth_up_10"] = cols["breadth_up"].rolling(10).mean()
    ma = close.rolling(200).mean()
    ok = ma.notna() & (tradable if tradable is not None else True)
    cols["breadth_ma200"] = ((close > ma) & ok).sum(axis=1) / ok.sum(axis=1).clip(lower=1)
    return {k: v.astype("float32") for k, v in cols.items()}
