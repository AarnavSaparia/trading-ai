# Phase 1 report - daily ranker (real NSE + BSE data)

Shares in study: 253 | avg tradable per day: 79 | test period: 2018-01-01 to 2026-12-11

| strategy                          |   final_value_rs |   total_return_% |   CAGR_% |   Sharpe |   max_drawdown_% |
|:----------------------------------|-----------------:|-----------------:|---------:|---------:|-----------------:|
| AI model (after costs)            |           176814 |            253.6 |     15.2 |     0.69 |            -56.7 |
| Random picks (avg of 20)          |            37960 |            -24.1 |     -3   |    -0.05 |            -64.8 |
| All tradable shares, equal weight |           187622 |            275.2 |     15.9 |     0.85 |            -49   |
| Nifty 50 index                    |           123151 |            146.3 |     10.6 |     0.7  |            -38.4 |

Average yearly turnover: 61.1x the portfolio

## Year by year (IC = how well scores matched reality; above 0.02 is useful)

|   test_year |   settings_tried |   validation_IC |   test_IC |
|------------:|-----------------:|----------------:|----------:|
|        2018 |               12 |          0.0246 |    0.0819 |
|        2019 |               12 |          0.0713 |    0.0568 |
|        2020 |               12 |          0.0573 |    0.0481 |
|        2021 |               12 |          0.0566 |    0.0531 |
|        2022 |               12 |          0.0514 |    0.0436 |
|        2023 |               12 |          0.0477 |    0.0428 |
|        2024 |               12 |          0.0505 |    0.0428 |
|        2025 |               12 |          0.0509 |    0.0339 |
|        2026 |               12 |          0.0265 |    0.0606 |

## What the model looks at most

|                |   0 |
|:---------------|----:|
| vol_60         |  32 |
| near_high_250  |  27 |
| ret_60         |  26 |
| ret_1          |  26 |
| dist_ma50      |  25 |
| ret_60_rank    |  24 |
| log_value_rank |  23 |
| ret_5_rank     |  22 |
| log_value      |  21 |
| dist_ma200     |  20 |

## Verdict

PASSED: the model beat random picks and the Nifty after costs on unseen years. Go to phase 2 (intraday data), but keep testing.

_Simulation only. Past paper results do not promise future profit._

Run time: 6.3 min