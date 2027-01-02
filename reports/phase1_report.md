# Phase 1 report - daily ranker (real NSE + BSE data)

Shares in study: 2,879 | avg tradable per day: 777 | test period: 2018-01-01 to 2027-01-01 | holding 10 shares, kept while in top 30

| strategy                                                                                    |   final_value_rs |   total_return_% |   CAGR_% |   Sharpe |   max_drawdown_% |
|:--------------------------------------------------------------------------------------------|-----------------:|-----------------:|---------:|---------:|-----------------:|
| AI model - Price + F&O (after costs)                                                        |           289902 |            479.8 |     21.6 |     1.39 |            -31.2 |
| AI model - Price + market mood + F&O + delivery (after costs)                               |           244740 |            389.5 |     19.3 |     1.29 |            -17.8 |
| AI model - Price + market mood + F&O + delivery + candles (after costs)                     |           106796 |            113.6 |      8.8 |     0.63 |            -33.6 |
| AI model - Price + market mood + F&O + delivery + alpha158 (after costs)                    |           133287 |            166.6 |     11.5 |     0.78 |            -28.6 |
| AI model - Price + market mood + F&O + delivery + events (after costs)                      |           173418 |            246.8 |     14.8 |     1.05 |            -26.6 |
| AI model - Price + market mood + F&O + delivery + candles + alpha158 + events (after costs) |           166996 |            234   |     14.3 |     0.97 |            -25.2 |
| Random picks (avg of 20)                                                                    |            44934 |            -10.1 |     -1.2 |    -0.03 |            -44.5 |
| All tradable shares, equal weight (no costs)                                                |           139333 |            178.7 |     12.1 |     0.68 |            -57.7 |
| Nifty 50 index                                                                              |           121026 |            142.1 |     10.3 |     0.66 |            -38.4 |

## Trading activity

- Price + F&O: portfolio turned over 20.5x a year
- Price + market mood + F&O + delivery: portfolio turned over 20.6x a year
- Price + market mood + F&O + delivery + candles: portfolio turned over 21.3x a year
- Price + market mood + F&O + delivery + alpha158: portfolio turned over 22.1x a year
- Price + market mood + F&O + delivery + events: portfolio turned over 19.8x a year
- Price + market mood + F&O + delivery + candles + alpha158 + events: portfolio turned over 21.6x a year

## How well scores matched reality on unseen years (IC; above 0.02 is useful)

|   unseen year |   Price + F&O |   Price + market mood + F&O + delivery |   Price + market mood + F&O + delivery + candles |   Price + market mood + F&O + delivery + alpha158 |   Price + market mood + F&O + delivery + events |   Price + market mood + F&O + delivery + candles + alpha158 + events |
|--------------:|--------------:|---------------------------------------:|-------------------------------------------------:|--------------------------------------------------:|------------------------------------------------:|---------------------------------------------------------------------:|
|          2018 |        0.0821 |                                 0.0842 |                                           0.0898 |                                            0.0875 |                                          0.0866 |                                                               0.0958 |
|          2019 |       -0.0069 |                                 0.0291 |                                           0.0859 |                                            0.0909 |                                          0.0195 |                                                               0.0746 |
|          2020 |        0.0922 |                                 0.0357 |                                           0.0544 |                                            0.0722 |                                          0.0734 |                                                               0.0785 |
|          2021 |        0.066  |                                 0.0651 |                                           0.0716 |                                            0.083  |                                          0.0973 |                                                               0.1142 |
|          2022 |        0.0766 |                                 0.0866 |                                           0.0825 |                                            0.0885 |                                          0.0921 |                                                               0.0915 |
|          2023 |        0.0585 |                                 0.0669 |                                           0.0668 |                                            0.0742 |                                          0.0697 |                                                               0.0795 |
|          2024 |        0.0202 |                                 0.0335 |                                           0.0507 |                                            0.0493 |                                          0.0354 |                                                               0.0523 |
|          2025 |        0.0117 |                                 0.0679 |                                           0.018  |                                            0.0467 |                                          0.0896 |                                                               0.0302 |
|          2026 |        0.0551 |                                 0.0519 |                                           0.0222 |                                            0.0435 |                                          0.0401 |                                                               0.0517 |
|          2027 |      nan      |                               nan      |                                         nan      |                                          nan      |                                        nan      |                                                             nan      |

Average: Price + F&O 0.0506, Price + market mood + F&O + delivery 0.0579, Price + market mood + F&O + delivery + candles 0.0602, Price + market mood + F&O + delivery + alpha158 0.0706, Price + market mood + F&O + delivery + events 0.0671, Price + market mood + F&O + delivery + candles + alpha158 + events 0.0743

## How the model was chosen

Points for smoothness (Sharpe), yearly return, average IC and IC in the last 3 years (higher rank = more points); only sets that beat buying all tradable shares equally can win.

