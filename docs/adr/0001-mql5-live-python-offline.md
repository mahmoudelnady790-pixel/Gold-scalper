# ADR-0001: MQL5 for live decisions, Python offline only
Status: Accepted (2026-12-13)

Context: Scalping needs low latency and no external dependency in the decision loop. Research needs pandas-class tooling.
Decision: All live decisions and orders happen inside one MQL5 EA. Python never sits in the live loop; it exports data, simulates, validates and produces config/parameters.
Consequences: Features must be implemented twice (Python for research, MQL5 for live). A parity test (Phase 3) compares both on the same data.
