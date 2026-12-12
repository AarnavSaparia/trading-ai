"""Alpha158-style factors (the price/volume factor library from Microsoft Qlib), rebuilt for our data.

Formulas follow Qlib's Alpha158 handler: candle shape (KMID, KLEN, KUP, KLOW, KSFT ...) and rolling
factors over several windows (ROC, MA, STD, BETA, RSQR, RESI, MAX, MIN, QTLU, QTLD, RSV, CORR, CORD,
CNTP, CNTN, SUMP, SUMN, VMA, VSTD, WVMA, VSUMP, VSUMN). Prices are divided by today's close so the
numbers compare across shares. Only past and same-day data are used.
Windows 5, 20 and 60 days (Qlib uses 5/10/20/30/60; three keep memory in check for ~2,000 shares).
Returns name -> function building a date x ticker table.
"""
import numpy as np
import pandas as pd

WINDOWS = (5, 20, 60)


def alpha158_features(prices, windows=WINDOWS):
    O, H, L, C, V = (prices[k] for k in ("Open", "High", "Low", "Close", "Volume"))
    f32 = lambda df: df.replace([np.inf, -np.inf], np.nan).astype("float32")
    eps = 1e-12
    hl = lambda: (H - L) + eps
    feats = {
        "a158_KMID": lambda: f32((C - O) / O),
        "a158_KLEN": lambda: f32((H - L) / O),
        "a158_KMID2": lambda: f32((C - O) / hl()),
        "a158_KUP": lambda: f32((H - np.maximum(O, C)) / O),
        "a158_KUP2": lambda: f32((H - np.maximum(O, C)) / hl()),
        "a158_KLOW": lambda: f32((np.minimum(O, C) - L) / O),
        "a158_KLOW2": lambda: f32((np.minimum(O, C) - L) / hl()),
        "a158_KSFT": lambda: f32((2 * C - H - L) / O),
        "a158_KSFT2": lambda: f32((2 * C - H - L) / hl()),
        "a158_OPEN0": lambda: f32(O / C),
        "a158_HIGH0": lambda: f32(H / C),
        "a158_LOW0": lambda: f32(L / C),
    }
    lv = lambda: np.log(V + 1)
    ret = lambda: C / C.shift(1) - 1
    up = lambda: (C - C.shift(1)).clip(lower=0)
    dn = lambda: (C.shift(1) - C).clip(lower=0)

    def slope_parts(d):
        """Rolling regression of close on time: slope (BETA), R-squared (RSQR), last residual (RESI)."""
        c = C.astype("float64")                          # float64: avoids rounding errors in the products
        t = pd.Series(np.arange(len(c), dtype="float64"), index=c.index)
        mt = t.rolling(d).mean(); vt = t.rolling(d).var(ddof=0)
        mc = c.rolling(d, min_periods=d).mean()
        cov = (c.mul(t, axis=0)).rolling(d, min_periods=d).mean() - mc.mul(mt, axis=0)
        beta = cov.div(vt, axis=0)
        vc = c.rolling(d, min_periods=d).var(ddof=0)
        rsq = (cov ** 2).div(vt, axis=0) / (vc + eps)
        resi = c - (mc + beta.mul(t - mt, axis=0))
        return beta, rsq, resi

    for d in windows:
        feats[f"a158_ROC{d}"] = (lambda d=d: f32(C.shift(d) / C))
        feats[f"a158_MA{d}"] = (lambda d=d: f32(C.rolling(d, min_periods=d).mean() / C))
        feats[f"a158_STD{d}"] = (lambda d=d: f32(C.rolling(d, min_periods=d).std() / C))
        feats[f"a158_BETA{d}"] = (lambda d=d: f32(slope_parts(d)[0] / C))
        feats[f"a158_RSQR{d}"] = (lambda d=d: f32(slope_parts(d)[1]))
        feats[f"a158_RESI{d}"] = (lambda d=d: f32(slope_parts(d)[2] / C))
        feats[f"a158_MAX{d}"] = (lambda d=d: f32(H.rolling(d, min_periods=d).max() / C))
        feats[f"a158_MIN{d}"] = (lambda d=d: f32(L.rolling(d, min_periods=d).min() / C))
        feats[f"a158_QTLU{d}"] = (lambda d=d: f32(C.rolling(d, min_periods=d).quantile(0.8) / C))
        feats[f"a158_QTLD{d}"] = (lambda d=d: f32(C.rolling(d, min_periods=d).quantile(0.2) / C))
        feats[f"a158_RSV{d}"] = (lambda d=d: f32((C - L.rolling(d, min_periods=d).min()) /
                                               (H.rolling(d, min_periods=d).max() - L.rolling(d, min_periods=d).min() + eps)))
        feats[f"a158_CORR{d}"] = (lambda d=d: f32(C.rolling(d, min_periods=d).corr(lv())))
        feats[f"a158_CORD{d}"] = (lambda d=d: f32((C / C.shift(1)).rolling(d, min_periods=d).corr(np.log(V / V.shift(1) + 1))))
        feats[f"a158_CNTP{d}"] = (lambda d=d: f32((C > C.shift(1)).astype("float32").rolling(d, min_periods=d).mean().where(C.notna())))
        feats[f"a158_CNTN{d}"] = (lambda d=d: f32((C < C.shift(1)).astype("float32").rolling(d, min_periods=d).mean().where(C.notna())))
        feats[f"a158_SUMP{d}"] = (lambda d=d: f32(up().rolling(d, min_periods=d).sum() / ((C - C.shift(1)).abs().rolling(d, min_periods=d).sum() + eps)))
        feats[f"a158_SUMN{d}"] = (lambda d=d: f32(dn().rolling(d, min_periods=d).sum() / ((C - C.shift(1)).abs().rolling(d, min_periods=d).sum() + eps)))
        feats[f"a158_VMA{d}"] = (lambda d=d: f32(V.rolling(d, min_periods=d).mean() / (V + eps)))
        feats[f"a158_VSTD{d}"] = (lambda d=d: f32(V.rolling(d, min_periods=d).std() / (V + eps)))
        feats[f"a158_WVMA{d}"] = (lambda d=d: f32(((ret().abs() * V).rolling(d, min_periods=d).std()) /
                                                ((ret().abs() * V).rolling(d, min_periods=d).mean() + eps)))
        feats[f"a158_VSUMP{d}"] = (lambda d=d: f32((V - V.shift(1)).clip(lower=0).rolling(d, min_periods=d).sum() /
                                                 ((V - V.shift(1)).abs().rolling(d, min_periods=d).sum() + eps)))
        feats[f"a158_VSUMN{d}"] = (lambda d=d: f32((V.shift(1) - V).clip(lower=0).rolling(d, min_periods=d).sum() /
                                                 ((V - V.shift(1)).abs().rolling(d, min_periods=d).sum() + eps)))
    return feats
