"""Phase 3: indicators, analysis layers, news and tick stats."""

from datetime import datetime

import numpy as np
import pandas as pd
import pytest

from gold_scalper.features.analysis import (REGIME_HIGH_VOL, REGIME_UNKNOWN, AnalysisParams, MarketAnalyzer,
                                            in_window)
from gold_scalper.features.indicators import Adx, Ema, Rsi, RollingMedian, Swings, WilderAtr
from gold_scalper.features.news import in_blackout, load_events
from gold_scalper.features.ticks import TickStats

rng = np.random.default_rng(1)
CLOSE = 2600 + np.cumsum(rng.normal(0, 1, 300))
HIGH = CLOSE + np.abs(rng.normal(0, 0.5, 300))
LOW = CLOSE - np.abs(rng.normal(0, 0.5, 300))


def test_ema_matches_pandas_after_sma_seed():
    e = Ema(20)
    out = [e.update(x) for x in CLOSE]
    assert out[18] is None and out[19] == pytest.approx(CLOSE[:20].mean())
    s = pd.Series(np.concatenate([[CLOSE[:20].mean()], CLOSE[20:]])).ewm(span=20, adjust=False).mean()
    assert out[-1] == pytest.approx(s.iloc[-1])


def test_atr_wilder_reference():
    a = WilderAtr(14)
    out = [a.update(h, l, c) for h, l, c in zip(HIGH, LOW, CLOSE)]
    pc = np.concatenate([[np.nan], CLOSE[:-1]])
    tr = np.where(np.isnan(pc), HIGH - LOW, np.maximum(HIGH, pc) - np.minimum(LOW, pc))
    ref = tr[:14].mean()
    for x in tr[14:]:
        ref = (ref * 13 + x) / 14
    assert out[13] == pytest.approx(tr[:14].mean()) and out[-1] == pytest.approx(ref)


def test_rsi_bounds_and_extremes():
    r = Rsi(14)
    vals = [r.update(x) for x in CLOSE]
    assert vals[13] is None and vals[14] is not None
    assert all(0 <= v <= 100 for v in vals if v is not None)
    up = Rsi(14)
    for x in range(30):
        up.update(float(x))
    assert up.value == 100.0


def test_adx_ready_after_2n_and_high_in_trend():
    a = Adx(14)
    out = [a.update(100 + i + 0.5, 100 + i - 0.5, 100 + i) for i in range(40)]
    assert out[26] is None and out[27] is not None   # 2n bars in total (the first only seeds)
    assert a.value > 90 and a.plus_di > a.minus_di


def test_rolling_median_even_window():
    m = RollingMedian(4)
    for x in (5, 1, 3):
        assert m.update(x) is None
    assert m.update(10) == 4.0
    assert m.update(0) == 2.0  # window 1,3,10,0


def test_swings_confirm_late_and_never_peek():
    s = Swings(2)
    highs = [1, 2, 5, 2, 1, 1]
    seen = []
    for h in highs:
        s.update(h, h - 1)
        seen.append(s.last_high)
    assert seen[:4] == [None] * 4      # the peak at index 2 is unknown until index 4
    assert seen[4] == 5


def test_in_window_matches_server_time_rule():
    assert in_window(datetime(2026, 1, 5, 10, 0), "10:00-13:00")
    assert not in_window(datetime(2026, 1, 5, 13, 0), "10:00-13:00")
    assert in_window(datetime(2026, 1, 5, 23, 30), "22:00-02:00")
    assert in_window(datetime(2026, 1, 5, 1, 0), "22:00-02:00")
    assert not in_window(datetime(2026, 1, 5, 1, 0), "bad")


def _m15(a, t, o, h, l, c):
    a.update_m15(datetime.fromisoformat(t), o, h, l, c)


def test_sweep_of_previous_day_high_and_structure():
    a = MarketAnalyzer()
    _m15(a, "2026-01-05 10:00", 100, 110, 95, 105)   # day 1: high 110
    _m15(a, "2026-01-06 10:00", 105, 112, 104, 108)  # wick above 110, close back below? no: 108 < 110 -> sweep
    assert a.prev_day_high == 110 and a.sweep_dir == -1 and a.sweep_level == "prev_day_high"
    _m15(a, "2026-01-06 10:15", 108, 109, 101, 102)
    assert a.sweep_dir == 0


def test_asian_range_only_used_after_window():
    a = MarketAnalyzer()
    _m15(a, "2026-01-05 02:00", 100, 101, 99, 100)
    _m15(a, "2026-01-05 08:45", 100, 102, 99.5, 101)   # still inside Asia: no sweep of asian high possible
    assert a.sweep_dir == 0 and a.asian_high == 102
    _m15(a, "2026-01-05 09:00", 101, 103, 100.5, 101.5)  # after Asia: wick above 102, close below
    assert a.sweep_dir == -1 and a.sweep_level == "asian_high"


def test_regime_unknown_until_warm_then_high_vol_on_spike():
    a = MarketAnalyzer(AnalysisParams(vol_median_bars=10))
    assert a.regime()[0] == REGIME_UNKNOWN
    t = pd.Timestamp("2026-01-05")
    for i in range(80):
        a.update_h1(t, 0, 100 + i + 1, 100 + i - 1, 100 + i)
    for i in range(40):
        a.update_m15(t + pd.Timedelta(minutes=15 * i), 100, 101, 99, 100)
    for i in range(3):
        a.update_m15(t + pd.Timedelta(minutes=15 * (40 + i)), 100, 130, 70, 100)
    assert a.regime()[0] == REGIME_HIGH_VOL


def test_news_blackout(tmp_path):
    f = tmp_path / "news.csv"
    f.write_text("time_server;currency;importance;name\n2026.01.09 15:30;USD;3;Non-Farm Payrolls\n"
                 "2026.01.09 12:00;USD;2;minor\n2026.01.09 11:00;EUR;3;ECB\n", encoding="utf-8")
    ev = load_events(f)
    assert ev == [datetime(2026, 1, 9, 15, 30)]
    assert in_blackout(ev, datetime(2026, 1, 9, 15, 20), 15, 15)
    assert in_blackout(ev, datetime(2026, 1, 9, 15, 40), 15, 15)
    assert not in_blackout(ev, datetime(2026, 1, 9, 15, 50), 15, 15)
    assert not in_blackout(ev, datetime(2026, 1, 9, 15, 30), 0, 0)


def test_tick_stats_rate_and_imbalance():
    s = TickStats(n=4)
    for i, bid in enumerate([1.0, 1.1, 1.2, 1.2, 1.1, 1.3]):
        s.update(i * 1000, bid)
    assert s.rate_per_min == 6
    assert s.imbalance == pytest.approx((1 + 1 - 1 + 1) / 4)
    s.update(70_000, 1.3)
    assert s.rate_per_min == 1   # ticks older than 60 s are dropped
