# Validation report - Price + F&O (real data)

Unseen period 2018-01-01 to 2026-11-25 (8.9 years). Same settings phase 1 chose, refit year by year; realistic account (whole shares, 0.2% cost per side, 20% STCG tax).

## Verdict: MIXED: some real signal, but not proven enough for real money yet. (5/9 checks passed)

- PASS - Scores have real skill overall (weekly IC t-stat 2.8, need > 2)
- PASS - Skill still present in the last 3 years (avg IC 0.0401, need > 0.01)
- FAIL - Beats a simple 12-month momentum rule (24.8% vs 28.8%, Sharpe 0.95 vs 1.08)
- PASS - Beats equal-weight in 94% of reshuffled histories (need 90%)
- PASS - Beats 100% of 60 random portfolios (need 95%)
- FAIL - Probability skill is real after allowing for 24 tries: 81% (need 90%)
- PASS - Survives 0.5% costs (16.2% CAGR)
- FAIL - Survives trading a day late (3.0% vs 24.8%)
- FAIL - Data includes shares that later stopped trading (0 of 2043); if not, results are flattered (survivorship bias)

## Model vs simple rules and indices (same period)

| strategy                                         |   final_value_rs |   total_return_% |   CAGR_% |   Sharpe |   max_drawdown_% |   turnover_x_per_year |   tax_paid_rs |
|:-------------------------------------------------|-----------------:|-----------------:|---------:|---------:|-----------------:|----------------------:|--------------:|
| AI model (More money in steadier shares)         |           360188 |            620.4 |     24.8 |     0.95 |            -45.4 |                  23.2 |         71590 |
| Simple rule: 12-month momentum (skip last month) |           476338 |            852.7 |     28.8 |     1.08 |            -56.3 |                   6.9 |         80100 |
| Simple rule: 6-month momentum                    |           249015 |            398   |     19.8 |     0.8  |            -49.7 |                   9.9 |         36881 |
| Simple rule: near 52-week high                   |            93163 |             86.3 |      7.2 |     0.43 |            -52.5 |                  35.4 |         20241 |
| Simple rule: low volatility                      |            99630 |             99.3 |      8.1 |     0.53 |            -37.2 |                   1.2 |          9381 |
| All tradable shares, equal weight (no costs/tax) |           155329 |            210.7 |     13.6 |     0.73 |            -54.4 |                 nan   |           nan |
| Nifty 50 index (no costs/tax)                    |           123629 |            147.3 |     10.7 |     0.68 |            -38.4 |                 nan   |           nan |
| Nifty 500 (no costs/tax)                         |           127328 |            154.7 |     11.1 |     0.71 |            -38.3 |                 nan   |           nan |

Simple rules use the same simulator, costs and tax as the AI model. Index rows pay no costs or tax.

## Skill by year (IC = how well scores matched next-week winners; 0.02+ is useful)

|   date |   mean |   count |   t_stat |   share_of_weeks_positive_% |
|-------:|-------:|--------:|---------:|----------------------------:|
|   2018 | 0.0733 |      78 |   2.0333 |                     40.9091 |
|   2019 | 0.1241 |     103 |   1.5145 |                     41.1765 |
|   2020 | 0.0861 |     135 |   3.4098 |                     67.8571 |
|   2021 | 0.0665 |      67 |   3.745  |                     76.4706 |
|   2022 | 0.0716 |      88 |   2.0307 |                     76.4706 |
|   2023 | 0.0557 |      62 |   1.6325 |                     69.2308 |
|   2024 | 0.0056 |      51 |   0.2642 |                     22.5806 |
|   2025 | 0.0374 |     160 |   1.0538 |                     70.2703 |
|   2026 | 0.0773 |     134 |   0.2279 |                     62.963  |

## Calendar-year returns %

|   year |   AI model (More money in steadier shares) |   Simple rule: 12-month momentum (skip last month) |   All tradable shares, equal weight (no costs/tax) |   Nifty 50 index |
|-------:|-------------------------------------------:|---------------------------------------------------:|---------------------------------------------------:|-----------------:|
|   2018 |                                      -20.7 |                                               -4.7 |                                              -21.7 |              4   |
|   2019 |                                       -2.9 |                                               -9.4 |                                               -3.1 |             12   |
|   2020 |                                       81.9 |                                              116.1 |                                               24.6 |             14.8 |
|   2021 |                                      104.9 |                                              100.2 |                                               66.2 |             23.8 |
|   2022 |                                       17.2 |                                               -7   |                                                5.4 |              2.7 |
|   2023 |                                       68   |                                               60.6 |                                               44   |             19.4 |
|   2024 |                                       23.8 |                                              109.7 |                                               39.7 |              8.8 |
|   2025 |                                        6.5 |                                              -20.6 |                                              -14.1 |             10.1 |
|   2026 |                                       22.9 |                                               30.5 |                                                1.9 |             -1.3 |

AI model ahead of equal-weight over rolling 1-year windows 71% of the time; latest 1-year gap +26.4%.

## Robustness

| strategy                               |   final_value_rs |   total_return_% |   CAGR_% |   Sharpe |   max_drawdown_% |
|:---------------------------------------|-----------------:|-----------------:|---------:|---------:|-----------------:|
| Cost 0.1% per buy/sell (base 0.2%)     |           426093 |            752.2 |     27.2 |     1.02 |            -43.4 |
| Cost 0.3% per buy/sell (base 0.2%)     |           287325 |            474.7 |     21.7 |     0.86 |            -46.8 |
| Cost 0.5% per buy/sell (base 0.2%)     |           190622 |            281.2 |     16.2 |     0.68 |            -52.1 |
| Trade one day later (next-day close)   |            64935 |             29.9 |      3   |     0.24 |            -51.5 |
| Trade two days later                   |            75184 |             50.4 |      4.7 |     0.3  |            -56.7 |
| Hold 5 shares instead of 10            |           172582 |            245.2 |     14.9 |     0.59 |            -66.7 |
| Hold 20 shares instead of 10           |           260129 |            420.3 |     20.4 |     0.91 |            -31.7 |
| Rs 5 lakh account instead of Rs 50,000 |          3543167 |            608.6 |     24.6 |     0.93 |            -45.6 |

## Luck tests

- Random portfolios (same rules, random picks): model beat 100% of 60; random median CAGR 0.1%, best 6.9%
- Extra return over equal-weight: 10.8%/yr, information ratio 0.58, t-stat 1.7
- Block bootstrap: model ahead of equal-weight in 94% and of 12-month momentum in 39% of reshuffled histories
- Sharpe 0.95; Sharpe a no-skill strategy could reach by luck after 24 tries 0.65; deflated probability 81%
- Beta to Nifty 50 0.86; alpha after beta 15.4%/yr

## Survivorship check

Shares in the data that stopped trading before the end: 0 of 2,043. By year they stopped:

(none)

The share list is built from today's NSE/BSE lists. Companies that were delisted earlier are missing, so past results look better than reality (they skip the losers that later vanished).

## Can orders be filled? (order size vs the share's typical daily traded value)

|   account_rs |   order_per_share_rs |   median_%_of_day_traded_value |   worst_5%_of_orders_% |
|-------------:|---------------------:|-------------------------------:|-----------------------:|
|    50000     |                 5000 |                          0.015 |                  0.044 |
|   500000     |                50000 |                          0.151 |                  0.444 |
|        5e+06 |               500000 |                          1.51  |                  4.437 |

_Simulation only. Past paper results do not promise future profit._

Run time 10.6 min