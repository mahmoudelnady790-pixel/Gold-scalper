# ADR-0008: No ML or ONNX before a rule-based baseline passes
Status: Accepted (2026-12-13) — R7

Decision: ML is considered only after a rule-based strategy passes acceptance criteria A1–A13, and is adopted only if it beats that baseline out of sample. If adopted, it runs via ONNX inside MQL5, never as an external service.
