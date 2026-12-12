# Phase 3 report - intraday timing model

5-minute bars: 800 shares, 59 trading days. Trained on the first 35 days, tested on the last 24 days it never saw.

Accuracy on unseen days (IC, rank correlation of predicted vs actual rest-of-day return): **0.0138**

## Does timing beat trading at the close?

Saving per trade in basis points (100 bp = 1%), averaged over every share-day in the unseen days. Positive = better price than the close.

Market-adjusted = the share's own timing gain after removing what the whole market did at that moment (with only a few weeks of test days, the market's direction can swamp the raw number).

| | Unseen days (raw) | Unseen days (market-adjusted) | Check days (market-adjusted) | Trades done before the close |
|---|---|---|---|---|
| Buy with timing model | -2.51 bp | **+0.82 bp** | +2.23 bp | 48% |
| Sell with timing model | +2.64 bp | **+1.79 bp** | +6.70 bp | 17% |
| (for reference) Buy at the open | -3.56 bp | | | 100% |
| (for reference) Buy at the day's VWAP | -11.61 bp | | | |

Our round-trip trading cost is 40 bp (0.2% each side), so even 5-10 bp per trade is a real saving.

## What the model looks at most

|              |   gain |
|:-------------|-------:|
| prev_ret     |     58 |
| prev_range   |     52 |
| gap          |     49 |
| range_so_far |     31 |
| mkt_ret_open |     21 |
| rel_mkt      |     14 |
| vol_frac     |     14 |
| ret_open     |     13 |
| tod          |     11 |
| pos_range    |      7 |
| dist_vwap    |      5 |
| r12          |      2 |
| r1           |      1 |
| r3           |      1 |
| r6           |      0 |
| mkt_r3       |      0 |

## Verdict

NOT YET: the saving on unseen days is too small or not consistent. Keep trading at the close and retrain as more 5-minute days are recorded.

_Only 59 days of 5-minute data so far; results get more reliable every week as Phase 2 keeps recording._

Run time: 1.5 min
