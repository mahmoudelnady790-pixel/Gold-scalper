# ADR-0006: Position size never depends on past results
Status: Accepted (2026-12-13) — R4

Decision: Volume = floor_to_step(balance * risk% / (stop distance in ticks * tick value)), rejected if below volume_min or if min volume + estimated costs exceed the risk budget. No martingale, grid, recovery multipliers or averaging down. A repository guard test fails on such patterns; Phase 6 adds a property test that volume is identical regardless of prior trade outcomes.
