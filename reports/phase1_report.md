# Phase 1 report - daily ranker (real NSE + BSE data)

Shares in study: 253 | avg tradable per day: 79 | test period: 2018-01-01 to 2026-12-11 | holding 10 shares, kept while in top 30

| strategy                                     |   final_value_rs |   total_return_% |   CAGR_% |   Sharpe |   max_drawdown_% |
|:---------------------------------------------|-----------------:|-----------------:|---------:|---------:|-----------------:|
| AI model - Price only (after costs)          |           348159 |            596.3 |     24.2 |     1.01 |            -42.6 |
| AI model - Price + market mood (after costs) |           152647 |            205.3 |     13.3 |     0.62 |            -59.9 |
| Random picks (avg of 20)                     |            56345 |             12.7 |      1.3 |     0.17 |            -59   |
| All tradable shares, equal weight (no costs) |           187622 |            275.2 |     15.9 |     0.85 |            -49   |
| Nifty 50 index                               |           123151 |            146.3 |     10.6 |     0.7  |            -38.4 |

## Trading activity

- Price only: portfolio turned over 34.3x a year
- Price + market mood: portfolio turned over 33.0x a year

## How well scores matched reality on unseen years (IC; above 0.02 is useful)

|   unseen year |   Price only |   Price + market mood |
|--------------:|-------------:|----------------------:|
|          2018 |       0.0819 |                0.0296 |
|          2019 |       0.0611 |                0.0306 |
|          2020 |       0.0481 |                0.0501 |
|          2021 |       0.0531 |                0.0453 |
|          2022 |       0.0424 |                0.047  |
|          2023 |       0.0455 |                0.0437 |
|          2024 |       0.0465 |                0.0492 |
|          2025 |       0.0316 |                0.0267 |
|          2026 |       0.0523 |                0.0387 |

Average: Price only 0.0514, Price + market mood 0.0401

## What the chosen model (Price only) looks at most

|                |   0 |
|:---------------|----:|
| vol_60         |  15 |
| log_value_rank |  15 |
| dist_ma200     |  14 |
| ret_60_rank    |  14 |
| log_value      |  13 |
| dist_ma50      |  12 |
| near_high_250  |  12 |
| ret_60         |  12 |
| vol_20         |  12 |
| range_20       |  12 |
| ret_120        |  12 |
| ret_1          |  11 |

## Verdict

PASSED: 'Price only' beat random picks AND buying all tradable shares equally, after costs, on unseen years.

_Simulation only. Past paper results do not promise future profit._

Run time: 12.8 min