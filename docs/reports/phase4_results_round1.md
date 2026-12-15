# Phase 4 round 1 raw results (run on the user's PC, 2026-12-15, 180 s)

Command: `python tools/run_phase4.py data reports/phase4 --news <terminal>/MQL5/Files/GoldScalper/news_events.csv --views reports/phase3_views_m15.parquet`
Loaded: M15 views 69858, M1 bars 1043771, news 1490. pytest on PC: 39 passed.
Trials logged: 39 (36 in-sample sets + 3 frozen OOS evaluations).

| strategy | chosen (in-sample) | IS trades / PF / exp R | OOS trades / PF / exp R | OOS +50% costs PF / exp R | WF positive | beats random | MC DD95 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| session_breakout | london, sl 1.5 ATR, rr 1.0 | 200 / 1.05 / +0.023 | 109 / 1.33 / +0.128 | 1.38 / +0.144 (*) | 50% | 10/10 | 5.16% |
| liquidity_sweep | daily levels, rr 1.0 | 938 / 0.79 / -0.108 | 853 / 0.80 / -0.101 | 0.73 / -0.143 | 20% | 1/10 | 51.42% |
| trend_momentum | no structure, sl 1.0 ATR, rr 2.0 | 132 / 1.06 / +0.034 | 125 / 1.15 / +0.093 | 1.05 / +0.034 | 60% | 7/10 | 9.77% |

(*) the stressed run used a different rejection sequence than the base OOS run; fixed after this run (same signals, same seed).

OOS splits:
- session_breakout: RANGE n=73 PF 1.31; TREND_DN n=16 PF 3.86; TREND_UP n=20 PF 0.71; 2025 PF 1.26; 2026 PF 1.40; all years 2024 1.07 / 2025 1.11 / 2026 1.40.
- liquidity_sweep: every regime, year and session PF < 0.9.
- trend_momentum: TREND_DN PF 1.41, TREND_UP 0.99; london 0.91, newyork 1.37; all years 2024 0.79 / 2025 1.57 / 2026 1.10.

Walk-forward by quarter (exp R):
- session_breakout: -0.30, -0.09, +0.04, -0.05, -0.01, +0.27, +0.08, -0.09, +0.10, +0.22
- liquidity_sweep: -0.19, -0.06, -0.02, -0.14, -0.13, -0.20, +0.01, +0.02, -0.08, -0.05
- trend_momentum: +0.48, -0.04, +0.36, -0.00, +0.11, +0.22, +0.24, +0.02, -0.16, -0.14

Mean stop per 0.01 lot: $11.23 / $10.87 / $9.34. No strategy passed A1-A10 + A12.
