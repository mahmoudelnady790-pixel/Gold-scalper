# ADR-0005: WAIT is the default decision
Status: Accepted (2026-12-13) — R6

Decision: The tick pipeline is a chain of gates (data -> analysis ready -> guardrails -> scoring -> risk -> execution). Any gate that fails or lacks data ends the tick with WAIT. No gate can force a trade. The daily target only closes gates (R3).
