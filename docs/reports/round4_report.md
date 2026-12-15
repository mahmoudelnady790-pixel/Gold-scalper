# Round 4 report: news continuation, round-number fade, squeeze breakout

Date: 2026-12-15. Development period 2024-2025 only; 2026 holdout stays sealed (not run, nothing passed).
Real M1 bar spread used for the first time (bar minimum, floored at 30 points). PC pytest: 52 passed.
Key USD releases matched: 163. Experiment log: 47 trials in total. Runtime 37 s.

| Candidate | Signals | Trades | PF | Exp (R) | +50% costs PF | Quarters positive | Beats random | 885 at 4% |
|---|---|---|---|---|---|---|---|---|
| R1 post-news continuation | 25 | 24 | 0.89 | -0.069 | 0.61 | 25% | 7/10 | 814 (-8.0%) |
| R2 round-number fade | 91 | 75 | 0.76 | -0.125 | 0.67 | 43% | 5/10 | 580 (-34.5%) |
| R3 squeeze breakout | 1 | 1 | 0 | -1.0 | - | - | - | 853 |

Notes
- R1: only 25 of 163 releases moved more than 1 ATR(M15) in the first 5 minutes. Mean stop $3.78.
- R2: 15 signals skipped by the spread filter. RANGE regime PF 0.98, TREND_UP 0.57.
- R3: the pre-registered squeeze (Bollinger width in the lowest 10% of 5 days AND ATR(M5) below half its
  5-day mean) almost never happens on gold; the rule as written gives no sample. Recorded as failed, not tuned.
- Exp in R and in $ can differ in sign because R divides each trade by its own stop.

## Verdict
No candidate passed; holdout not opened. Four rounds, 47 logged trials, plus the friend's 714 rules: no simple
gold scalping rule shows an edge after costs on Valetax data.
