"""Candlestick and chart patterns taught in trading classes, turned into numbers the model can test.

Every pattern uses only the day's own candle and earlier candles (no peeking). The model decides
whether a pattern actually helps - if it doesn't, the back-test shows no gain and it is dropped.
Returns name -> function building a date x ticker table (built one at a time to save memory).
"""
import numpy as np
import pandas as pd


def candle_features(prices):
    O, H, L, C, V = (prices[k] for k in ("Open", "High", "Low", "Close", "Volume"))
    rng = lambda: (H - L).where(H > L)
    body = lambda: (C - O) / rng()                                   # +1 full green, -1 full red
    upper = lambda: (H - np.maximum(O, C)) / rng()
    lower = lambda: (np.minimum(O, C) - L) / rng()
    pc, po = C.shift(1), O.shift(1)
    trend5 = lambda: C.shift(1) / C.shift(6) - 1                      # trend before today's candle
    f32 = lambda df: df.astype("float32")

    def hammer():
        b, u, l = body(), upper(), lower()
        return f32(((l >= 0.6) & (b.abs() <= 0.3) & (u <= 0.15) & (trend5() < 0)).where(b.notna()))

    def shooting_star():
        b, u, l = body(), upper(), lower()
        return f32(((u >= 0.6) & (b.abs() <= 0.3) & (l <= 0.15) & (trend5() > 0)).where(b.notna()))

    def bull_engulf():
        return f32(((pc < po) & (C > O) & (O <= pc) & (C >= po)).where(C.notna() & pc.notna()))

    def bear_engulf():
        return f32(((pc > po) & (C < O) & (O >= pc) & (C <= po)).where(C.notna() & pc.notna()))

    def morning_star():
        b = body(); b1, b2 = b.shift(1), b.shift(2)
        mid2 = (O.shift(2) + C.shift(2)) / 2
        return f32(((b2 <= -0.6) & (b1.abs() <= 0.3) & (b >= 0.5) & (C > mid2)).where(b.notna() & b2.notna()))

    def evening_star():
        b = body(); b1, b2 = b.shift(1), b.shift(2)
        mid2 = (O.shift(2) + C.shift(2)) / 2
        return f32(((b2 >= 0.6) & (b1.abs() <= 0.3) & (b <= -0.5) & (C < mid2)).where(b.notna() & b2.notna()))

    def soldiers():
        b = body(); up = (b > 0.5) & (C > pc)
        return f32((up & up.shift(1, fill_value=False) & up.shift(2, fill_value=False)).where(b.notna()))

    def crows():
        b = body(); dn = (b < -0.5) & (C < pc)
        return f32((dn & dn.shift(1, fill_value=False) & dn.shift(2, fill_value=False)).where(b.notna()))

    def bull_count_5():
        s = hammer().fillna(0) + bull_engulf().fillna(0) + morning_star().fillna(0) + soldiers().fillna(0)
        return f32(s.rolling(5, min_periods=1).sum().where(C.notna()))

    def bear_count_5():
        s = shooting_star().fillna(0) + bear_engulf().fillna(0) + evening_star().fillna(0) + crows().fillna(0)
        return f32(s.rolling(5, min_periods=1).sum().where(C.notna()))

    def gap():
        return f32(O / pc - 1)

    def gap_held():                                                  # gap up that closed above open (strong)
        g = O / pc - 1
        return f32(((g > 0.02) & (C > O)).astype("float32") - ((g < -0.02) & (C < O)).astype("float32")).where(g.notna())

    def inside_bar():
        return f32(((H <= H.shift(1)) & (L >= L.shift(1))).where(C.notna() & pc.notna()))

    def outside_bar():
        return f32(((H > H.shift(1)) & (L < L.shift(1))).where(C.notna() & pc.notna()))

    def nr7():
        r = H - L
        return f32((r <= r.rolling(7).min()).where(r.rolling(7).count() == 7))

    def breakout(n, up=True):
        def fn():
            prior = H.shift(1).rolling(n, min_periods=n).max() if up else L.shift(1).rolling(n, min_periods=n).min()
            hit = (C > prior) if up else (C < prior)
            return f32(hit.where(prior.notna()))
        return fn

    def breakout_vol():                                              # 20-day breakout on 1.5x normal volume
        prior = H.shift(1).rolling(20, min_periods=20).max()
        vr = V / V.shift(1).rolling(20, min_periods=15).median()
        return f32(((C > prior) & (vr > 1.5)).where(prior.notna()))

    def to_support():                                                # % above the 60-day low
        return f32(C / L.rolling(60, min_periods=40).min() - 1)

    def to_resistance():                                             # % below the 60-day high
        return f32(H.rolling(60, min_periods=40).max() / C - 1)

    def atr14():
        tr = np.maximum(H - L, np.maximum((H - pc).abs(), (L - pc).abs()))
        return f32(tr.rolling(14).mean() / C)

    def hh_hl_10():                                                  # trend structure: higher highs + higher lows
        hh = (H > H.shift(1)).astype("float32"); hl = (L > L.shift(1)).astype("float32")
        return f32((hh + hl).rolling(10).sum().where(C.notna()) / 20)

    def up_streak():                                                 # consecutive higher closes (0 after a down day)
        up = (C > pc).astype("float32")
        cs = up.cumsum()
        return f32((cs - cs.where(up == 0).ffill().fillna(0)).where(C.notna()))

    return {
        "cdl_body": lambda: f32(body()), "cdl_upper": lambda: f32(upper()), "cdl_lower": lambda: f32(lower()),
        "cdl_close_loc": lambda: f32((C - L) / rng()),
        "cdl_doji": lambda: f32(((C - O).abs() <= 0.1 * (H - L)).where(rng().notna())),
        "cdl_hammer": hammer, "cdl_shooting_star": shooting_star,
        "cdl_bull_engulf": bull_engulf, "cdl_bear_engulf": bear_engulf,
        "cdl_morning_star": morning_star, "cdl_evening_star": evening_star,
        "cdl_3_soldiers": soldiers, "cdl_3_crows": crows,
        "cdl_bull_count_5": bull_count_5, "cdl_bear_count_5": bear_count_5,
        "cdl_gap": gap, "cdl_gap_held": gap_held, "cdl_inside": inside_bar, "cdl_outside": outside_bar, "cdl_nr7": nr7,
        "chart_breakout_20": breakout(20), "chart_breakout_55": breakout(55), "chart_breakdown_20": breakout(20, up=False),
        "chart_breakout_vol": breakout_vol, "chart_to_support": to_support, "chart_to_resistance": to_resistance,
        "chart_atr14": atr14, "chart_hh_hl_10": hh_hl_10, "chart_up_streak": up_streak,
    }
