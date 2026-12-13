# ADR-0003: Broker server is the source of truth
Status: Accepted (2026-12-13)

Decision: Positions, deals, P&L and time come from the broker server (PositionGet*, HistoryDeal*, TimeTradeServer). Local files (state.json) only restore guardrail state after a restart; on conflict the more restrictive state wins. The PC clock (TimeLocal) is never used for trading-day logic.
