# ADR-0009: Per-trade risk cap raised to 10% (supersedes the 1% cap in D2)
Status: Accepted (2026-12-14) by the owner's explicit choice

Context: On the 50 USD account the minimum volume (0.01 lot = 1 USD per 1 USD move), stops level (0.31 USD) and spread (~0.30 USD) make any stop above 0.50 USD exceed 1% risk, so every trade was rejected.
Decision: HARD_MAX_RISK_PCT = 10 in Config.mqh and config.py. A trade is still rejected if min volume + estimated costs exceed the configured MAX_RISK_PER_TRADE_PCT. Strategy validation (A1–A13) is still measured at a normalized 0.5% risk so edge is judged independent of sizing; Phase 10 adds a Monte Carlo risk-of-ruin report at the chosen risk on 50 USD.
Consequences: 5 to 7 consecutive losses can remove half the account or more. No martingale, grid or loss-based sizing (R4) still applies.

## Default loss limits (changeable in config.json, set 2026-12-14)
- DAILY_MAX_LOSS_USD = 10 (20% of 50 USD, about two full-stop losses)
- WEEKLY_MAX_LOSS_USD = 20 (40%)
- MAX_CONSECUTIVE_LOSSES = 2, LOSS_COOLDOWN_MINUTES = 120
Chosen by Claude as defaults at the owner's request to proceed without waiting; the owner can change any value without code changes.
