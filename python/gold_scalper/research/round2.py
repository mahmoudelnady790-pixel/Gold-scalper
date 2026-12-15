"""Round 2 (cent account plan, approved 2026-12-15): three pre-registered candidates with FIXED settings.

C1 Asia-range breakout with the H1 trend, C2 previous-day high/low break with the H1 trend,
C3 the trend-pullback EA logic exactly as specified by the user's friend.
Shared: London 10:00-13:00 + NY 15:00-19:00 server, USD high-impact news +-20 min, 2R target,
stop to entry (+costs) at +1R, spread <= 10% of ATR(M15), max 3 entries a day, daily loss cap.
Do not change these values after seeing results (A10/A13); a change is a new, logged candidate.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

from ..features.indicators import Adx, Ema, Rsi, WilderAtr
from .sim import Signal
from .strategies import news_mask, session_mask

SESSIONS_ALL = ("10:00-13:00", "15:00-19:00")
SESSION_LONDON = ("10:00-13:00",)
RR, BE_AT_R, NEWS_MIN = 2.0, 1.0, 20
MAX_MINUTES = 600   # effectively: hold until target, stop or the 21:00 session close


def _stream(fn_list, df):
    out = {k: [] for k, _ in fn_list}
    for h, l, c in zip(df["high"].to_numpy(float), df["low"].to_numpy(float), df["close"].to_numpy(float)):
        for k, f in fn_list:
            out[k].append(f(h, l, c))
    return {k: np.array([np.nan if x is None else x for x in v], float) for k, v in out.items()}


def h1_trend(h1: pd.DataFrame) -> pd.DataFrame:
    """Per closed H1 bar: trend +1/-1/0 using the friend's filter. Index = H1 close time."""
    e50, e200, adx = Ema(50), Ema(200), Adx(14)
    f = _stream([("e50", lambda h, l, c: e50.update(c)), ("e200", lambda h, l, c: e200.update(c)),
                 ("adx", lambda h, l, c: adx.update(h, l, c))], h1)
    c = h1["close"].to_numpy(float)
    rising = f["e50"] > np.roll(f["e50"], 1)
    rising[0] = False
    up = (c > f["e200"]) & (f["e50"] > f["e200"]) & rising & (f["adx"] >= 20)
    falling = f["e50"] < np.roll(f["e50"], 1)
    falling[0] = False
    dn = (c < f["e200"]) & (f["e50"] < f["e200"]) & falling & (f["adx"] >= 20)
    return pd.DataFrame({"time": pd.to_datetime(h1["time"]) + pd.Timedelta(hours=1),
                         "h1_trend": np.where(up, 1, np.where(dn, -1, 0))})


def m15_features(m15: pd.DataFrame) -> pd.DataFrame:
    """Per closed M15 bar (time = close time): OHLC, EMA20, RSI14, ATR14."""
    e20, rsi, atr = Ema(20), Rsi(14), WilderAtr(14)
    f = _stream([("ema20", lambda h, l, c: e20.update(c)), ("rsi", lambda h, l, c: rsi.update(c)),
                 ("atr", lambda h, l, c: atr.update(h, l, c))], m15)
    return pd.DataFrame({"time": pd.to_datetime(m15["time"]) + pd.Timedelta(minutes=15),
                         "open": m15["open"].to_numpy(float), "high": m15["high"].to_numpy(float),
                         "low": m15["low"].to_numpy(float), "close": m15["close"].to_numpy(float), **f})


def build_frame(m15: pd.DataFrame, h1: pd.DataFrame, views: pd.DataFrame) -> pd.DataFrame:
    """One row per closed M15 bar with everything the three candidates read. No future rows are used:
    H1 trend is joined as of the last H1 bar closed at or before the M15 close."""
    f = m15_features(m15).sort_values("time")
    f = pd.merge_asof(f, h1_trend(h1).sort_values("time"), on="time", direction="backward")
    v = views[["time", "asian_high", "asian_low", "prev_day_high", "prev_day_low", "regime_name"]].copy()
    v["time"] = pd.to_datetime(v["time"])
    f = f.merge(v, on="time", how="left")
    f["h1_trend"] = f["h1_trend"].fillna(0).astype(int)
    return f.reset_index(drop=True)


def _ok(f, sessions, events):
    return session_mask(f["time"], sessions) & ~news_mask(f["time"], events, NEWS_MIN, NEWS_MIN) & f["atr"].notna().to_numpy()


def _sig(t, d, sl, atr, tag):
    return Signal(t, d, sl, RR * sl, MAX_MINUTES, tag, atr=atr, be_at_r=BE_AT_R)


def c1_asia_breakout(f: pd.DataFrame, events=None) -> list[Signal]:
    ok = _ok(f, SESSION_LONDON, events)
    out, done = [], set()
    for r, good in zip(f.itertuples(index=False), ok):
        if not good or pd.isna(r.asian_high) or r.h1_trend == 0:
            continue
        day = r.time.date()
        if day in done or (r.asian_high - r.asian_low) > 6 * r.atr:
            continue
        buf = 0.1 * r.atr
        d = 1 if (r.h1_trend == 1 and r.close > r.asian_high + buf) else (-1 if (r.h1_trend == -1 and r.close < r.asian_low - buf) else 0)
        if d:
            out.append(_sig(r.time, d, 1.5 * r.atr, r.atr, "C1"))
            done.add(day)
    return out


