"""Replay closed bars through MarketAnalyzer in the same order the EA sees them.

A bar becomes known when it closes (open time + timeframe). Bars that close at the same moment are
fed higher timeframe first (H4, H1, M15, M1), exactly as GoldScalper.mq5 OnTick does.
"""

from __future__ import annotations

import heapq
from datetime import timedelta

import pandas as pd

from .analysis import AnalysisParams, MarketAnalyzer, REGIME_NAMES

TF_MINUTES = {"H4": 240, "H1": 60, "M15": 15, "M1": 1}
TF_ORDER = {"H4": 0, "H1": 1, "M15": 2, "M1": 3}


def _stream(tf: str, df: pd.DataFrame):
    t = list(pd.to_datetime(df["time"]).dt.to_pydatetime())
    o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    step = timedelta(minutes=TF_MINUTES[tf])
    for i in range(len(t)):
        yield t[i] + step, TF_ORDER[tf], i, tf, t[i], o[i], h[i], l[i], c[i]


def _events(bars: dict[str, pd.DataFrame]):
    return heapq.merge(*(_stream(tf, df) for tf, df in bars.items()))


def replay(bars: dict[str, pd.DataFrame], params: AnalysisParams | None = None):
    """Yields (close_time, analyzer) after every M15 bar. bars: tf -> DataFrame[time, open, high, low, close]."""
    a = MarketAnalyzer(params)
    upd = {"M1": a.update_m1, "M15": a.update_m15, "H1": a.update_h1, "H4": a.update_h4}
    for close_t, _, _, tf, t, o, h, l, c in _events(bars):
        upd[tf](t, o, h, l, c)
        if tf == "M15":
            yield close_t, c, a


VIEW_COLUMNS = ["regime", "trend_dir_h1", "trend_dir_h4", "adx_h1", "atr_m1", "atr_m15", "vol_ratio", "rsi_m1",
                "rsi_m15", "structure", "swing_high", "swing_low", "prev_day_high", "prev_day_low", "asian_high",
                "asian_low", "sweep_dir", "sweep_level", "resistance", "support"]


def views_table(bars: dict[str, pd.DataFrame], params: AnalysisParams | None = None) -> pd.DataFrame:
    rows = []
    for close_t, price, a in replay(bars, params):
        v = a.view(close_t, price, 0.0, 0.0).as_dict()
        rows.append({"time": close_t, "close": price, **{k: v[k] for k in VIEW_COLUMNS}})
    df = pd.DataFrame(rows)
    if not df.empty:
        df["regime_name"] = df["regime"].map(lambda r: REGIME_NAMES[r])
    return df
