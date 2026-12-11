# Trading AI (own model, paper trading only)

Your own machine-learning model for NSE + BSE shares. It never places real orders.

## Phase 1 - daily ranker (this version)
1. Builds the list of all NSE equity shares + BSE-only shares.
2. Downloads daily prices since 2012 (free, Yahoo Finance) and keeps them for next time.
3. Keeps only shares that are realistic to trade: price at least Rs 20 and median daily traded value at least Rs 1 crore (change in `config.yaml`).
4. Trains a LightGBM model to rank shares by expected next-week return.
5. Tests it year by year on years it has never seen, paper trading Rs 50,000 in the top 10 shares weekly, with 0.20% cost on every buy and sell.
6. Compares with random picks, all shares equally, and the Nifty 50, and writes `reports/phase1_report.md`.
7. Saves the final model to `models/daily_ranker.txt` (yours, runs offline).

## Data used (switch each on/off in `config.yaml` under `features`)
- Price signals (always on): returns, volatility, RSI, moving averages, 52-week high, volume, liquidity.
- Market mood (`market_mood`): India VIX, S&P 500, Nasdaq, crude, USD-INR, US 10-year yield, gold, market breadth. Foreign data is used one day late, so nothing is peeked at.
- Futures & options (`fo`): futures open interest and its change, futures premium, put-call ratio per share and for the Nifty (NSE daily F&O files).
Every run trains one model per data set and shows them side by side, so you can see what actually helps. The best one (by accuracy on unseen years) is saved.

## How to run it on GitHub (no computer needed)
1. Open the repository on github.com, click **Actions**, then **Phase 1 - train and test daily ranker**.
2. Click **Run workflow**. For a quick trial type `300` in the box; for everything leave `0`.
3. Wait: a quick trial takes about 15-30 minutes, all shares about 2 to 5 hours (the very first full run is the slowest because it downloads 15 years of data; later runs reuse it).
4. When it shows a green tick, open the **reports** folder in the repository and read `phase1_report.md` and `phase1_equity.png`.

## Settings
Everything you may want to change is in `config.yaml` (capital, number of shares held, costs, liquidity limits, years).

## Honest note
A good paper result is a lead, not proof. Phase 4 (months of live paper trading) is the real test.
