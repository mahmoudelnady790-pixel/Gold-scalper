"""Round 4 (plan approved 2026-12-15, "ابدا"): three pre-registered scalping candidates, FIXED settings.

R1 post-news continuation: USD high-impact CPI / NFP / Fed rate decision / PPI / GDP. Five minutes after the
   release, if the move from the release-minute open to the close of minute 5 is larger than 1 ATR(M15),
   trade in its direction. Stop at the middle of that move (sl = |move| / 2), target 1.5R, time stop 30 min,
   bar spread must be back to <= 40 points. The news blackout does not apply to this candidate only.
R2 round-number fade: $10 levels. First touch of a level in the server day by an M5 bar that wicks through it
   and closes back on its starting side (opened above and closed above -> buy; opened below and closed
   below -> sell), if the approach was smaller than 2 ATR(M15) (|open 12 M5 bars earlier - level| < 2 ATR).
   Stop 0.5 ATR beyond the level, target 1R, time stop 45 min, London + NY, news +-20 min blocked.
R3 squeeze breakout on M5: Bollinger(20, 2) width at or below its 10% quantile of the last 5 days (1440 M5
   bars) and ATR(M5, 14) below half its 5-day mean. The box is the last 12 M5 bars (1 hour) at that moment;
   during the next 12 bars the first close outside the box is traded. Stop at the other side of the box,
   target 2R, stop to entry at +1R, time stop 90 min, London + NY, news +-20 min blocked.
Shared: spread <= 10% ATR(M15) for R2/R3, account rules of round 2 (4%, 5 a day, 20% daily cap).
Development data is 2024-2025 only; 2026 is a sealed holdout used once, only for a candidate that passes.
"""

from __future__ import annotations

import csv
import math
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from ..features.indicators import WilderAtr
from .round2 import NEWS_MIN, SESSIONS_ALL, m15_features
from .round3 import bollinger
from .sim import Signal
from .strategies import news_mask, session_mask

KEY_NEWS = ("nonfarm payrolls", "non-farm payrolls", "cpi", "consumer price index", "ppi", "producer price index",
            "fed interest rate decision", "federal funds rate", "fomc statement", "gdp")
HOLDOUT_START = pd.Timestamp("2026-01-01")
R1_SESSION_CLOSE = "23:30"   # the Fed decision is at 21:00 server; the default 21:00 close would end it at once
LEVEL_STEP = 10.0
DAY_BARS_M5 = 288


def load_key_events(path: Path) -> list[datetime]:
    """USD importance-3 events whose name matches KEY_NEWS; one entry per release minute."""
    out = set()
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f, delimiter=";"):
            name = (row.get("name") or "").lower()
            if row["currency"] == "USD" and int(row["importance"]) >= 3 and any(k in name for k in KEY_NEWS):
                out.add(datetime.strptime(row["time_server"], "%Y.%m.%d %H:%M"))
    return sorted(out)


def m5_bars(m1: pd.DataFrame) -> pd.DataFrame:
    """M5 OHLC from M1 (time = bar open)."""
    g = m1.set_index(pd.to_datetime(m1["time"])).resample("5min", label="left", closed="left")
    b = pd.DataFrame({"open": g["open"].first(), "high": g["high"].max(), "low": g["low"].min(),
                      "close": g["close"].last()}).dropna()
    return b.rename_axis("time").reset_index()


def build_ctx(m1: pd.DataFrame, m15: pd.DataFrame, key_events=None) -> dict:
    """Everything the candidates read. Row times are bar CLOSE times (the moment the bar is known)."""
    f15 = m15_features(m15)[["time", "atr"]].sort_values("time")
    m5 = m5_bars(m1)
    m5["time"] = m5["time"] + pd.Timedelta(minutes=5)
    atr5 = WilderAtr(14)
    v = [atr5.update(h, l, c) for h, l, c in zip(m5["high"], m5["low"], m5["close"])]
    m5["atr5"] = np.array([np.nan if x is None else x for x in v], float)
    mid, up, lo = bollinger(m5["close"].to_numpy(float), 20, 2.0)
    m5["bbw"] = up - lo
    m5["bbw_q10"] = m5["bbw"].rolling(5 * DAY_BARS_M5, min_periods=5 * DAY_BARS_M5).quantile(0.10)
    m5["atr5_mean"] = m5["atr5"].rolling(5 * DAY_BARS_M5, min_periods=5 * DAY_BARS_M5).mean()
    m5 = pd.merge_asof(m5.sort_values("time"), f15, on="time", direction="backward")
    m1i = m1[["time", "open", "close"]].copy()
    m1i["time"] = pd.to_datetime(m1i["time"])
    return {"m1": m1i.set_index("time"), "m5": m5.reset_index(drop=True), "f15": f15,
            "key_events": list(key_events or [])}


