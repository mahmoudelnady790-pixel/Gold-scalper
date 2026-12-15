"""Event-driven trade simulator on M1 bid bars with full costs (Phase 4).

Conventions (MT5): bars are BID prices; ask = bid + spread. A buy enters at ask and exits at bid,
a sell enters at bid and exits at ask. Entry is the open of the first M1 bar at/after the signal
time (the signal is known only when its M15 bar has closed). If stop and target are both touched
inside one M1 bar, the stop is assumed (conservative). One position at a time.
"""

from __future__ import annotations

from dataclasses import dataclass, asdict, replace

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class Costs:
    point: float = 0.01
    min_spread_points: float = 30.0      # bar spread is the bar minimum; never assume less than typical
    slippage_points: float = 3.0         # per side, adverse
    commission_usd_per_001: float = 0.0  # round turn per 0.01 lot (Valetax Standard: unconfirmed, likely 0)
    reject_prob: float = 0.01            # share of entries rejected by the broker
    stops_level_points: float = 31.0
    oz_per_001: float = 1.0              # 0.01 lot = 1 oz
    max_spread_atr: float = 0.0          # skip entry if spread > this share of ATR(M15) (0 = off)
    cost_mult: float = 1.0               # set by stress(); the spread filter still sees the real spread


def stress(c: Costs, k: float = 1.5) -> Costs:
    return replace(c, min_spread_points=c.min_spread_points * k, slippage_points=c.slippage_points * k,
                   commission_usd_per_001=c.commission_usd_per_001 * k, cost_mult=c.cost_mult * k)


@dataclass
class Signal:
    time: pd.Timestamp      # moment the signal is known (M15 close), server time
    direction: int          # +1 buy, -1 sell
    sl_dist: float          # $ distance from entry to stop
    tp_dist: float          # $ distance from entry to target (0 = none)
    max_minutes: int = 120  # time stop
    tag: str = ""
    atr: float = 0.0        # ATR(M15) at the signal, for the spread filter
    be_at_r: float = 0.0    # move the stop to entry (+ spread) once price reaches this many R (0 = off)
    max_spread_pts: float = 0.0  # skip entry if the bar spread is above this many points (0 = off)


@dataclass
class Trade:
    signal_time: pd.Timestamp
    entry_time: pd.Timestamp
    exit_time: pd.Timestamp
    direction: int
    entry: float
    exit: float
    sl_dist: float
    pnl_usd: float          # per 0.01 lot, after all costs
    r: float                # pnl / risk ($ risk at the stop incl. exit costs is not added: R uses sl_dist)
    reason: str
    tag: str


class M1Market:
    """Numpy view of M1 bars for fast scanning."""

    def __init__(self, m1: pd.DataFrame):
        m1 = m1.sort_values("time").reset_index(drop=True)
        self.time = pd.to_datetime(m1["time"]).to_numpy("datetime64[ns]")
        self.o = m1["open"].to_numpy(float)
        self.h = m1["high"].to_numpy(float)
        self.l = m1["low"].to_numpy(float)
        self.spread = (m1["spread"].to_numpy(float) if "spread" in m1 else np.zeros(len(m1)))

    def index_at_or_after(self, t) -> int:
        return int(np.searchsorted(self.time, np.datetime64(pd.Timestamp(t)), side="left"))


