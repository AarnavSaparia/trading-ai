# Phase 3 report - intraday timing model

5-minute bars: 865 shares, 64 trading days. Trained on the first 38 days, tested on the last 26 days it never saw.

Accuracy on unseen days (IC, rank correlation of predicted vs actual rest-of-day return): **0.0130**

## Does timing beat trading at the close?

Saving per trade in basis points (100 bp = 1%), averaged over every share-day in the unseen days. Positive = better price than the close.

Market-adjusted = the share's own timing gain after removing what the whole market did at that moment (with only a few weeks of test days, the market's direction can swamp the raw number).

| | Unseen days (raw) | Unseen days (market-adjusted) | Check days (market-adjusted) | Trades done before the close |
|---|---|---|---|---|
| Buy with timing model | +0.10 bp | **+0.13 bp** | -0.28 bp | 0% |
| Sell with timing model | +2.92 bp | **+1.26 bp** | +5.09 bp | 19% |
| (for reference) Buy at the open | -11.17 bp | | | 100% |
| (for reference) Buy at the day's VWAP | -12.89 bp | | | |

Our round-trip trading cost is 40 bp (0.2% each side), so even 5-10 bp per trade is a real saving.

## What the model looks at most

|              |   gain |
|:-------------|-------:|
| prev_ret     |     58 |
| gap          |     54 |
| prev_range   |     51 |
| range_so_far |     32 |
| mkt_ret_open |     22 |
| vol_frac     |     16 |
| ret_open     |     13 |
| rel_mkt      |     13 |
| tod          |     12 |
| pos_range    |      6 |
| dist_vwap    |      4 |
| r12          |      2 |
| r1           |      1 |
| r3           |      1 |
| r6           |      1 |
| mkt_r3       |      0 |

## Verdict

NOT YET: the saving on unseen days is too small or not consistent. Keep trading at the close and retrain as more 5-minute days are recorded.

_Only 64 days of 5-minute data so far; results get more reliable every week as Phase 2 keeps recording._

Run time: 1.2 min