def r1_post_news(ctx: dict, events=None) -> list[Signal]:
    m1, f15 = ctx["m1"], ctx["f15"]
    at = f15["time"].to_numpy("datetime64[ns]")
    out = []
    for e in ctx["key_events"]:
        e = pd.Timestamp(e)
        last = e + pd.Timedelta(minutes=4)
        if e not in m1.index or last not in m1.index:
            continue
        k = np.searchsorted(at, np.datetime64(e), side="right") - 1      # last M15 closed at or before E
        if k < 0 or np.isnan(f15["atr"].iloc[k]):
            continue
        atr = float(f15["atr"].iloc[k])
        move = float(m1.at[last, "close"] - m1.at[e, "open"])
        if abs(move) <= atr:
            continue
        sl = abs(move) / 2
        out.append(Signal(e + pd.Timedelta(minutes=5), 1 if move > 0 else -1, sl, 1.5 * sl, 30, "R1",
                          atr=0.0, max_spread_pts=40))
    return out


def _ok5(m5, events):
    return session_mask(m5["time"], SESSIONS_ALL) & ~news_mask(m5["time"], events, NEWS_MIN, NEWS_MIN) & m5["atr"].notna().to_numpy()


def r2_round_fade(ctx: dict, events=None) -> list[Signal]:
    m5 = ctx["m5"]
    ok = _ok5(m5, events)
    o, h, l, c = (m5[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    atr = m5["atr"].to_numpy(float)
    day = (m5["time"] - pd.Timedelta(minutes=5)).dt.normalize().to_numpy()
    touched: set = set()
    cur = None
    out = []
    for i in range(len(m5)):
        if day[i] != cur:
            cur, touched = day[i], set()
        levels = [LEVEL_STEP * k for k in range(math.ceil(l[i] / LEVEL_STEP), math.floor(h[i] / LEVEL_STEP) + 1)]
        new = [x for x in levels if x not in touched]
        touched.update(levels)
        if len(levels) != 1 or not new or not ok[i] or i < 12 or np.isnan(atr[i]):
            continue
        lv = levels[0]
        if abs(o[i - 12] - lv) >= 2 * atr[i]:
            continue
        if o[i] > lv and c[i] > lv:
            sl = (c[i] - lv) + 0.5 * atr[i]
            out.append(Signal(m5["time"].iloc[i], 1, sl, sl, 45, "R2", atr=atr[i]))
        elif o[i] < lv and c[i] < lv:
            sl = (lv - c[i]) + 0.5 * atr[i]
            out.append(Signal(m5["time"].iloc[i], -1, sl, sl, 45, "R2", atr=atr[i]))
    return out


def r3_squeeze(ctx: dict, events=None) -> list[Signal]:
    m5 = ctx["m5"]
    ok = _ok5(m5, events)
    h, l, c = (m5[x].to_numpy(float) for x in ("high", "low", "close"))
    atr = m5["atr"].to_numpy(float)
    sq = ((m5["bbw"] <= m5["bbw_q10"]) & (m5["atr5"] < 0.5 * m5["atr5_mean"])).to_numpy()
    out = []
    armed_until, box_hi, box_lo = -1, 0.0, 0.0
    for i in range(len(m5)):
        if i <= armed_until:
            d = 1 if c[i] > box_hi else (-1 if c[i] < box_lo else 0)
            if d:
                armed_until = -1
                if ok[i] and not np.isnan(atr[i]):
                    sl = c[i] - box_lo if d == 1 else box_hi - c[i]
                    out.append(Signal(m5["time"].iloc[i], d, sl, 2.0 * sl, 90, "R3", atr=atr[i], be_at_r=1.0))
            continue
        if sq[i] and i >= 11:
            box_hi, box_lo = float(h[i - 11:i + 1].max()), float(l[i - 11:i + 1].min())
            armed_until = i + 12
    return out


CANDIDATES4 = {"R1_post_news": r1_post_news, "R2_round_fade": r2_round_fade, "R3_squeeze_breakout": r3_squeeze}
SESSION_CLOSE4 = {"R1_post_news": R1_SESSION_CLOSE}
