"""Config schema and validation for the Gold Scalper EA.

The same rules are mirrored in mql5/Include/GoldScalper/Config.mqh.
A value of 0 or "" means "not decided yet". The EA may load such a config,
but it must refuse to trade (TRADING_ENABLED=true is rejected) until every
limit has a real value. This enforces "do not guess broker data" (rule 4)
and "daily target set only after Phase 4" (D7).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# key -> (type, required_when_trading)
SCHEMA: dict[str, tuple[type, bool]] = {
    "TRADING_ENABLED": (bool, False),
    "SYMBOL": (str, True),
    "MAGIC_NUMBER": (int, True),
    "RISK_PER_TRADE_PCT": (float, True),
    "MAX_RISK_PER_TRADE_PCT": (float, True),
    "MAX_OPEN_POSITIONS": (int, True),
    "MAX_DAILY_TRADES": (int, True),
    "DAILY_PROFIT_TARGET_USD": (float, True),
    "DAILY_MAX_LOSS_USD": (float, True),
    "WEEKLY_MAX_LOSS_USD": (float, True),
    "MAX_CONSECUTIVE_LOSSES": (int, True),
    "LOSS_COOLDOWN_MINUTES": (int, True),
    "TARGET_CLOSE_POLICY": (str, True),
    "SESSION_LONDON": (str, True),
    "SESSION_NEWYORK": (str, True),
    "NEWS_BLACKOUT_MINUTES_BEFORE": (int, True),
    "NEWS_BLACKOUT_MINUTES_AFTER": (int, True),
    "MAX_SPREAD_POINTS": (int, True),
}

HARD_MAX_RISK_PCT = 10.0  # D2 (revised 2026-12-14): absolute maximum
ALLOWED_CLOSE_POLICIES = {"close_all_bot_positions"}  # D6
SESSION_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d-([01]\d|2[0-3]):[0-5]\d$")


@dataclass
class ValidationResult:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


def _type_ok(value: Any, expected: type) -> bool:
    if expected is bool:
        return isinstance(value, bool)
    if expected is int:
        return isinstance(value, int) and not isinstance(value, bool)
    if expected is float:
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    return isinstance(value, expected)


def _is_unset(value: Any) -> bool:
    return value == 0 or value == ""


def validate(cfg: dict[str, Any]) -> ValidationResult:
    r = ValidationResult()

    for key in cfg:
        if key not in SCHEMA:
            r.errors.append(f"unknown key: {key}")
    for key, (typ, _) in SCHEMA.items():
        if key not in cfg:
            r.errors.append(f"missing key: {key}")
        elif not _type_ok(cfg[key], typ):
            r.errors.append(f"{key}: expected {typ.__name__}, got {type(cfg[key]).__name__}")
    if r.errors:
        return r

    risk = float(cfg["RISK_PER_TRADE_PCT"])
    max_risk = float(cfg["MAX_RISK_PER_TRADE_PCT"])
    if not (0 < max_risk <= HARD_MAX_RISK_PCT):
        r.errors.append(f"MAX_RISK_PER_TRADE_PCT must be in (0, {HARD_MAX_RISK_PCT}]")
    if not (0 < risk <= max_risk):
        r.errors.append("RISK_PER_TRADE_PCT must be > 0 and <= MAX_RISK_PER_TRADE_PCT")

    if cfg["MAX_OPEN_POSITIONS"] != 1:
        r.errors.append("MAX_OPEN_POSITIONS must be 1 in this version (D5)")

    if cfg["TARGET_CLOSE_POLICY"] not in ALLOWED_CLOSE_POLICIES:
        r.errors.append(f"TARGET_CLOSE_POLICY must be one of {sorted(ALLOWED_CLOSE_POLICIES)}")

    for key in ("SESSION_LONDON", "SESSION_NEWYORK"):
        val = cfg[key]
        if val and not SESSION_RE.match(val):
            r.errors.append(f"{key} must look like HH:MM-HH:MM (broker server time)")

    for key, (typ, _) in SCHEMA.items():
        if typ in (int, float) and cfg[key] < 0:
            r.errors.append(f"{key} must not be negative")

    unset = [k for k, (_, req) in SCHEMA.items() if req and _is_unset(cfg[k])]
    if cfg["TRADING_ENABLED"] and unset:
        r.errors.append("TRADING_ENABLED=true but these values are not decided yet: " + ", ".join(unset))
    elif unset:
        r.warnings.append("not decided yet (trading stays disabled): " + ", ".join(unset))

    return r


def load(path: str | Path) -> tuple[dict[str, Any], ValidationResult]:
    text = Path(path).read_text(encoding="utf-8")
    cfg = json.loads(text)
    if not isinstance(cfg, dict) or any(isinstance(v, (dict, list)) for v in cfg.values()):
        res = ValidationResult(errors=["config must be a flat JSON object (ADR-0004)"])
        return {}, res
    return cfg, validate(cfg)
