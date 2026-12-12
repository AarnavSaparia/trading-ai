# Phase 1 report - daily ranker (real NSE + BSE data)

Shares in study: 2,865 | avg tradable per day: 774 | test period: 2018-01-01 to 2026-11-25 | holding 10 shares, kept while in top 30

| strategy                                                                                    |   final_value_rs |   total_return_% |   CAGR_% |   Sharpe |   max_drawdown_% |
|:--------------------------------------------------------------------------------------------|-----------------:|-----------------:|---------:|---------:|-----------------:|
| AI model - Price + F&O (after costs)                                                        |           228982 |            358   |     18.6 |     1.23 |            -28   |
| AI model - Price + market mood + F&O + delivery (after costs)                               |           179477 |            259   |     15.4 |     1.04 |            -20.7 |
| AI model - Price + market mood + F&O + delivery + candles (after costs)                     |           140672 |            181.3 |     12.3 |     0.83 |            -25.8 |
| AI model - Price + market mood + F&O + delivery + alpha158 (after costs)                    |           121599 |            143.2 |     10.5 |     0.73 |            -28.8 |
| AI model - Price + market mood + F&O + delivery + events (after costs)                      |           165665 |            231.3 |     14.4 |     0.99 |            -28.2 |
| AI model - Price + market mood + F&O + delivery + candles + alpha158 + events (after costs) |           203064 |            306.1 |     17.1 |     1.09 |            -26.3 |
| Random picks (avg of 20)                                                                    |            49003 |             -2   |     -0.2 |     0.04 |            -35.5 |
| All tradable shares, equal weight (no costs)                                                |           130348 |            160.7 |     11.4 |     0.64 |            -57.8 |
| Nifty 50 index                                                                              |           123629 |            147.3 |     10.7 |     0.68 |            -38.4 |

## Trading activity

- Price + F&O: portfolio turned over 20.3x a year
- Price + market mood + F&O + delivery: portfolio turned over 19.8x a year
- Price + market mood + F&O + delivery + candles: portfolio turned over 21.4x a year
- Price + market mood + F&O + delivery + alpha158: portfolio turned over 22.5x a year
- Price + market mood + F&O + delivery + events: portfolio turned over 20.0x a year
- Price + market mood + F&O + delivery + candles + alpha158 + events: portfolio turned over 21.8x a year

## How well scores matched reality on unseen years (IC; above 0.02 is useful)

|   unseen year |   Price + F&O |   Price + market mood + F&O + delivery |   Price + market mood + F&O + delivery + candles |   Price + market mood + F&O + delivery + alpha158 |   Price + market mood + F&O + delivery + events |   Price + market mood + F&O + delivery + candles + alpha158 + events |
|--------------:|--------------:|---------------------------------------:|-------------------------------------------------:|--------------------------------------------------:|------------------------------------------------:|---------------------------------------------------------------------:|
|          2018 |        0.0815 |                                 0.0838 |                                           0.0888 |                                            0.0873 |                                          0.091  |                                                               0.0924 |
|          2019 |        0.0474 |                                 0.0122 |                                           0.0825 |                                            0.0735 |                                          0.036  |                                                               0.0763 |
|          2020 |        0.0921 |                                 0.0492 |                                           0.053  |                                            0.0731 |                                          0.0567 |                                                               0.072  |
|          2021 |        0.0668 |                                 0.0674 |                                           0.0744 |                                            0.0845 |                                          0.0951 |                                                               0.1169 |
|          2022 |        0.0803 |                                 0.0887 |                                           0.0812 |                                            0.0906 |                                          0.0894 |                                                               0.0921 |
|          2023 |        0.0568 |                                 0.0604 |                                           0.0699 |                                            0.0734 |                                          0.0704 |                                                               0.0815 |
|          2024 |        0.0191 |                                 0.0324 |                                           0.0481 |                                            0.0512 |                                          0.0378 |                                                               0.0489 |
|          2025 |        0.0725 |                                 0.0604 |                                           0.0605 |                                            0.0447 |                                          0.0869 |                                                               0.0733 |
|          2026 |        0.0907 |                                 0.0451 |                                           0.0433 |                                            0.0155 |                                          0.0414 |                                                               0.0348 |

Average: Price + F&O 0.0675, Price + market mood + F&O + delivery 0.0555, Price + market mood + F&O + delivery + candles 0.0669, Price + market mood + F&O + delivery + alpha158 0.0660, Price + market mood + F&O + delivery + events 0.0672, Price + market mood + F&O + delivery + candles + alpha158 + events 0.0765

## How the model was chosen

Points for smoothness (Sharpe), yearly return, average IC and IC in the last 3 years (higher rank = more points); only sets that beat buying all tradable shares equally can win.

