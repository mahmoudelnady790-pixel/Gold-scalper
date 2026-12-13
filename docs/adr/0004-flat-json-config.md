# ADR-0004: Flat JSON config, "0 = not decided"
Status: Accepted (2026-12-13)

Decision: config.json in MQL5/Files/GoldScalper/ is a flat JSON object parsed by a small built-in parser (no nesting). Python (config.py) and MQL5 (Config.mqh) validate the same keys; a test checks parity.
A numeric 0 or empty string means "not decided yet". The EA loads such a config but rejects TRADING_ENABLED=true until all limits are decided. This enforces "never guess broker data" and D7 (daily target set after Phase 4).
Hard rules in validation: risk <= 1% (D2), MAX_OPEN_POSITIONS = 1 (D5), close policy = close_all_bot_positions (D6), unknown keys rejected.
The real config.json is git-ignored; only config.example.json is tracked.
