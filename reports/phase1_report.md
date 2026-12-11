# Phase 1 report - daily ranker (real NSE + BSE data)

Shares in study: 2,039 | avg tradable per day: 680 | test period: 2018-01-01 to 2026-11-25 | holding 10 shares, kept while in top 30

| strategy                                     |   final_value_rs |   total_return_% |   CAGR_% |   Sharpe |   max_drawdown_% |
|:---------------------------------------------|-----------------:|-----------------:|---------:|---------:|-----------------:|
| AI model - Price only (after costs)          |           134503 |            169   |     11.8 |     0.8  |            -31.6 |
| AI model - Price + market mood (after costs) |           186689 |            273.4 |     16   |     0.98 |            -29.9 |
| Random picks (avg of 20)                     |            37626 |            -24.7 |     -3.1 |    -0.18 |            -51.3 |
| All tradable shares, equal weight (no costs) |           156236 |            212.5 |     13.7 |     0.74 |            -54.6 |
| Nifty 50 index                               |           123629 |            147.3 |     10.7 |     0.68 |            -38.4 |

## Trading activity

- Price only: portfolio turned over 18.4x a year
- Price + market mood: portfolio turned over 18.5x a year

## How well scores matched reality on unseen years (IC; above 0.02 is useful)

|   unseen year |   Price only |   Price + market mood |
|--------------:|-------------:|----------------------:|
|          2018 |       0.075  |                0.0768 |
|          2019 |       0.0698 |                0.0692 |
|          2020 |       0.0807 |                0.0684 |
|          2021 |       0.0654 |                0.0551 |
|          2022 |       0.0805 |                0.0828 |
|          2023 |       0.0581 |                0.0562 |
|          2024 |      -0.0007 |                0.0312 |
|          2025 |       0.0659 |                0.0591 |
|          2026 |       0.0094 |                0.0223 |

Average: Price only 0.0560, Price + market mood 0.0579

## What the chosen model (Price + market mood) looks at most

|                  |   0 |
|:-----------------|----:|
| near_high_250    |  43 |
| range_20         |  40 |
| ret_1            |  33 |
| ret_120          |  31 |
| mkt_gold_z60     |  26 |
| vol_20_rank      |  24 |
| log_value        |  23 |
| mkt_crude_z60    |  23 |
| ret_60           |  23 |
| vol_z_20         |  22 |
| mkt_usdinr_z60   |  20 |
| mkt_usdinr_ret20 |  20 |

## Verdict

PASSED: 'Price + market mood' beat random picks AND buying all tradable shares equally, after costs, on unseen years.

_Simulation only. Past paper results do not promise future profit._

Run time: 69.6 min