def simulate(market: M1Market, signals: list[Signal], costs: Costs, session_close: str = "21:00",
             seed: int = 0) -> tuple[list[Trade], dict]:
    """Runs signals in time order. Returns trades and counters (rejected, skipped_busy, skipped_stops)."""
    rng = np.random.default_rng(seed)
    pt = costs.point
    slip = costs.slippage_points * pt
    stops_min = costs.stops_level_points * pt
    close_min = int(session_close[:2]) * 60 + int(session_close[3:5])
    trades: list[Trade] = []
    cnt = {"signals": len(signals), "rejected": 0, "skipped_busy": 0, "skipped_stops": 0, "no_data": 0,
           "skipped_spread": 0}
    busy_until = np.datetime64("1970-01-01")
    n = len(market.time)
    for s in sorted(signals, key=lambda x: x.time):
        i = market.index_at_or_after(s.time)
        if i >= n or market.time[i] - np.datetime64(pd.Timestamp(s.time)) > np.timedelta64(5, "m"):
            cnt["no_data"] += 1
            continue
        if market.time[i] < busy_until:
            cnt["skipped_busy"] += 1
            continue
        if s.sl_dist < stops_min or (s.tp_dist and s.tp_dist < stops_min):
            cnt["skipped_stops"] += 1
            continue
        if rng.random() < costs.reject_prob:
            cnt["rejected"] += 1
            continue
        spr = max(market.spread[i], costs.min_spread_points) * pt
        # the filter judges the market's spread, so a cost stress must not change which trades are taken
        if s.max_spread_pts and market.spread[i] > s.max_spread_pts:
            cnt["skipped_spread"] += 1
            continue
        if costs.max_spread_atr and s.atr and spr / costs.cost_mult > costs.max_spread_atr * s.atr:
            cnt["skipped_spread"] += 1
            continue
        d = s.direction
        bid0 = market.o[i]
        entry = bid0 + spr + slip if d == 1 else bid0 - slip
        sl = entry - d * s.sl_dist
        tp = entry + d * s.tp_dist if s.tp_dist else None
        t_entry = pd.Timestamp(market.time[i])
        deadline = market.time[i] + np.timedelta64(s.max_minutes, "m")
        day_close = np.datetime64(t_entry.normalize() + pd.Timedelta(minutes=close_min))
        if day_close <= market.time[i]:
            day_close = market.time[i] + np.timedelta64(1, "m")
        stop_at = min(deadline, day_close)
        exit_px, reason, j = None, "", i
        be_done = False
        be_trigger = entry + d * s.be_at_r * s.sl_dist if s.be_at_r else None
        for j in range(i, n):
            if market.time[j] >= stop_at or (j > i and market.time[j] - market.time[j - 1] > np.timedelta64(30, "m")):
                # time stop, session end, or data gap (break/weekend): exit at this bar's open
                sp = max(market.spread[j], costs.min_spread_points) * pt
                exit_px = market.o[j] - slip if d == 1 else market.o[j] + sp + slip
                reason = "time" if market.time[j] >= deadline else "session_end"
                break
            sp = max(market.spread[j], costs.min_spread_points) * pt
            if d == 1:
                lo, hi = market.l[j], market.h[j]                 # bid
                hit_sl, hit_tp = lo <= sl, (tp is not None and hi >= tp)
            else:
                lo, hi = market.l[j] + sp, market.h[j] + sp       # ask
                hit_sl, hit_tp = hi >= sl, (tp is not None and lo <= tp)
            if hit_sl:
                exit_px, reason = sl - d * slip, ("be" if be_done else "sl")
                break
            if hit_tp:
                exit_px, reason = tp, "tp"                        # limit fill: no slippage
                break
            # break-even is applied after this bar is judged (no intrabar ordering assumption)
            if be_trigger is not None and not be_done and ((d == 1 and hi >= be_trigger) or (d == -1 and lo <= be_trigger)):
                sl = entry + d * (sp + slip)                      # cover the exit spread and slippage
                be_done = True
        if exit_px is None:
            continue
        pnl = (exit_px - entry) * d * costs.oz_per_001 - costs.commission_usd_per_001
        trades.append(Trade(s.time, t_entry, pd.Timestamp(market.time[j]), d, entry, exit_px, s.sl_dist,
                            pnl, pnl / s.sl_dist, reason, s.tag))
        busy_until = market.time[j] + np.timedelta64(1, "m")
    return trades, cnt


def trades_frame(trades: list[Trade]) -> pd.DataFrame:
    return pd.DataFrame([asdict(t) for t in trades])
