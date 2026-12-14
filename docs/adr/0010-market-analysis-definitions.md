# ADR-0010: Market analysis definitions (Phase 3)

Status: accepted, 2026-12-14

## Decision
- One definition per layer, written twice (MQL5 live, Python research) and checked by a parity fixture
  (`python/tests/fixtures`, `RunTests.mq5 TestParity`). Any change must regenerate the fixture.
- Indicators are streaming and fed only closed bars: EMA (SMA seed), Wilder ATR, Wilder RSI, Wilder ADX,
  rolling median, fractal swings (k=2, confirmed k bars late). No value from an unclosed bar is used.
- Regime (M15 decision): HIGH_VOL if ATR(M15)/median ATR(M15, 96 bars) >= 1.8, LOW_VOL if <= 0.5,
  else TREND_UP/DN if ADX(H1) >= 25 and close > EMA20 > EMA50 (or the reverse) on H1, else RANGE.
- Liquidity levels: previous server day high/low, Asian range 01:00-09:00 server (used only after it ends),
  last swing high/low. A sweep is a closed M15 bar that trades beyond a level and closes back inside.
- Bars closing at the same moment are applied higher timeframe first (H4, H1, M15, M1).
- News: MT5 calendar live (server time); the tester reads `news_events.csv` exported by `ExportNewsCalendar.mq5`.
  If the calendar is unavailable while blackout windows are set, the EA assumes a blackout (WAIT).
- Thresholds are starting values. Phase 4 may change them only through the experiment log (A13).
