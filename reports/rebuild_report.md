# Price history rebuild (2026-12-12)

- NSE companies with at least 250 days: 3,679
- of which stopped trading (delisted / suspended) before the end: 695
- split / bonus adjustments applied: 11,919
- trading days: 3,686 (2012-01-02 to 2026-12-11)

## Check against the old (Yahoo-based) prices

- common_shares: 2213
- median_corr: 0.9947
- share_corr_above_0.98: 0.6624
- share_days_return_gap_over_5pct: 0.0011

## Where the two disagree

- share_corr_above_0.98_on_days_both_traded: 0.6764572977858111
- median_corr_on_days_both_traded: 0.9958880996191927
- corr_deciles: [0.758, 0.825, 0.901, 0.964, 0.995]
- share_days_compared: 5315930
- rebuilt_jumps_old_calm: 800
- of_which_after_a_trading_gap: 0
- old_jumps_rebuilt_calm: 112
- both_jump_differently: 16
- share_days_with_zero_old_return_but_rebuilt_moves: 11212

Rebuilt jumps while old was calm (ticker, date, rebuilt %, old %):

- ('PLASTIBLEN.NS', datetime.date(2012, 2, 29), -49.1, 1.8)
- ('OIL.NS', datetime.date(2012, 3, 29), -61.5, -3.8)
- ('SUNDARAM.NS', datetime.date(2012, 4, 13), -67.1, -1.2)
- ('INDOCO.NS', datetime.date(2012, 5, 17), -86.6, 0.2)
- ('INVENTURE.NS', datetime.date(2012, 5, 22), -76.5, -5.9)
- ('GRAVITA.NS', datetime.date(2012, 5, 25), -79.0, 5.0)
- ('AVTNPL.NS', datetime.date(2012, 6, 7), -90.5, -5.1)
- ('NAVINFLUOR.NS', datetime.date(2012, 6, 7), -20.4, -5.3)
- ('NAUKRI.NS', datetime.date(2012, 6, 22), -49.4, 1.4)
- ('GABRIEL.NS', datetime.date(2012, 7, 12), -49.7, 0.6)
- ('JYOTHYLAB.NS', datetime.date(2012, 7, 12), -49.2, 2.5)
- ('BPCL.NS', datetime.date(2012, 7, 13), -50.8, -0.2)
- ('SWELECTES.NS', datetime.date(2012, 7, 17), -48.0, -7.8)
- ('AJANTPHARM.NS', datetime.date(2012, 8, 9), -48.5, 3.1)
- ('HCL-INSYS.NS', datetime.date(2012, 8, 28), 21.3, 0.0)
- ('IMPAL.NS', datetime.date(2012, 9, 10), -47.9, 4.1)
- ('GSFC.NS', datetime.date(2012, 9, 20), -79.3, 3.3)
- ('KILITCH.NS', datetime.date(2012, 9, 24), -39.9, 4.2)
- ('ARE&M.NS', datetime.date(2012, 9, 25), -48.3, 3.4)
- ('MOTHERSON.NS', datetime.date(2012, 10, 3), -31.7, 2.4)
- ('AMRUTANJAN.NS', datetime.date(2012, 10, 25), -80.9, -4.6)
- ('BOMDYEING.NS', datetime.date(2012, 10, 30), -79.3, 3.5)
- ('KANANIIND.NS', datetime.date(2012, 11, 1), -79.0, 5.0)
- ('BBTC.NS', datetime.date(2012, 11, 8), -80.5, -2.7)
- ('RUBYMILLS.NS', datetime.date(2012, 11, 22), -49.0, 2.0)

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
- ('SUVEN.NS', datetime.date(2014, 7, 24), -2.7, 71.5)
- ('AXISCADES.NS', datetime.date(2014, 8, 1), -3.9, 40.3)

Unexplained rebuilt-only jumps: 800 (0.000150 of share-days)

- BSE-only shares kept from the old data: 28
- old NSE tickers not in the rebuild (kept from old data): 18

**NOT saved** - the rebuilt prices do not match the old ones closely enough; keeping the old data.
