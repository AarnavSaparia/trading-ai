# Phase 3 report - intraday timing model

5-minute bars: 800 shares, 59 trading days. Trained on the first 35 days, tested on the last 24 days it never saw.

Accuracy on unseen days (IC, rank correlation of predicted vs actual rest-of-day return): **0.0051**

## Does timing beat trading at the close?

Saving per trade in basis points (100 bp = 1%), averaged over every share-day in the unseen days. Positive = better price than the close.

| | Unseen days | Check days (used to set the trigger) | Trades done before the close |
|---|---|---|---|
| Buy with timing model | **-9.65 bp** | +3.24 bp | 84% |
| Sell with timing model | **+2.01 bp** | +11.03 bp | 9% |
| (for reference) Buy at the open | -3.56 bp | | 100% |
| (for reference) Buy at the day's VWAP | -11.61 bp | | |

Our round-trip trading cost is 40 bp (0.2% each side), so even 5-10 bp per trade is a real saving.

## What the model looks at most

|              |   gain |
|:-------------|-------:|
| mkt_ret_open |    174 |
| tod          |     86 |
| prev_ret     |     61 |
| prev_range   |     60 |
| gap          |     53 |
| mkt_r3       |     49 |
| range_so_far |     31 |
| vol_frac     |     19 |
| ret_open     |     12 |
| rel_mkt      |     11 |
| r12          |      8 |
| dist_vwap    |      7 |
| pos_range    |      7 |
| r6           |      4 |
| r1           |      2 |
| r3           |      1 |

## Verdict

NOT YET: the saving on unseen days is too small or not consistent. Keep trading at the close and retrain as more 5-minute days are recorded.

_Only 59 days of 5-minute data so far; results get more reliable every week as Phase 2 keeps recording._

Run time: 2.1 min
