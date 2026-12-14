import copy
import json
from pathlib import Path

from gold_scalper import config as C

ROOT = Path(__file__).resolve().parents[2]
EXAMPLE = ROOT / "config" / "config.example.json"


def example():
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def full_config():
    cfg = example()
    cfg.update(
        TRADING_ENABLED=True,
        SYMBOL="XAUUSDm",
        MAX_DAILY_TRADES=8,
        DAILY_PROFIT_TARGET_USD=1.0,
        DAILY_MAX_LOSS_USD=1.5,
        WEEKLY_MAX_LOSS_USD=4.0,
        MAX_CONSECUTIVE_LOSSES=3,
        LOSS_COOLDOWN_MINUTES=60,
        SESSION_LONDON="10:00-13:00",
        SESSION_NEWYORK="15:30-19:00",
        NEWS_BLACKOUT_MINUTES_BEFORE=15,
        NEWS_BLACKOUT_MINUTES_AFTER=15,
        MAX_SPREAD_POINTS=300,
    )
    return cfg


def test_example_loads_but_cannot_trade():
    cfg, res = C.load(EXAMPLE)
    assert res.ok, res.errors
    assert cfg["TRADING_ENABLED"] is False
    assert res.warnings  # undecided values are reported


def test_trading_enabled_with_undecided_values_is_rejected():
    cfg = example()
    cfg["TRADING_ENABLED"] = True
    res = C.validate(cfg)
    assert not res.ok
    assert any("not decided yet" in e for e in res.errors)


def test_fully_decided_config_passes():
    assert C.validate(full_config()).ok


def test_risk_above_hard_cap_rejected():
    cfg = full_config()
    cfg["MAX_RISK_PER_TRADE_PCT"] = 12.0
    assert not C.validate(cfg).ok


def test_risk_above_configured_max_rejected():
    cfg = full_config()
    cfg["RISK_PER_TRADE_PCT"] = 1.0
    cfg["MAX_RISK_PER_TRADE_PCT"] = 0.8
    assert not C.validate(cfg).ok


def test_more_than_one_position_rejected():
    cfg = full_config()
    cfg["MAX_OPEN_POSITIONS"] = 2
    assert not C.validate(cfg).ok


def test_unknown_and_missing_keys_rejected():
    cfg = full_config()
    cfg["UNEXPECTED_KEY"] = 2
    assert any("unknown key" in e for e in C.validate(cfg).errors)
    cfg = full_config()
    del cfg["WEEKLY_MAX_LOSS_USD"]
    assert any("missing key" in e for e in C.validate(cfg).errors)


def test_bad_session_format_rejected():
    cfg = full_config()
    cfg["SESSION_LONDON"] = "8-12"
    assert not C.validate(cfg).ok


def test_bool_not_accepted_as_number():
    cfg = full_config()
    cfg["MAX_DAILY_TRADES"] = True
    assert not C.validate(cfg).ok


def test_nested_config_rejected(tmp_path):
    p = tmp_path / "c.json"
    cfg = full_config()
    cfg["SESSION_LONDON"] = {"start": "10:00"}
    p.write_text(json.dumps(cfg), encoding="utf-8")
    _, res = C.load(p)
    assert not res.ok


def test_mql5_config_keys_match_python_schema():
    """Parity: every schema key must be read by the MQL5 loader."""
    mqh = (ROOT / "mql5" / "Include" / "GoldScalper" / "Config.mqh").read_text(encoding="utf-8")
    missing = [k for k in C.SCHEMA if f'"{k}"' not in mqh]
    assert not missing, f"Config.mqh does not read: {missing}"
