# Phase 1 report - daily ranker (real NSE + BSE data)

Shares in study: 2,043 | avg tradable per day: 681 | test period: 2018-01-01 to 2026-11-25 | holding 10 shares, kept while in top 30

| strategy                                                      |   final_value_rs |   total_return_% |   CAGR_% |   Sharpe |   max_drawdown_% |
|:--------------------------------------------------------------|-----------------:|-----------------:|---------:|---------:|-----------------:|
| AI model - Price only (after costs)                           |           185446 |            270.9 |     15.9 |     1.05 |            -23.4 |
| AI model - Price + market mood (after costs)                  |           129846 |            159.7 |     11.3 |     0.81 |            -29.9 |
| AI model - Price + F&O (after costs)                          |           196299 |            292.6 |     16.6 |     1.08 |            -24.5 |
| AI model - Price + delivery (after costs)                     |           212589 |            325.2 |     17.7 |     1.16 |            -23.1 |
| AI model - Price + market mood + F&O (after costs)            |           191575 |            283.2 |     16.3 |     1.04 |            -20.7 |
| AI model - Price + market mood + F&O + delivery (after costs) |           219256 |            338.5 |     18.1 |     1.1  |            -24   |
| Random picks (avg of 20)                                      |            42322 |            -15.4 |     -1.9 |    -0.07 |            -49.2 |
| All tradable shares, equal weight (no costs)                  |           155329 |            210.7 |     13.6 |     0.73 |            -54.4 |
| Nifty 50 index                                                |           123629 |            147.3 |     10.7 |     0.68 |            -38.4 |

## Trading activity

- Price only: portfolio turned over 19.4x a year
- Price + market mood: portfolio turned over 19.3x a year
- Price + F&O: portfolio turned over 21.1x a year
- Price + delivery: portfolio turned over 19.4x a year
- Price + market mood + F&O: portfolio turned over 19.8x a year
- Price + market mood + F&O + delivery: portfolio turned over 19.3x a year

## How well scores matched reality on unseen years (IC; above 0.02 is useful)

|   unseen year |   Price only |   Price + market mood |   Price + F&O |   Price + delivery |   Price + market mood + F&O |   Price + market mood + F&O + delivery |
|--------------:|-------------:|----------------------:|--------------:|-------------------:|----------------------------:|---------------------------------------:|
|          2018 |       0.0747 |                0.0792 |        0.0733 |             0.0747 |                      0.0769 |                                 0.0769 |
|          2019 |       0.0497 |                0.0756 |        0.1241 |             0.0497 |                      0.0774 |                                 0.0774 |
|          2020 |       0.0911 |                0.0836 |        0.0887 |             0.0818 |                      0.0843 |                                 0.0786 |
|          2021 |       0.0721 |                0.057  |        0.0667 |             0.0841 |                      0.0677 |                                 0.0793 |
|          2022 |       0.0816 |                0.0872 |        0.0716 |             0.0864 |                      0.0865 |                                 0.0906 |
|          2023 |       0.0627 |                0.0594 |        0.0557 |             0.0594 |                      0.0647 |                                 0.065  |
|          2024 |       0.0034 |                0.0349 |        0.0041 |             0.0042 |                      0.0269 |                                 0.031  |
|          2025 |       0.0354 |                0.0226 |        0.0513 |             0.0266 |                      0.0368 |                                 0.0552 |
|          2026 |       0.0876 |                0.035  |        0.0834 |             0.0603 |                      0.025  |                                 0.0429 |

Average: Price only 0.0620, Price + market mood 0.0594, Price + F&O 0.0688, Price + delivery 0.0586, Price + market mood + F&O 0.0607, Price + market mood + F&O + delivery 0.0663

## Realistic account for the chosen model (Price + F&O)

Whole shares only (leftover stays as cash), 0.20% cost per buy/sell, 20% short-term capital gains tax each year on net profit (losses carried forward), no share above 25% of the account.

| strategy                          |   final_value_rs |   total_return_% |   CAGR_% |   Sharpe |   max_drawdown_% |   tax_paid_rs |   turnover_per_year |
|:----------------------------------|-----------------:|-----------------:|---------:|---------:|-----------------:|--------------:|--------------------:|
| Equal split                       |           302621 |            505.2 |     22.4 |     0.86 |            -55.5 |         62307 |                23.1 |
| More money in higher-scored picks |           283068 |            466.1 |     21.5 |     0.8  |            -66.2 |         65097 |                25.8 |
| More money in steadier shares     |           407051 |            714.1 |     26.6 |     1    |            -47.9 |         77432 |                23   |
| Score + steadiness combined       |           384736 |            669.5 |     25.8 |     0.93 |            -62.7 |         84332 |                25.5 |

Best way to split money (smoothest growth, by Sharpe): **More money in steadier shares**. Its trades: reports/phase1_real_trades.csv

Note: the Nifty and equal-weight rows above pay no tax because they never sell; a buy-and-hold investor pays tax only on selling.

## What the chosen model (Price + F&O) looks at most

|                  |   0 |
|:-----------------|----:|
| range_20         |  72 |
| near_high_250    |  71 |
| ret_1            |  64 |
| mkt_ret_20       |  63 |
| fo_nifty_pcr     |  57 |
| ret_120          |  56 |
| fo_nifty_oi_chg5 |  42 |
| vol_z_20         |  41 |
| ret_60           |  41 |
| ret_5_rank       |  37 |
| fo_nifty_pcr_z60 |  35 |
| vol_20_rank      |  33 |

## Verdict

PASSED: 'Price + F&O' beat random picks AND buying all tradable shares equally, after costs, on unseen years.

_Simulation only. Past paper results do not promise future profit._

Run time: 191.9 min