| name                                                               |   Sharpe |   CAGR |   avg_IC |   recent_IC |   points | beats_equal_weight   |
|:-------------------------------------------------------------------|---------:|-------:|---------:|------------:|---------:|:---------------------|
| Price + F&O                                                        |     1.23 |   18.6 |   0.0675 |      0.0608 |       23 | True                 |
| Price + market mood + F&O + delivery                               |     1.04 |   15.4 |   0.0555 |      0.046  |       11 | True                 |
| Price + market mood + F&O + delivery + candles                     |     0.83 |   12.3 |   0.0669 |      0.0506 |       10 | True                 |
| Price + market mood + F&O + delivery + alpha158                    |     0.73 |   10.5 |   0.066  |      0.0371 |        5 | False                |
| Price + market mood + F&O + delivery + events                      |     0.99 |   14.4 |   0.0672 |      0.0554 |       15 | True                 |
| Price + market mood + F&O + delivery + candles + alpha158 + events |     1.09 |   17.1 |   0.0765 |      0.0523 |       20 | True                 |

## Mixing the AI with simple 12-month momentum

Each mix ranks shares by (AI rank x share) + (momentum rank x share). The walk-forward row picks each year's mix using only earlier years, so it is an honest test. The mix is used only if that row beats the AI alone on both yearly return and Sharpe.

| strategy                                                 |   final_value_rs |   total_return_% |   CAGR_% |   Sharpe |   max_drawdown_% |   weight | years_used                                                                                  |
|:---------------------------------------------------------|-----------------:|-----------------:|---------:|---------:|-----------------:|---------:|:--------------------------------------------------------------------------------------------|
| AI 100% + momentum 0%                                    |           228982 |            358   |     18.6 |     1.23 |            -28   |     0    |                                                                                             |
| AI 75% + momentum 25%                                    |           212563 |            325.1 |     17.7 |     1.23 |            -30.1 |     0.25 |                                                                                             |
| AI 50% + momentum 50%                                    |           147414 |            194.8 |     12.9 |     0.92 |            -36.7 |     0.5  |                                                                                             |
| AI 25% + momentum 75%                                    |           143332 |            186.7 |     12.6 |     0.95 |            -26.5 |     0.75 |                                                                                             |
| Walk-forward mix (weight picked from earlier years only) |           164325 |            228.7 |     14.3 |     1.02 |            -28   |   nan    | 2018:0.0, 2019:0.0, 2020:0.75, 2021:0.5, 2022:0.25, 2023:0.0, 2024:0.25, 2025:0.0, 2026:0.0 |

Chosen: **100% AI + 0% momentum** (the honest test did not show a gain, so the AI is used alone)

## Realistic account for the chosen model (Price + F&O, with the mix above)

Whole shares only (leftover stays as cash), 0.20% cost per buy/sell, 20% short-term capital gains tax each year on net profit (losses carried forward), no share above 25% of the account.

| strategy                          |   final_value_rs |   total_return_% |   CAGR_% |   Sharpe |   max_drawdown_% |   tax_paid_rs |   turnover_per_year |
|:----------------------------------|-----------------:|-----------------:|---------:|---------:|-----------------:|--------------:|--------------------:|
| Equal split                       |           517593 |            935.2 |     30   |     1.11 |            -57.5 |         85629 |                20.8 |
| More money in higher-scored picks |           673364 |           1246.7 |     33.9 |     1.15 |            -55.9 |        111993 |                23.7 |
| More money in steadier shares     |           514921 |            929.8 |     30   |     1.15 |            -53.1 |         83505 |                20.7 |
| Score + steadiness combined       |           661570 |           1223.1 |     33.7 |     1.18 |            -54.5 |        105538 |                23.2 |

Best way to split money (smoothest growth, by Sharpe): **Score + steadiness combined**. Its trades: reports/phase1_real_trades.csv

Note: the Nifty and equal-weight rows above pay no tax because they never sell; a buy-and-hold investor pays tax only on selling.

## What the chosen model (Price + F&O) looks at most

|                  |   0 |
|:-----------------|----:|
| ret_1            | 101 |
| near_high_250    |  98 |
| range_20         |  92 |
| vol_z_20         |  80 |
| mkt_ret_20       |  72 |
| fo_nifty_pcr     |  69 |
| ret_120          |  68 |
| fo_nifty_oi_chg5 |  59 |
| ret_5_rank       |  53 |
| ret_60           |  50 |
| vol_20_rank      |  47 |
| ret_5            |  47 |

## Verdict

PASSED: 'Price + F&O' beat random picks AND buying all tradable shares equally, after costs, on unseen years.

_Simulation only. Past paper results do not promise future profit._

Run time: 3.5 min