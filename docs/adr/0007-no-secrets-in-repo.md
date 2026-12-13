# ADR-0007: No credentials anywhere in the project
Status: Accepted (2026-12-13) — D8

Decision: Tools attach to an already logged-in terminal (mt5.initialize() without login). No account number, password or investor password is stored in code, config, logs, or chat. A repository guard test scans for credential patterns.
