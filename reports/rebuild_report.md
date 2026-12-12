# Price history rebuild (2026-12-12)

- NSE companies with at least 250 days: 3,679
- of which stopped trading (delisted / suspended) before the end: 695
- split / bonus adjustments applied: 12,797
- trading days: 3,686 (2012-01-02 to 2026-12-11)

- corporate actions missing from the NSE list, adjusted using the old prices: 156

## Check against the old (Yahoo-based) prices

- common_shares: 2213
- median_corr: 0.9968
- share_corr_above_0.98: 0.9169
- share_days_return_gap_over_5pct: 0.0009

## Where the two disagree

- share_corr_above_0.98_on_days_both_traded: 0.9380930863081789
- median_corr_on_days_both_traded: 0.9972824041996707
- corr_deciles: [0.963, 0.985, 0.992, 0.995, 0.997]
- share_days_compared: 5315930
- rebuilt_jumps_old_calm: 0
- of_which_after_a_trading_gap: 0
- old_jumps_rebuilt_calm: 114
- both_jump_differently: 7
- share_days_with_zero_old_return_but_rebuilt_moves: 11211

Rebuilt jumps while old was calm (ticker, date, rebuilt %, old %):


Old jumps while rebuilt was calm:

- ('NFL.NS', datetime.date(2012, 1, 9), 4.6, 22.5)
- ('HCL-INSYS.NS', datetime.date(2012, 2, 10), 0.1, -26.1)
- ('NDLVENTURE.NS', datetime.date(2012, 7, 27), -3.7, 30.9)
- ('LYKALABS.NS', datetime.date(2012, 8, 31), 1.1, -32.1)
- ('SUVEN.NS', datetime.date(2012, 9, 17), -1.7, 32.0)
- ('PONNIERODE.NS', datetime.date(2013, 4, 12), 4.4, 26.5)
- ('WHEELS.NS', datetime.date(2013, 5, 13), 3.5, 23.0)
- ('HCL-INSYS.NS', datetime.date(2013, 6, 24), -1.6, -28.3)
- ('MROTEK.NS', datetime.date(2013, 6, 24), -2.3, -37.1)
- ('SUVEN.NS', datetime.date(2013, 8, 1), 0.9, 36.1)
- ('NDLVENTURE.NS', datetime.date(2013, 8, 5), -1.5, 38.9)
- ('GENUSPOWER.NS', datetime.date(2013, 11, 5), 1.5, 21.6)
- ('SRF.NS', datetime.date(2013, 12, 2), 7.6, 27.1)
- ('IVC.NS', datetime.date(2013, 12, 26), 1.0, -32.7)
- ('SUVEN.NS', datetime.date(2014, 7, 24), -2.7, 71.5)

Unexplained rebuilt-only jumps: 0 (0.000000 of share-days)

- BSE-only shares kept from the old data: 28
- old NSE tickers not in the rebuild (kept from old data): 18

**Saved.** New price tables: 3,725 shares. The old tables are kept in data/pre_rebuild/.
