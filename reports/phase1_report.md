# Phase 1 report - daily ranker (real NSE + BSE data)

Shares in study: 2,040 | avg tradable per day: 680 | test period: 2018-01-01 to 2026-11-25 | holding 10 shares, kept while in top 30

| strategy                                           |   final_value_rs |   total_return_% |   CAGR_% |   Sharpe |   max_drawdown_% |
|:---------------------------------------------------|-----------------:|-----------------:|---------:|---------:|-----------------:|
| AI model - Price only (after costs)                |           111593 |            123.2 |      9.4 |     0.65 |            -38.2 |
| AI model - Price + market mood (after costs)       |           159399 |            218.8 |     13.9 |     0.9  |            -27.6 |
| AI model - Price + F&O (after costs)               |           112193 |            124.4 |      9.5 |     0.66 |            -32.3 |
| AI model - Price + market mood + F&O (after costs) |           179127 |            258.3 |     15.4 |     0.96 |            -26.7 |
| Random picks (avg of 20)                           |            40522 |            -19   |     -2.3 |    -0.12 |            -49   |
| All tradable shares, equal weight (no costs)       |           156232 |            212.5 |     13.7 |     0.74 |            -54.6 |
| Nifty 50 index                                     |           123629 |            147.3 |     10.7 |     0.68 |            -38.4 |

## Trading activity

- Price only: portfolio turned over 19.7x a year
- Price + market mood: portfolio turned over 18.3x a year
- Price + F&O: portfolio turned over 19.4x a year
- Price + market mood + F&O: portfolio turned over 18.7x a year

## How well scores matched reality on unseen years (IC; above 0.02 is useful)

|   unseen year |   Price only |   Price + market mood |   Price + F&O |   Price + market mood + F&O |
|--------------:|-------------:|----------------------:|--------------:|----------------------------:|
|          2018 |       0.0752 |                0.0823 |        0.0674 |                      0.0784 |
|          2019 |       0.0672 |                0.0612 |        0.0512 |                      0.0793 |
|          2020 |       0.0918 |                0.0667 |        0.0781 |                      0.0651 |
|          2021 |       0.0656 |                0.052  |        0.0627 |                      0.066  |
|          2022 |       0.0822 |                0.0864 |        0.0673 |                      0.0803 |
|          2023 |       0.0617 |                0.0541 |        0.0504 |                      0.0599 |
|          2024 |       0.0039 |                0.0532 |        0.0031 |                      0.0321 |
|          2025 |       0.0638 |                0.0547 |        0.0648 |                      0.0461 |
|          2026 |      -0.0202 |               -0.0248 |        0.0051 |                     -0.0124 |

Average: Price only 0.0546, Price + market mood 0.0540, Price + F&O 0.0500, Price + market mood + F&O 0.0550

## What the chosen model (Price + market mood + F&O) looks at most

|                |   0 |
|:---------------|----:|
| range_20       | 177 |
| near_high_250  | 172 |
| ret_1          | 138 |
| ret_120        | 129 |
| vol_z_20       |  95 |
| mkt_gold_z60   |  92 |
| ret_60         |  84 |
| ret_5_rank     |  84 |
| mkt_usdinr_z60 |  81 |
| vol_20_rank    |  80 |
| mkt_crude_z60  |  80 |
| breadth_up_10  |  79 |

## Verdict

PASSED: 'Price + market mood + F&O' beat random picks AND buying all tradable shares equally, after costs, on unseen years.

_Simulation only. Past paper results do not promise future profit._

Run time: 192.0 min