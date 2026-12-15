"""The three D3 strategies as signal generators over the Phase 3 M15 views (Phase 4).

Input `v`: one row per closed M15 bar with the analysis view (features.driver.views_table) plus the
bar's own open/high/low (columns bar_high, bar_low). `time` is the M15 close time, when the signal
becomes known. Every rule uses only that row and earlier rows: no look-ahead.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass

import numpy as np
import pandas as pd

from ..features.analysis import in_window
from .sim import Signal

SESSIONS = {"london": ("10:00-13:00",), "newyork": ("15:00-19:00",), "london_ny": ("10:00-13:00", "15:00-19:00"),
            "all_day": ("00:00-23:59",)}   # all_day: tests only
EST_SPREAD = 0.30   # $ used only to place a stop beyond a wick; the simulator charges the real spread


def session_mask(times: pd.Series, windows: tuple[str, ...]) -> np.ndarray:
    # a signal at M15 close time T is traded at T, so T itself must be inside the window
    return np.array([any(in_window(t, w) for w in windows) for t in times])


def news_mask(times: pd.Series, events: list | None, before: int = 15, after: int = 15) -> np.ndarray:
    if not events:
        return np.zeros(len(times), bool)
    ev = np.array(sorted(events), dtype="datetime64[ns]")
    t = times.to_numpy("datetime64[ns]")
    lo = np.searchsorted(ev, t - np.timedelta64(after, "m"), side="left")
    return (lo < len(ev)) & (ev[np.minimum(lo, len(ev) - 1)] <= t + np.timedelta64(before, "m"))


def _base_ok(v: pd.DataFrame, session: str, events) -> np.ndarray:
    return session_mask(v["time"], SESSIONS[session]) & ~news_mask(v["time"], events) & v["atr_m15"].notna().to_numpy()


def session_breakout(v: pd.DataFrame, p: dict, events=None) -> list[Signal]:
    """First close beyond the finished Asian range (plus a buffer) inside the session; one trade per day."""
    ok = _base_ok(v, p["session"], events)
    out, done = [], set()
    for r, good in zip(v.itertuples(index=False), ok):
        if not good or pd.isna(r.asian_high) or pd.isna(r.asian_low):
            continue
        day = r.time.date()
        if day in done:
            continue
        buf = 0.1 * r.atr_m15
        width = r.asian_high - r.asian_low
        if width > p["max_range_atr"] * r.atr_m15 * 4:   # Asian range compared to one hour of ATR(M15)
            continue
        d = 1 if r.close > r.asian_high + buf else (-1 if r.close < r.asian_low - buf else 0)
        if d == 0:
            continue
        sl = p["sl_atr"] * r.atr_m15
        out.append(Signal(r.time, d, sl, p["rr"] * sl, p.get("max_minutes", 180), "breakout"))
        done.add(day)
    return out


def liquidity_sweep(v: pd.DataFrame, p: dict, events=None) -> list[Signal]:
    """Trade back inside after a closed M15 bar swept a level; stop beyond the sweep wick."""
    ok = _base_ok(v, p["session"], events)
    levels = {"daily": {"prev_day_high", "prev_day_low", "asian_high", "asian_low"},
              "all": {"prev_day_high", "prev_day_low", "asian_high", "asian_low", "swing_high", "swing_low"}}[p["levels"]]
    out = []
    for r, good in zip(v.itertuples(index=False), ok):
        if not good or r.sweep_dir == 0 or r.sweep_level not in levels:
            continue
        if p["range_only"] and r.regime_name != "RANGE":
            continue
        d = int(r.sweep_dir)
        wick = (r.close - r.bar_low) if d == 1 else (r.bar_high - r.close)
        sl = max(wick + 0.1 * r.atr_m15 + EST_SPREAD, p["min_sl_atr"] * r.atr_m15)
        out.append(Signal(r.time, d, sl, p["rr"] * sl, p.get("max_minutes", 120), "sweep"))
    return out


def trend_momentum(v: pd.DataFrame, p: dict, events=None) -> list[Signal]:
    """H1 trend regime agreeing with H4, entry when M15 RSI crosses back through 50 in the trend direction."""
    ok = _base_ok(v, p["session"], events)
    rsi_prev = v["rsi_m15"].shift(1).to_numpy()
    out = []
    for k, (r, good) in enumerate(zip(v.itertuples(index=False), ok)):
        if not good or pd.isna(rsi_prev[k]) or pd.isna(r.rsi_m15):
            continue
        d = 0
        if r.regime_name == "TREND_UP" and r.trend_dir_h4 == 1 and rsi_prev[k] < 50 <= r.rsi_m15:
            d = 1
        elif r.regime_name == "TREND_DN" and r.trend_dir_h4 == -1 and rsi_prev[k] > 50 >= r.rsi_m15:
            d = -1
        if d == 0 or (p["need_structure"] and r.structure != d):
            continue
        sl = p["sl_atr"] * r.atr_m15
        out.append(Signal(r.time, d, sl, p["rr"] * sl, p.get("max_minutes", 240), "trend"))
    return out


@dataclass
class StrategySpec:
    name: str
    fn: object
    grid: dict

    def param_sets(self) -> list[dict]:
        keys = list(self.grid)
        return [dict(zip(keys, vals)) for vals in itertools.product(*(self.grid[k] for k in keys))]


# Small, fixed grids (A13: every set is logged; total trials are reported).
STRATEGIES = [
    StrategySpec("session_breakout", session_breakout,
                 {"session": ["london", "london_ny"], "sl_atr": [1.0, 1.5], "rr": [1.0, 1.5, 2.0], "max_range_atr": [1.5]}),
    StrategySpec("liquidity_sweep", liquidity_sweep,
                 {"session": ["london_ny"], "levels": ["daily", "all"], "range_only": [False, True],
                  "rr": [1.0, 1.5, 2.0], "min_sl_atr": [0.5]}),
    StrategySpec("trend_momentum", trend_momentum,
                 {"session": ["london_ny"], "need_structure": [False, True], "sl_atr": [1.0, 1.5], "rr": [1.0, 1.5, 2.0]}),
]
