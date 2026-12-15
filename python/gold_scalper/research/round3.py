"""Round 3 (plan approved for scalping only, 2026-12-15): two pre-registered candidates, FIXED settings.

N1 mean reversion in a non-trending market: H1 ADX(14) < 20, M15 close outside Bollinger(20, 2.5) with
   RSI(14) < 25 (buy) or > 75 (sell); target = EMA20 at the signal, stop 1.5 ATR(M15) beyond the bar's
   extreme, time stop 120 min, London + NY.
N2 New York open momentum: the M15 bar 16:30-16:45 server (US equity open); if its range > 1.5 x the
   previous ATR(M15) and it closes in its outer quarter, trade its direction. Stop beyond the bar's other
   end + 0.1 ATR, target 2R, stop to entry at +1R, one trade a day.
Shared: news +-20 min, spread <= 10% ATR(M15), account rules of round 2 (4%, 5 a day, 20% daily cap).
"""

from __future__ import annotations

from collections import deque

import numpy as np
import pandas as pd

from ..features.indicators import Adx
from .round2 import MAX_MINUTES, NEWS_MIN, SESSIONS_ALL, m15_features
from .sim import Signal
from .strategies import news_mask, session_mask


def h1_adx(h1: pd.DataFrame) -> pd.DataFrame:
    a = Adx(14)
    vals = [a.update(h, l, c) for h, l, c in zip(h1["high"], h1["low"], h1["close"])]
    return pd.DataFrame({"time": pd.to_datetime(h1["time"]) + pd.Timedelta(hours=1),
                         "adx_h1": np.array([np.nan if v is None else v for v in vals], float)})


def bollinger(close: np.ndarray, n: int = 20, k: float = 2.5):
    """Streaming SMA and population std of the last n closes (ddof=0, like MT5 iBands)."""
    buf: deque[float] = deque(maxlen=n)
    mid, up, lo = (np.full(len(close), np.nan) for _ in range(3))
    for i, c in enumerate(close):
        buf.append(c)
        if len(buf) == n:
            m = sum(buf) / n
            sd = (sum((x - m) ** 2 for x in buf) / n) ** 0.5
            mid[i], up[i], lo[i] = m, m + k * sd, m - k * sd
    return mid, up, lo


def build_frame3(m15: pd.DataFrame, h1: pd.DataFrame) -> pd.DataFrame:
    f = m15_features(m15).sort_values("time")
    f = pd.merge_asof(f, h1_adx(h1).sort_values("time"), on="time", direction="backward")
    f["bb_mid"], f["bb_up"], f["bb_lo"] = bollinger(f["close"].to_numpy(float))
    return f.reset_index(drop=True)


def _ok(f, events):
    return session_mask(f["time"], SESSIONS_ALL) & ~news_mask(f["time"], events, NEWS_MIN, NEWS_MIN) & f["atr"].notna().to_numpy()


def n1_mean_reversion(f: pd.DataFrame, events=None) -> list[Signal]:
    ok = _ok(f, events)
    out = []
    for r, good in zip(f.itertuples(index=False), ok):
        if not good or np.isnan(r.adx_h1) or r.adx_h1 >= 20 or np.isnan(r.bb_up) or np.isnan(r.rsi) or np.isnan(r.ema20):
            continue
        if r.close < r.bb_lo and r.rsi < 25 and r.ema20 > r.close:
            out.append(Signal(r.time, 1, (r.close - r.low) + 1.5 * r.atr, r.ema20 - r.close, 120, "N1", atr=r.atr))
        elif r.close > r.bb_up and r.rsi > 75 and r.ema20 < r.close:
            out.append(Signal(r.time, -1, (r.high - r.close) + 1.5 * r.atr, r.close - r.ema20, 120, "N1", atr=r.atr))
    return out


def n2_ny_open(f: pd.DataFrame, events=None) -> list[Signal]:
    news = news_mask(f["time"], events, NEWS_MIN, NEWS_MIN)
    prev_atr = f["atr"].shift(1).to_numpy()
    out = []
    for k, r in enumerate(f.itertuples(index=False)):
        if r.time.hour != 16 or r.time.minute != 45 or news[k] or np.isnan(prev_atr[k]):
            continue   # the 16:30-16:45 bar closes at 16:45
        rng = r.high - r.low
        if rng <= 1.5 * prev_atr[k]:
            continue
        pos = (r.close - r.low) / rng
        if pos >= 0.75:
            sl = (r.close - r.low) + 0.1 * prev_atr[k]
            out.append(Signal(r.time, 1, sl, 2.0 * sl, MAX_MINUTES, "N2", atr=r.atr, be_at_r=1.0))
        elif pos <= 0.25:
            sl = (r.high - r.close) + 0.1 * prev_atr[k]
            out.append(Signal(r.time, -1, sl, 2.0 * sl, MAX_MINUTES, "N2", atr=r.atr, be_at_r=1.0))
    return out


CANDIDATES3 = {"N1_mean_reversion": n1_mean_reversion, "N2_ny_open_momentum": n2_ny_open}
