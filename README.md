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

## Realistic account (in every report)
The chosen model is also run as a real Rs 50,000 account: whole shares only (shares too expensive for one slot are skipped), 0.20% cost per trade, 20% short-term capital gains tax each year on net profit (losses carried forward), and no share above 25% of the money. Four ways of splitting money are compared: equal, more in higher-scored picks, more in steadier shares, and both combined. Its trades are in `reports/phase1_real_trades.csv`.

## Automatic jobs (GitHub Actions, no computer needed)
| Job | When | What it saves |
|---|---|---|
| Phase 1 - train and test daily ranker | when you press Run | `reports/`, `models/` |
| Live paper trading (daily) | 17:10 IST, Mon-Fri (+ back-up runs 18:47 and 20:53) | `live/` - account value, trades, holdings, `summary.md` |
| Phase 2 - record 5-minute bars | 16:55 IST, Mon-Fri | `intraday/5min_YYYY-MM.parquet` (800 most traded NSE shares) |
| Record news headlines | every 2 hours | `news/headlines_YYYY-MM.parquet` (NSE announcements + market news) |

Live paper trading starts on its first run with Rs 50,000 pretend money. It uses the saved model and the same simulator as the back-test (whole shares, costs, 20% tax, weekly rebalance, decide at today's close and trade at the next close). It never connects to a broker. Free news and 5-minute data have no long history, so these are recorded from now on for later phases.

## How the AI learns (live)
1. **Every trading day** it saves its scores for all shares in `live/scores.parquet` (never changed later).
2. **5 trading days later** it checks those scores against what really happened and writes `live/skill.csv`:
   IC (how well the ranking matched real returns; 0 = guessing, 0.02-0.05 = useful) and how much its top 10 beat the average share.
   The status ("Learning", "Working", "Skill lost") is in `live/account.csv` and in the Google Sheet's "AI learning check" box.
3. **Every Saturday** (`Re-learn live model (weekly)`) the model is re-trained on all data up to that week. The new model only replaces
   the live one if it does at least as well on the last 3 months it has never seen (`reports/retrain_report.md`).
4. **Every quarter, or when live skill is lost**, a full new model search is run (90-day cooldown). Again, a new model goes live only if it passes.
It does not learn from each single trade (that would chase noise); it learns from weeks of results at a time.

## Why it trades once a week, not every day
The model predicts the next 5 trading days, every buy + sell costs about 0.4%, and one-day moves are mostly noise.
Weekly changes keep charges and short-term tax low; this is the setup the back-test checked.

## Google Sheet
`sheets/TradingAI.gs` builds the sheet (menu **Trading AI**). The function `tidyAndExplain` (added in the sheet's script editor) hides the data tabs,
adds a note to every heading, adds a "When does it trade?" box, and refreshes the data every hour.

## Settings
Everything you may want to change is in `config.yaml` (capital, number of shares held, costs, liquidity limits, years).

## Honest note
A good paper result is a lead, not proof. Phase 4 (months of live paper trading) is the real test.
