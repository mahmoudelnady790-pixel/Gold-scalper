"""Market analysis layers (Phase 3), research twin of mql5/Include/GoldScalper/MarketAnalysis.mqh.

Feed closed bars in time order (update_m1 / update_m15 / update_h1), then call view(...).
All times are broker server time. Nothing here looks ahead: swings are confirmed k bars late,
H1 values only change when an H1 bar has closed.
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime

from .indicators import Adx, Ema, Rsi, RollingMedian, Swings, WilderAtr

REGIME_UNKNOWN, REGIME_TREND_UP, REGIME_TREND_DN, REGIME_RANGE, REGIME_HIGH_VOL, REGIME_LOW_VOL = range(6)
REGIME_NAMES = ["UNKNOWN", "TREND_UP", "TREND_DN", "RANGE", "HIGH_VOL", "LOW_VOL"]


@dataclass
class AnalysisParams:
    """Defaults are starting points. Phase 4 may change them only through the experiment log (A13)."""
    ema_fast: int = 20
    ema_slow: int = 50
    adx_n: int = 14
    adx_trend: float = 25.0
    atr_n: int = 14
    rsi_n: int = 14
    vol_median_bars: int = 96        # M15 bars = one trading day
    vol_high: float = 1.8            # ATR(M15) / median ATR(M15)
    vol_low: float = 0.5
    swing_k: int = 2
    asian_window: str = "01:00-09:00"  # server time (UTC+2 winter)
    sr_keep: int = 10


def in_window(t: datetime, window: str) -> bool:
    """Same rule as CServerTime::InWindow: [start, end), wraps past midnight."""
    if len(window) != 11:
        return False
    s = int(window[0:2]) * 60 + int(window[3:5])
    e = int(window[6:8]) * 60 + int(window[9:11])
    m = t.hour * 60 + t.minute
    return (s <= m < e) if s <= e else (m >= s or m < e)


@dataclass
class TfState:
    ema_fast: Ema
    ema_slow: Ema
    atr: WilderAtr
    rsi: Rsi
    close: float | None = None

    def update(self, h, l, c):
        self.ema_fast.update(c)
        self.ema_slow.update(c)
        self.atr.update(h, l, c)
        self.rsi.update(c)
        self.close = c

    def trend_dir(self) -> int:
        f, s, c = self.ema_fast.value, self.ema_slow.value, self.close
        if f is None or s is None:
            return 0
        if c > f > s:
            return 1
        if c < f < s:
            return -1
        return 0


def _tf(p: AnalysisParams) -> TfState:
    return TfState(Ema(p.ema_fast), Ema(p.ema_slow), WilderAtr(p.atr_n), Rsi(p.rsi_n))


@dataclass
class MarketView:
    ready: bool = False
    regime: int = REGIME_UNKNOWN
    trend_dir_h1: int = 0
    trend_dir_h4: int = 0
    adx_h1: float | None = None
    atr_m1: float | None = None
    atr_m15: float | None = None
    vol_ratio: float | None = None
    rsi_m1: float | None = None
    rsi_m15: float | None = None
    structure: int = 0               # +1 last break was up (close above swing high), -1 down
    swing_high: float | None = None
    swing_low: float | None = None
    prev_day_high: float | None = None
    prev_day_low: float | None = None
    asian_high: float | None = None
    asian_low: float | None = None
    sweep_dir: int = 0               # on the last closed M15 bar: +1 bullish sweep (of a low), -1 bearish
    sweep_level: str = ""
    resistance: float | None = None
    support: float | None = None
    spread_points: float = 0.0
    spread_ok: bool = False
    in_session: bool = False
    news_blackout: bool = False

    def as_dict(self):
        d = asdict(self)
        d["regime_name"] = REGIME_NAMES[self.regime]
        return d


class MarketAnalyzer:
    def __init__(self, params: AnalysisParams | None = None):
        p = self.p = params or AnalysisParams()
        self.m1, self.m15, self.h1, self.h4 = _tf(p), _tf(p), _tf(p), _tf(p)
        self.adx_h1 = Adx(p.adx_n)
        self.vol_med = RollingMedian(p.vol_median_bars)
        self.swings = Swings(p.swing_k)
        self.structure = 0
        self.sweep_dir, self.sweep_level = 0, ""
        self._day = None
        self._day_hi = self._day_lo = None
        self.prev_day_high = self.prev_day_low = None
        self._asian_day = None
        self.asian_high = self.asian_low = None
        self._highs: list[float] = []
        self._lows: list[float] = []

    # --- closed-bar updates --------------------------------------------------
    def update_m1(self, t, o, h, l, c):
        self.m1.update(h, l, c)

    def update_h1(self, t, o, h, l, c):
        self.h1.update(h, l, c)
        self.adx_h1.update(h, l, c)

    def update_h4(self, t, o, h, l, c):
        self.h4.update(h, l, c)

    def update_m15(self, t: datetime, o, h, l, c):
        """t = bar open time (server)."""
        self.m15.update(h, l, c)
        if self.m15.atr.value is not None:
            self.vol_med.update(self.m15.atr.value)

        # a new server day: yesterday's range becomes the previous-day level before this bar is judged
        day = t.date()
        if self._day != day:
            if self._day is not None:
                self.prev_day_high, self.prev_day_low = self._day_hi, self._day_lo
            self._day, self._day_hi, self._day_lo = None, None, None

        # sweeps are judged against levels known before this bar
        self.sweep_dir, self.sweep_level = 0, ""
        for name, lvl, side in (
            ("prev_day_high", self.prev_day_high, -1), ("asian_high", self._asian_done_high(t), -1),
            ("swing_high", self.swings.last_high, -1),
            ("prev_day_low", self.prev_day_low, 1), ("asian_low", self._asian_done_low(t), 1),
            ("swing_low", self.swings.last_low, 1),
        ):
            if lvl is None:
                continue
            if side == -1 and h > lvl and c < lvl:
                self.sweep_dir, self.sweep_level = -1, name
                break
            if side == 1 and l < lvl and c > lvl:
                self.sweep_dir, self.sweep_level = 1, name
                break

        # structure: close beyond the last confirmed swing
        if self.swings.last_high is not None and c > self.swings.last_high:
            self.structure = 1
        elif self.swings.last_low is not None and c < self.swings.last_low:
            self.structure = -1

        self.swings.update(h, l)
        if self.swings.new_high:
            self._highs = (self._highs + [self.swings.last_high])[-self.p.sr_keep:]
        if self.swings.new_low:
            self._lows = (self._lows + [self.swings.last_low])[-self.p.sr_keep:]

        if self._day != day:
            self._day, self._day_hi, self._day_lo = day, h, l
        else:
            self._day_hi, self._day_lo = max(self._day_hi, h), min(self._day_lo, l)
        if in_window(t, self.p.asian_window):
            if self._asian_day != day:
                self._asian_day, self.asian_high, self.asian_low = day, h, l
            else:
                self.asian_high, self.asian_low = max(self.asian_high, h), min(self.asian_low, l)

    def _asian_done_high(self, t):
        return self.asian_high if (self._asian_day == t.date() and not in_window(t, self.p.asian_window)) else None

    def _asian_done_low(self, t):
        return self.asian_low if (self._asian_day == t.date() and not in_window(t, self.p.asian_window)) else None

    # --- decision-time view ---------------------------------------------------
    def regime(self) -> tuple[int, float | None]:
        atr, med, adx = self.m15.atr.value, self.vol_med.value, self.adx_h1.value
        if atr is None or med is None or adx is None or med <= 0 or self.h1.ema_slow.value is None:
            return REGIME_UNKNOWN, None
        ratio = atr / med
        if ratio >= self.p.vol_high:
            return REGIME_HIGH_VOL, ratio
        if ratio <= self.p.vol_low:
            return REGIME_LOW_VOL, ratio
        d = self.h1.trend_dir()
        if adx >= self.p.adx_trend and d == 1:
            return REGIME_TREND_UP, ratio
        if adx >= self.p.adx_trend and d == -1:
            return REGIME_TREND_DN, ratio
        return REGIME_RANGE, ratio

    def view(self, now: datetime, price: float, spread_points: float, max_spread_points: float,
             sessions: tuple[str, ...] = (), news_blackout: bool = False) -> MarketView:
        reg, ratio = self.regime()
        res = min((x for x in self._highs if x > price), default=None)
        sup = max((x for x in self._lows if x < price), default=None)
        ready = (reg != REGIME_UNKNOWN and self.m1.atr.value is not None and self.m1.rsi.value is not None
                 and self.h4.ema_slow.value is not None)
        return MarketView(
            ready=ready, regime=reg, trend_dir_h1=self.h1.trend_dir(), trend_dir_h4=self.h4.trend_dir(),
            adx_h1=self.adx_h1.value, atr_m1=self.m1.atr.value, atr_m15=self.m15.atr.value, vol_ratio=ratio,
            rsi_m1=self.m1.rsi.value, rsi_m15=self.m15.rsi.value, structure=self.structure,
            swing_high=self.swings.last_high, swing_low=self.swings.last_low,
            prev_day_high=self.prev_day_high, prev_day_low=self.prev_day_low,
            asian_high=self.asian_high, asian_low=self.asian_low,
            sweep_dir=self.sweep_dir, sweep_level=self.sweep_level, resistance=res, support=sup,
            spread_points=spread_points,
            spread_ok=max_spread_points > 0 and spread_points <= max_spread_points,
            in_session=any(in_window(now, w) for w in sessions if w),
            news_blackout=news_blackout,
        )