| name                                                               |   Sharpe |   CAGR |   avg_IC |   recent_IC |   points | beats_equal_weight   |
|:-------------------------------------------------------------------|---------:|-------:|---------:|------------:|---------:|:---------------------|
| Price + F&O                                                        |     1.39 |   21.6 |   0.0506 |      0.0334 |       15 | True                 |
| Price + market mood + F&O + delivery                               |     1.29 |   19.3 |   0.0579 |      0.0599 |       17 | True                 |
| Price + market mood + F&O + delivery + candles                     |     0.63 |    8.8 |   0.0602 |      0.0201 |        6 | False                |
| Price + market mood + F&O + delivery + alpha158                    |     0.78 |   11.5 |   0.0706 |      0.0451 |       13 | False                |
| Price + market mood + F&O + delivery + events                      |     1.05 |   14.8 |   0.0671 |      0.0648 |       18 | True                 |
| Price + market mood + F&O + delivery + candles + alpha158 + events |     0.97 |   14.3 |   0.0743 |      0.041  |       15 | True                 |

## Mixing the AI with simple 12-month momentum

Each mix ranks shares by (AI rank x share) + (momentum rank x share). The walk-forward row picks each year's mix using only earlier years, so it is an honest test. The mix is used only if that row beats the AI alone on both yearly return and Sharpe.

| strategy                                                 |   final_value_rs |   total_return_% |   CAGR_% |   Sharpe |   max_drawdown_% |   weight | years_used                                                                                         |
|:---------------------------------------------------------|-----------------:|-----------------:|---------:|---------:|-----------------:|---------:|:---------------------------------------------------------------------------------------------------|
| AI 100% + momentum 0%                                    |           175472 |            250.9 |     15   |     1.06 |            -26.6 |     0    |                                                                                                    |
| AI 75% + momentum 25%                                    |           165702 |            231.4 |     14.2 |     0.97 |            -26.2 |     0.25 |                                                                                                    |
| AI 50% + momentum 50%                                    |           138484 |            177   |     12   |     0.85 |            -34.6 |     0.5  |                                                                                                    |
| AI 25% + momentum 75%                                    |           170628 |            241.3 |     14.6 |     1.01 |            -27   |     0.75 |                                                                                                    |
| Walk-forward mix (weight picked from earlier years only) |           154193 |            208.4 |     13.3 |     0.96 |            -26.6 |   nan    | 2018:0.0, 2019:0.0, 2020:0.0, 2021:0.5, 2022:0.0, 2023:0.0, 2024:0.0, 2025:0.0, 2026:0.0, 2027:0.0 |

Chosen: **100% AI + 0% momentum** (the honest test did not show a gain, so the AI is used alone)

## Realistic account for the chosen model (Price + market mood + F&O + delivery + events, with the mix above)

Whole shares only (leftover stays as cash), 0.20% cost per buy/sell, 20% short-term capital gains tax each year on net profit (losses carried forward), no share above 25% of the account.

| strategy                          |   final_value_rs |   total_return_% |   CAGR_% |   Sharpe |   max_drawdown_% |   tax_paid_rs |   turnover_per_year |
|:----------------------------------|-----------------:|-----------------:|---------:|---------:|-----------------:|--------------:|--------------------:|
| Equal split                       |           436075 |            772.1 |     27.2 |     1.03 |            -44.1 |        120556 |                21.8 |
| More money in higher-scored picks |           573488 |           1047   |     31.1 |     1.1  |            -44.3 |        160730 |                24.4 |
| More money in steadier shares     |           409533 |            719.1 |     26.3 |     1.04 |            -42.7 |        111664 |                22.2 |
| Score + steadiness combined       |           585210 |           1070.4 |     31.4 |     1.13 |            -41.9 |        161960 |                24.3 |

Best way to split money (smoothest growth, by Sharpe): **Score + steadiness combined**. Its trades: reports/phase1_real_trades.csv

Note: the Nifty and equal-weight rows above pay no tax because they never sell; a buy-and-hold investor pays tax only on selling.

## What the chosen model (Price + market mood + F&O + delivery + events) looks at most

|                       |   0 |
|:----------------------|----:|
| near_high_250         | 126 |
| ret_1                 | 113 |
| range_20              | 100 |
| vol_z_20              |  76 |
| ret_120               |  71 |
| ret_5_rank            |  60 |
| ev_days_since_results |  58 |
| vol_20_rank           |  58 |
| dl_pct                |  57 |
| vol_20                |  57 |
| ret_5                 |  55 |
| breadth_up_10         |  50 |

## Verdict

PASSED: 'Price + market mood + F&O + delivery + events' beat random picks AND buying all tradable shares equally, after costs, on unseen years.

_Simulation only. Past paper results do not promise future profit._

Run time: 5.1 min