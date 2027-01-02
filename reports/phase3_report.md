# Phase 3 report - intraday timing model

5-minute bars: 902 shares, 73 trading days. Trained on the first 43 days, tested on the last 30 days it never saw.

Accuracy on unseen days (IC, rank correlation of predicted vs actual rest-of-day return): **0.0208**

## Does timing beat trading at the close?

Saving per trade in basis points (100 bp = 1%), averaged over every share-day in the unseen days. Positive = better price than the close.

Market-adjusted = the share's own timing gain after removing what the whole market did at that moment (with only a few weeks of test days, the market's direction can swamp the raw number).

| | Unseen days (raw) | Unseen days (market-adjusted) | Check days (market-adjusted) | Trades done before the close |
|---|---|---|---|---|
| Buy with timing model | -0.07 bp | **-0.02 bp** | +0.32 bp | 1% |
| Sell with timing model | +3.04 bp | **+2.01 bp** | +4.21 bp | 25% |
| (for reference) Buy at the open | -17.81 bp | | | 100% |
| (for reference) Buy at the day's VWAP | -8.89 bp | | | |

Our round-trip trading cost is 40 bp (0.2% each side), so even 5-10 bp per trade is a real saving.

## What the model looks at most

|              |   gain |
|:-------------|-------:|
| prev_ret     |     60 |
| gap          |     55 |
| prev_range   |     53 |
| range_so_far |     35 |
| mkt_ret_open |     21 |
| vol_frac     |     16 |
| rel_mkt      |     14 |
| ret_open     |     13 |
| tod          |     13 |
| pos_range    |      8 |
| dist_vwap    |      6 |
| r12          |      3 |
| r1           |      1 |
| r6           |      1 |
| r3           |      1 |
| mkt_r3       |      1 |

## Verdict

NOT YET: the saving on unseen days is too small or not consistent. Keep trading at the close and retrain as more 5-minute days are recorded.

_Only 73 days of 5-minute data so far; results get more reliable every week as Phase 2 keeps recording._

Run time: 1.7 min
