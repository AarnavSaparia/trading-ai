# Price history rebuild (2026-12-12)

- NSE companies with at least 250 days: 3,679
- of which stopped trading (delisted / suspended) before the end: 695
- split / bonus adjustments applied: 12,797
- trading days: 3,686 (2012-01-02 to 2026-12-11)

## Check against the old (Yahoo-based) prices

- common_shares: 2213
- median_corr: 0.9966
- share_corr_above_0.98: 0.8780
- share_days_return_gap_over_5pct: 0.0009

## Where the two disagree

- share_corr_above_0.98_on_days_both_traded: 0.8960686850429281
- median_corr_on_days_both_traded: 0.9971336281700848
- corr_deciles: [0.924, 0.973, 0.991, 0.994, 0.997]
- share_days_compared: 5315930
- rebuilt_jumps_old_calm: 167
- of_which_after_a_trading_gap: 0
- old_jumps_rebuilt_calm: 114
- both_jump_differently: 7
- share_days_with_zero_old_return_but_rebuilt_moves: 11211

Rebuilt jumps while old was calm (ticker, date, rebuilt %, old %):

- ('INVENTURE.NS', datetime.date(2012, 5, 22), -76.5, -5.9)
- ('NAVINFLUOR.NS', datetime.date(2012, 6, 7), -20.4, -5.3)
- ('SWELECTES.NS', datetime.date(2012, 7, 17), -48.0, -7.8)
- ('HCL-INSYS.NS', datetime.date(2012, 8, 28), 21.3, 0.0)
- ('KILITCH.NS', datetime.date(2012, 9, 24), -39.9, 4.2)
- ('ARE&M.NS', datetime.date(2012, 9, 25), -48.3, 3.4)
- ('MOTHERSON.NS', datetime.date(2012, 10, 3), -31.7, 2.4)
- ('SETUINFRA.NS', datetime.date(2012, 12, 13), -89.6, 4.1)
- ('BBOX.NS', datetime.date(2012, 12, 19), -47.5, 5.1)
- ('DELPHIFX.NS', datetime.date(2013, 4, 8), 20.0, 0.0)
- ('SHEKHAWATI.NS', datetime.date(2013, 4, 10), -89.8, 1.6)
- ('KESORAMIND.NS', datetime.date(2013, 5, 15), -21.4, 0.6)
- ('RSYSTEMS.NS', datetime.date(2013, 8, 7), 20.0, 6.0)
- ('PFIZER.NS', datetime.date(2013, 12, 5), -25.0, -5.0)
- ('MOTHERSON.NS', datetime.date(2013, 12, 20), -31.3, 3.1)
- ('SWANCORP.NS', datetime.date(2014, 2, 3), -46.9, 6.1)
- ('VIKASECO.NS', datetime.date(2014, 3, 27), -90.0, 0.4)
- ('NCC.NS', datetime.date(2014, 9, 18), -34.5, 7.1)
- ('LAOPALA.NS', datetime.date(2014, 9, 24), -81.4, -6.9)
- ('AURUS.NS', datetime.date(2014, 9, 29), -30.9, 3.6)
- ('VIKASECO.NS', datetime.date(2014, 11, 13), -59.6, 0.9)
- ('ONELIFECAP.NS', datetime.date(2015, 3, 2), 20.0, 5.7)
- ('PITTIENG.NS', datetime.date(2015, 4, 16), -48.3, 3.5)
- ('TITAGARH.NS', datetime.date(2015, 4, 23), -80.6, -3.1)
- ('MOTHERSON.NS', datetime.date(2015, 7, 23), -33.2, 1.2)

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

Unexplained rebuilt-only jumps: 167 (0.000031 of share-days)

- BSE-only shares kept from the old data: 28
- old NSE tickers not in the rebuild (kept from old data): 18

**NOT saved** - the rebuilt prices do not match the old ones closely enough; keeping the old data.
