# Phase 3 report - intraday timing model

5-minute bars: 887 shares, 68 trading days. Trained on the first 40 days, tested on the last 28 days it never saw.

Accuracy on unseen days (IC, rank correlation of predicted vs actual rest-of-day return): **0.0178**

## Does timing beat trading at the close?

Saving per trade in basis points (100 bp = 1%), averaged over every share-day in the unseen days. Positive = better price than the close.

Market-adjusted = the share's own timing gain after removing what the whole market did at that moment (with only a few weeks of test days, the market's direction can swamp the raw number).

| | Unseen days (raw) | Unseen days (market-adjusted) | Check days (market-adjusted) | Trades done before the close |
|---|---|---|---|---|
| Buy with timing model | -2.89 bp | **+0.69 bp** | +0.38 bp | 50% |
| Sell with timing model | +5.57 bp | **+2.62 bp** | +3.96 bp | 38% |
| (for reference) Buy at the open | -19.91 bp | | | 100% |
| (for reference) Buy at the day's VWAP | -11.85 bp | | | |

Our round-trip trading cost is 40 bp (0.2% each side), so even 5-10 bp per trade is a real saving.

## What the model looks at most

|              |   gain |
|:-------------|-------:|
| prev_ret     |     57 |
| gap          |     55 |
| prev_range   |     53 |
| range_so_far |     32 |
| mkt_ret_open |     21 |
| vol_frac     |     16 |
| ret_open     |     13 |
| rel_mkt      |     13 |
| tod          |     13 |
| pos_range    |      6 |
| dist_vwap    |      5 |
| r12          |      2 |
| r1           |      1 |
| r3           |      1 |
| r6           |      1 |
| mkt_r3       |      0 |

## Verdict

NOT YET: the saving on unseen days is too small or not consistent. Keep trading at the close and retrain as more 5-minute days are recorded.

_Only 68 days of 5-minute data so far; results get more reliable every week as Phase 2 keeps recording._

Run time: 0.9 min
