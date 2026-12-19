# Weekly re-learning - 2026-12-19

Model: Price + F&O (31 inputs). Training rows: 984,825.

- Refit tested on the last 3 months it had not seen (2026-08-05 to 2026-11-25): IC 0.0141
- Live record: Learning - 1 days measured so far (needs 20+ for a fair read) (1 days, avg IC 0.2135)


**Model updated** with all data up to 2026-11-25. Previous model kept in models/previous/.

Top inputs now: ret_1, near_high_250, range_20, vol_z_20, mkt_ret_20, fo_nifty_pcr, ret_120, fo_nifty_oi_chg5
