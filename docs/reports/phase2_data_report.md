# Phase 2 data report: XAUUSD.vx
Server: ValetaxGlobal-Live3 (demo account). Requested 2024-01-01 to 2026-12-14. All times are broker server time.
Data (1.40 GB Parquet) is kept on the MT5 PC in `gold-scalper\data` (git-ignored).

## Bar coverage
| TF | bars | first | last |
|---|---|---|---|
| M1 | 1043771 | 2024-01-02 01:00:00 | 2026-12-11 23:54:00 |
| M15 | 69858 | 2024-01-02 01:00:00 | 2026-12-11 23:45:00 |
| H1 | 17475 | 2024-01-02 01:00:00 | 2026-12-11 23:00:00 |
| H4 | 4573 | 2024-01-02 00:00:00 | 2026-12-14 00:00:00 |

## Ticks per month
| month | ticks |
|---|---|
| 2024-01 .. 2025-08 | 0 (not served by the broker) |
| 2025-09 | 5782147 |
| 2025-10 | 8598971 |
| 2025-11 | 6977345 |
| 2025-12 | 8316267 |
| 2026-01 | 8961561 |
| 2026-02 | 7291233 |
| 2026-03 | 22484577 |
| 2026-04 | 16408141 |
| 2026-05 | 15261065 |
| 2026-06 | 19449989 |
| 2026-07 | 14208435 |
| 2026-08 | 9654523 |
| 2026-09 | 9084436 |
| 2026-10 | 8660034 |
| 2026-11 | 11055740 |
| 2026-12 | 4955895 |

## M1 missing minutes (intraday gaps under 24 h)
bars 1043771, missing_minutes_intraday 42157, gaps 796 (mostly the daily server break, ~65 min from 23:55).

## Daily range by year (USD)
| year | days | median | mean | max |
|---|---|---|---|---|
| 2024 | 259 | 30.18 | 33.04 | 105.74 |
| 2025 | 258 | 51.14 | 60.68 | 293.63 |
| 2026 | 245 | 99.27 | 117.98 | 768.35 |

## M1 true range by server hour (USD)
| hour | bars | median | p90 |
|---|---|---|---|
| 0 | 3454 | 0.72 | 4.96 |
| 1 | 45246 | 0.71 | 3.09 |
| 2 | 45714 | 0.70 | 2.72 |
| 3 | 45719 | 1.11 | 3.69 |
| 4 | 45707 | 1.26 | 3.74 |
| 5 | 45699 | 0.99 | 2.82 |
| 6 | 45720 | 0.79 | 2.23 |
| 7 | 45720 | 0.75 | 2.34 |
| 8 | 45720 | 0.96 | 2.83 |
| 9 | 45720 | 1.06 | 2.81 |
| 10 | 45719 | 1.10 | 2.85 |
| 11 | 45719 | 1.00 | 2.66 |
| 12 | 45720 | 0.92 | 2.49 |
| 13 | 45720 | 0.87 | 2.36 |
| 14 | 45719 | 1.00 | 2.69 |
| 15 | 45720 | 1.56 | 4.07 |
| 16 | 45720 | 1.86 | 4.72 |
| 17 | 45719 | 1.79 | 4.54 |
| 18 | 45714 | 1.35 | 3.58 |
| 19 | 45716 | 1.05 | 2.89 |
| 20 | 45512 | 0.93 | 2.71 |
| 21 | 44918 | 0.80 | 2.58 |
| 22 | 43885 | 0.78 | 2.50 |
| 23 | 37851 | 0.54 | 1.72 |

## Tick quality (2026-10 .. 2026-12)
ticks 24,671,669; duplicate timestamps 30,075 (normal multi-quote); out of order 0; zero/negative prices 0; bid > ask 0;
max spread 33 points; gaps >= 5 min: 51 (10 weekend/holiday, 41 intraday).
Recurring intraday gap: 23:54 server, 36 times, median 65 min (daily break); 22:54 four times in late Oct/early Nov (EU/US DST mismatch week).
Largest: 2026-11-26 21:34, 206 min (US Thanksgiving).

## Spread by server hour (points, 2026-10 .. 2026-12)
Median 29 points from 06:00 to 20:00, 30 to 32 points at night; p90 and p99 = 33 at every hour. Spread looks fixed/capped near 0.30 USD, consistent with a Standard no-commission account.
