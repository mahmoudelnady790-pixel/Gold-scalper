# Round 3 report: scalping only (N1, N2)

Date: 2026-12-15. Data: Valetax XAUUSD.vx M1/M15/H1, 2024-01 to 2026-12, run on the user's PC.
Settings were fixed in the plan before the run (no tuning). Acceptance criteria A1-A13 unchanged.
Experiment log: 44 trials in total across rounds 1-3. PC pytest: 47 passed. Share of H1 bars with ADX < 20: 30.8%.

## Candidates
- **N1 mean reversion**: H1 ADX < 20, M15 close outside Bollinger(20, 2.5) with RSI14 < 25 (buy) or > 75 (sell); target EMA20; stop beyond wick + 1.5 ATR; 120 min time stop; London + NY.
- **N2 NY open momentum**: 16:30-16:45 server bar with range > 1.5 x prior ATR and close in the outer quarter; stop beyond the other end + 0.1 ATR; 2R target; break-even at +1R.

## Results

| Candidate | Trades | PF | Exp (R) | +50% costs PF | Quarters positive | Beats random | 885 at 4% | Max DD |
|---|---|---|---|---|---|---|---|---|
| N1 | 49 | 0.90 | -0.048 | 0.84 | 36% | 8/10 | 785 (-11.3%) | 29.5% |
| N2 | 196 | 0.99 | -0.004 | 0.98 | 58% | 8/10 | 773 (-12.6%) | 48.3% |

N2 by regime: RANGE PF 1.22, TREND_UP 0.67, HIGH_VOL 0.64 (not used to select anything; recorded only).

Both fail A1 (PF), A2 (expectancy), A3 (trade count), A4 (cost stress), A8 (walk-forward), A9 (regime) and A12 (random entry).

## Verdict
No candidate passed. Across three rounds (44 logged trials), plus the friend's separate 714-rule search, no simple
gold scalping rule covered spread + slippage on this broker's data. Per the rules, no further round on the same data
without a new decision from the user. Trading real money with any of these rules is expected to lose.
