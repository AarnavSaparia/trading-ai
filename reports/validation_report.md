# Validation report - Price + F&O (real data)

Unseen period 2018-01-01 to 2026-11-25 (8.9 years). Same settings phase 1 chose, refit year by year; realistic account (whole shares, 0.2% cost per side, 20% STCG tax).

## Verdict: STRONG: the edge looks real and robust. (8/9 checks passed)

- PASS - Scores have real skill overall (weekly IC t-stat 2.2, need > 2)
- PASS - Skill still present in the last 3 years (avg IC 0.0607, need > 0.01)
- PASS - Beats a simple 12-month momentum rule (33.7% vs 16.9%, Sharpe 1.18 vs 0.69)
- PASS - Beats equal-weight in 99% of reshuffled histories (need 90%)
- PASS - Beats 100% of 60 random portfolios (need 95%)
- PASS - Probability skill is real after allowing for 24 tries: 94% (need 90%)
- PASS - Survives 0.5% costs (24.3% CAGR)
- FAIL - Survives placing orders a day late (15.0% vs 33.7%) - the plan trades at the close of the day after the signal
- PASS - Data includes shares that later stopped trading (331 of 2865); if not, results are flattered (survivorship bias)

## Model vs simple rules and indices (same period)

| strategy                                         |   final_value_rs |   total_return_% |   CAGR_% |   Sharpe |   max_drawdown_% |   turnover_x_per_year |   tax_paid_rs |
|:-------------------------------------------------|-----------------:|-----------------:|---------:|---------:|-----------------:|----------------------:|--------------:|
| AI model (Score + steadiness combined)           |           661570 |           1223.1 |     33.7 |     1.18 |            -54.5 |                  23.2 |        105537 |
| Simple rule: 12-month momentum (skip last month) |           200596 |            301.2 |     16.9 |     0.69 |            -59.8 |                   8.4 |         60587 |
| Simple rule: 6-month momentum                    |           206625 |            313.2 |     17.3 |     0.7  |            -53.8 |                  11.3 |         35826 |
| Simple rule: near 52-week high                   |            49551 |             -0.9 |     -0.1 |     0.08 |            -44.2 |                  30.6 |          5434 |
| Simple rule: low volatility                      |            50240 |              0.5 |      0.1 |     0.06 |            -38.2 |                   0.9 |             0 |
| All tradable shares, equal weight (no costs/tax) |           130348 |            160.7 |     11.4 |     0.64 |            -57.8 |                 nan   |           nan |
| Nifty 50 index (no costs/tax)                    |           123629 |            147.3 |     10.7 |     0.68 |            -38.4 |                 nan   |           nan |
| Nifty 500 (no costs/tax)                         |           127328 |            154.7 |     11.1 |     0.71 |            -38.3 |                 nan   |           nan |

Simple rules use the same simulator, costs and tax as the AI model. Index rows pay no costs or tax.

## Skill by year (IC = how well scores matched next-week winners; 0.02+ is useful)

|   date |   mean |   count |   t_stat |   share_of_weeks_positive_% |
|-------:|-------:|--------:|---------:|----------------------------:|
|   2018 | 0.0815 |      78 |   2.1206 |                     40.9091 |
|   2019 | 0.0474 |     116 |  -0.4053 |                     33.3333 |
|   2020 | 0.0921 |     133 |   3.6366 |                     62.069  |
|   2021 | 0.0668 |      67 |   2.0606 |                     62.5    |
|   2022 | 0.0803 |      88 |   3.5391 |                     83.3333 |
|   2023 | 0.0569 |      62 |   5.8096 |                     91.6667 |
|   2024 | 0.0191 |      51 |   1.0564 |                     22.5806 |
|   2025 | 0.0725 |     142 |   0.1428 |                     63.6364 |
|   2026 | 0.0907 |     127 |   1.0216 |                     61.5385 |

## Calendar-year returns %

