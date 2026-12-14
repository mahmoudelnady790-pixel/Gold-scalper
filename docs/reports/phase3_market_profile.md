# Phase 3 market profile (2024-01-02 01:15 .. 2026-12-12 00:00, server time)

Run on the user's PC, 2026-12-14, `python tools/market_profile.py` over the Phase 2 bars and
`news_events.csv` (exported by ExportNewsCalendar.mq5). 27 s.

M15 views: 69858, warm-up (UNKNOWN): 0.28%

## Regime share

| regime | share | median run (M15 bars) |
| --- | --- | --- |
| HIGH_VOL | 3.5% | 9.0 |
| LOW_VOL | 0.1% | 4.0 |
| RANGE | 58.5% | 24.0 |
| TREND_DN | 15.9% | 16.5 |
| TREND_UP | 22.0% | 24.0 |

## Regime share by year

| year | HIGH_VOL | LOW_VOL | RANGE | TREND_DN | TREND_UP |
| --- | --- | --- | --- | --- | --- |
| 2024 | 5.7% | 0.1% | 57.6% | 13.6% | 23.0% |
| 2025 | 2.2% | 0.1% | 58.6% | 13.7% | 25.5% |
| 2026 | 2.5% | 0.1% | 59.4% | 20.6% | 17.4% |

## Regime share by session

| session | HIGH_VOL | LOW_VOL | RANGE | TREND_DN | TREND_UP |
| --- | --- | --- | --- | --- | --- |
| asia | 1.6% | 0.2% | 57.8% | 17.1% | 23.4% |
| london | 0.4% | 0.0% | 62.3% | 15.2% | 22.0% |
| newyork | 7.7% | 0.0% | 59.6% | 13.1% | 19.6% |
| other | 4.3% | 0.1% | 57.3% | 16.4% | 22.0% |

## Next-hour move by regime ($)

| regime | bars | median abs move | mean move | median ATR(M15) |
| --- | --- | --- | --- | --- |
| HIGH_VOL | 2422 | 4.23 | 0.258 | 5.736 |
| LOW_VOL | 58 | 1.54 | -0.251 | 2.287 |
| RANGE | 40762 | 3.5 | 0.03 | 4.839 |
| TREND_DN | 11065 | 4.37 | 0.156 | 6.633 |
| TREND_UP | 15352 | 3.23 | 0.206 | 4.256 |

Trend regimes, mean next-hour move in the trend direction: 0.055 $

## Liquidity sweeps (17.53 per day)

| level | count | mean next-hour move in sweep direction | median | share positive |
| --- | --- | --- | --- | --- |
| asian_high | 1810 | -0.704 | -0.415 | 46.6% |
| asian_low | 1361 | -0.309 | 0.32 | 52.7% |
| prev_day_high | 1527 | 0.26 | -0.2 | 48.3% |
| prev_day_low | 1238 | -0.679 | 0.415 | 53.4% |
| swing_high | 5180 | -0.096 | -0.04 | 49.4% |
| swing_low | 4657 | -0.062 | 0.18 | 51.7% |

Structure flips: 3347

News: 1490 high-impact USD events; 7.2% of London+NY M15 bars fall in a +-15 min blackout

Descriptive statistics only, before costs. Not a strategy result.