def c2_day_break(f: pd.DataFrame, events=None) -> list[Signal]:
    ok = _ok(f, SESSIONS_ALL, events)
    prev_close = f["close"].shift(1).to_numpy()
    out, done = [], set()
    for k, (r, good) in enumerate(zip(f.itertuples(index=False), ok)):
        if not good or pd.isna(r.prev_day_high) or r.h1_trend == 0 or np.isnan(prev_close[k]):
            continue
        d = 0
        if r.h1_trend == 1 and r.close > r.prev_day_high >= prev_close[k]:
            d = 1
        elif r.h1_trend == -1 and r.close < r.prev_day_low <= prev_close[k]:
            d = -1
        key = (r.time.date(), d)
        if d and key not in done:
            out.append(_sig(r.time, d, 1.5 * r.atr, r.atr, "C2"))
            done.add(key)
    return out


def c3_trend_pullback(f: pd.DataFrame, events=None) -> list[Signal]:
    ok = _ok(f, SESSIONS_ALL, events)
    lo, hi, cl = f["low"].to_numpy(), f["high"].to_numpy(), f["close"].to_numpy()
    ema, rsi, atr, tr = f["ema20"].to_numpy(), f["rsi"].to_numpy(), f["atr"].to_numpy(), f["h1_trend"].to_numpy()
    t = f["time"]
    out = []
    for k in range(5, len(f)):
        if not ok[k] or tr[k] == 0 or np.isnan(ema[k]) or np.isnan(rsi[k - 1]) or np.isnan(rsi[k]):
            continue
        w = slice(k - 3, k + 1)   # last four closed bars, this one included
        tol = 0.1 * atr[k]
        if tr[k] == 1:
            zone = np.any(lo[w] <= ema[w] + tol) and np.nanmin(rsi[w]) <= 45
            trig = rsi[k - 1] < 50 <= rsi[k] and cl[k] > hi[k - 1] and cl[k] > ema[k]
            if zone and trig:
                sl = cl[k] - (lo[k - 4:k + 1].min() - 0.2 * atr[k])
                if 0 < sl <= 2.5 * atr[k]:
                    out.append(_sig(t.iloc[k], 1, sl, atr[k], "C3"))
        else:
            zone = np.any(hi[w] >= ema[w] - tol) and np.nanmax(rsi[w]) >= 55
            trig = rsi[k - 1] > 50 >= rsi[k] and cl[k] < lo[k - 1] and cl[k] < ema[k]
            if zone and trig:
                sl = (hi[k - 4:k + 1].max() + 0.2 * atr[k]) - cl[k]
                if 0 < sl <= 2.5 * atr[k]:
                    out.append(_sig(t.iloc[k], -1, sl, atr[k], "C3"))
    return out


CANDIDATES = {"C1_asia_breakout_trend": c1_asia_breakout, "C2_day_break_trend": c2_day_break,
              "C3_trend_pullback": c3_trend_pullback}


def run_account(trades: pd.DataFrame, start_units: float = 885.0, risk_pct: float = 1.0, units_per_usd_001: float = 1.0,
                daily_loss_pct: float = 3.0, max_trades_day: int = 3, lot_step_001: int = 1) -> tuple[pd.DataFrame, dict]:
    """Cent account (or the $885 standard mirror). units = cents (or $). 0.01 lot moves units_per_usd_001
    units per $1 of gold. Lot = floor(equity*risk / (stop * units_per_usd_001)) in 0.01 steps; a trade whose
    minimum lot risks more than the limit is skipped. Daily cap and trade cap use server days."""
    eq = start_units
    rows, skipped_size, skipped_day = [], 0, 0
    day, day_start, day_n = None, eq, 0
    for r in trades.sort_values("entry_time").itertuples(index=False):
        d = pd.Timestamp(r.entry_time).date()
        if d != day:
            day, day_start, day_n = d, eq, 0
        if day_n >= max_trades_day or (day_start - eq) >= day_start * daily_loss_pct / 100:
            skipped_day += 1
            continue
        lots = math.floor(eq * risk_pct / 100 / (r.sl_dist * units_per_usd_001) / lot_step_001) * lot_step_001
        if lots < 1:
            skipped_size += 1
            continue
        pnl = lots * r.pnl_usd * units_per_usd_001
        eq += pnl
        day_n += 1
        rows.append({**r._asdict(), "lots_001": lots, "pnl_units": pnl, "equity": eq})
    df = pd.DataFrame(rows)
    peak = np.maximum.accumulate(np.concatenate([[start_units], df["equity"].to_numpy()])) if len(df) else np.array([start_units])
    dd = float(np.max((peak[1:] - df["equity"].to_numpy()) / peak[1:]) * 100) if len(df) else 0.0
    return df, {"start": start_units, "end": float(eq), "return_pct": (eq / start_units - 1) * 100, "max_dd_pct": dd,
                "trades": int(len(df)), "skipped_min_lot_too_risky": skipped_size, "skipped_daily_rules": skipped_day}