|   year |   AI model (Score + steadiness combined) |   Simple rule: 12-month momentum (skip last month) |   All tradable shares, equal weight (no costs/tax) |   Nifty 50 index |
|-------:|-----------------------------------------:|---------------------------------------------------:|---------------------------------------------------:|-----------------:|
|   2018 |                                    -25.4 |                                               35   |                                              -23.9 |              4   |
|   2019 |                                    -21   |                                              -19.2 |                                              -10.1 |             12   |
|   2020 |                                     86.5 |                                               80.9 |                                               23.4 |             14.8 |
|   2021 |                                    142.9 |                                               71.7 |                                               62.4 |             23.8 |
|   2022 |                                     29.5 |                                              -19.5 |                                                3.4 |              2.7 |
|   2023 |                                     83.4 |                                               67.9 |                                               40.4 |             19.4 |
|   2024 |                                     19.7 |                                               99.9 |                                               37.1 |              8.8 |
|   2025 |                                     60.4 |                                              -34.2 |                                              -11.6 |             10.1 |
|   2026 |                                     54   |                                              -16.5 |                                                0.9 |             -1.3 |

AI model ahead of equal-weight over rolling 1-year windows 72% of the time; latest 1-year gap +37.6%.

## Robustness

| strategy                                              |   final_value_rs |   total_return_% |   CAGR_% |   Sharpe |   max_drawdown_% |
|:------------------------------------------------------|-----------------:|-----------------:|---------:|---------:|-----------------:|
| Cost 0.1% per buy/sell (base 0.2%)                    |           837046 |           1574.1 |     37.3 |     1.28 |            -51.7 |
| Cost 0.3% per buy/sell (base 0.2%)                    |           558335 |           1016.7 |     31.2 |     1.11 |            -55.5 |
| Cost 0.5% per buy/sell (base 0.2%)                    |           345557 |            591.1 |     24.3 |     0.92 |            -61.3 |
| Orders placed one day late (2 days after the signal)  |           172916 |            245.8 |     15   |     0.64 |            -55.4 |
| Orders placed two days late (3 days after the signal) |           120733 |            141.5 |     10.4 |     0.49 |            -62.8 |
| Hold 5 shares instead of 10                           |           560655 |           1021.3 |     31.2 |     1    |            -51.3 |
| Hold 20 shares instead of 10                          |           384835 |            669.7 |     25.8 |     1.08 |            -48.7 |
| Rs 5 lakh account instead of Rs 50,000                |          7088359 |           1317.7 |     34.7 |     1.19 |            -55.2 |

## Luck tests

- Random portfolios (same rules, random picks): model beat 100% of 60; random median CAGR -1.2%, best 7.9%
- Extra return over equal-weight: 19.5%/yr, information ratio 0.94, t-stat 2.8
- Block bootstrap: model ahead of equal-weight in 99% and of 12-month momentum in 86% of reshuffled histories
- Sharpe 1.18; Sharpe a no-skill strategy could reach by luck after 24 tries 0.65; deflated probability 94%
- Beta to Nifty 50 0.78; alpha after beta 23.0%/yr

## Survivorship check

Shares in the data that stopped trading before the end: 331 of 2,865. By year they stopped:

|      |   shares |
|-----:|---------:|
| 2013 |        6 |
| 2014 |       10 |
| 2015 |       21 |
| 2016 |       14 |
| 2017 |       28 |
| 2018 |       20 |
| 2019 |       34 |
| 2020 |       33 |
| 2021 |       36 |
| 2022 |       24 |
| 2023 |       44 |
| 2024 |       23 |
| 2025 |       26 |
| 2026 |       12 |

Prices were rebuilt from NSE's daily files, so companies that were later delisted or suspended are included (no survivorship bias for NSE shares).

## Can orders be filled? (order size vs the share's typical daily traded value)

|   account_rs |   order_per_share_rs |   median_%_of_day_traded_value |   worst_5%_of_orders_% |
|-------------:|---------------------:|-------------------------------:|-----------------------:|
|    50000     |                 5000 |                          0.016 |                  0.046 |
|   500000     |                50000 |                          0.157 |                  0.459 |
|        5e+06 |               500000 |                          1.572 |                  4.593 |

_Simulation only. Past paper results do not promise future profit._

Run time 16.9 min