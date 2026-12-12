# Phase 1 report - daily ranker (real NSE + BSE data)

Shares in study: 2,043 | avg tradable per day: 681 | test period: 2018-01-01 to 2026-11-25 | holding 10 shares, kept while in top 30

| strategy                                                                         |   final_value_rs |   total_return_% |   CAGR_% |   Sharpe |   max_drawdown_% |
|:---------------------------------------------------------------------------------|-----------------:|-----------------:|---------:|---------:|-----------------:|
| AI model - Price only (after costs)                                              |           195595 |            291.2 |     16.6 |     1.09 |            -23.1 |
| AI model - Price + market mood + F&O + delivery (after costs)                    |           184500 |            269   |     15.8 |     0.98 |            -26.6 |
| AI model - Price + market mood + F&O + delivery + candles (after costs)          |           129619 |            159.2 |     11.3 |     0.71 |            -31.8 |
| AI model - Price + market mood + F&O + delivery + events (after costs)           |           184500 |            269   |     15.8 |     0.98 |            -26.6 |
| AI model - Price + market mood + F&O + delivery + candles + events (after costs) |           132228 |            164.5 |     11.5 |     0.72 |            -31.8 |
| Random picks (avg of 20)                                                         |            42322 |            -15.4 |     -1.9 |    -0.07 |            -49.2 |
| All tradable shares, equal weight (no costs)                                     |           155329 |            210.7 |     13.6 |     0.73 |            -54.4 |
| Nifty 50 index                                                                   |           123629 |            147.3 |     10.7 |     0.68 |            -38.4 |

## Trading activity

- Price only: portfolio turned over 19.5x a year
- Price + market mood + F&O + delivery: portfolio turned over 19.1x a year
- Price + market mood + F&O + delivery + candles: portfolio turned over 20.9x a year
- Price + market mood + F&O + delivery + events: portfolio turned over 19.1x a year
- Price + market mood + F&O + delivery + candles + events: portfolio turned over 21.0x a year

## How well scores matched reality on unseen years (IC; above 0.02 is useful)

|   unseen year |   Price only |   Price + market mood + F&O + delivery |   Price + market mood + F&O + delivery + candles |   Price + market mood + F&O + delivery + events |   Price + market mood + F&O + delivery + candles + events |
|--------------:|-------------:|---------------------------------------:|-------------------------------------------------:|------------------------------------------------:|----------------------------------------------------------:|
|          2018 |       0.0747 |                                 0.0769 |                                           0.0834 |                                          0.0769 |                                                    0.0834 |
|          2019 |       0.0497 |                                 0.0765 |                                           0.1239 |                                          0.0765 |                                                    0.1239 |
|          2020 |       0.0911 |                                 0.0775 |                                           0.0853 |                                          0.0775 |                                                    0.0853 |
|          2021 |       0.0721 |                                 0.0797 |                                           0.0873 |                                          0.0797 |                                                    0.0873 |
|          2022 |       0.0816 |                                 0.0887 |                                           0.0849 |                                          0.0887 |                                                    0.0849 |
|          2023 |       0.0627 |                                 0.0621 |                                           0.0672 |                                          0.0621 |                                                    0.0672 |
|          2024 |       0.0034 |                                 0.0398 |                                           0.0436 |                                          0.0398 |                                                    0.0436 |
|          2025 |       0.0354 |                                 0.0533 |                                           0.0739 |                                          0.0533 |                                                    0.0739 |
|          2026 |       0.0876 |                                 0.0344 |                                          -0.0156 |                                          0.0344 |                                                   -0.0053 |

Average: Price only 0.0620, Price + market mood + F&O + delivery 0.0654, Price + market mood + F&O + delivery + candles 0.0704, Price + market mood + F&O + delivery + events 0.0654, Price + market mood + F&O + delivery + candles + events 0.0716

## Realistic account for the chosen model (Price + market mood + F&O + delivery + candles + events)

Whole shares only (leftover stays as cash), 0.20% cost per buy/sell, 20% short-term capital gains tax each year on net profit (losses carried forward), no share above 25% of the account.

| strategy                          |   final_value_rs |   total_return_% |   CAGR_% |   Sharpe |   max_drawdown_% |   tax_paid_rs |   turnover_per_year |
|:----------------------------------|-----------------:|-----------------:|---------:|---------:|-----------------:|--------------:|--------------------:|
| Equal split                       |           236363 |            372.7 |     19.1 |     0.75 |            -57.5 |         45719 |                23.4 |
| More money in higher-scored picks |           262386 |            424.8 |     20.5 |     0.76 |            -65.6 |         44696 |                25.9 |
| More money in steadier shares     |           313642 |            527.3 |     22.9 |     0.89 |            -49.1 |         64757 |                23.5 |
| Score + steadiness combined       |           405363 |            710.7 |     26.5 |     0.94 |            -57.3 |         79034 |                25.8 |

Best way to split money (smoothest growth, by Sharpe): **Score + steadiness combined**. Its trades: reports/phase1_real_trades.csv

Note: the Nifty and equal-weight rows above pay no tax because they never sell; a buy-and-hold investor pays tax only on selling.

## What the chosen model (Price + market mood + F&O + delivery + candles + events) looks at most

|                     |   0 |
|:--------------------|----:|
| near_high_250       |  63 |
| cdl_close_loc       |  52 |
| chart_to_resistance |  46 |
| range_20            |  44 |
| ret_120             |  43 |
| ret_1               |  37 |
| mkt_crude_z60       |  33 |
| mkt_gold_z60        |  33 |
| ret_5_rank          |  32 |
| ret_5               |  30 |
| mkt_usdinr_ret20    |  29 |
| chart_atr14         |  29 |

## Verdict

NOT YET: 'Price + market mood + F&O + delivery + candles + events' did not beat buying all tradable shares equally after costs. It needs better data or lower trading before going live.

_Simulation only. Past paper results do not promise future profit._

Run time: 148.0 min