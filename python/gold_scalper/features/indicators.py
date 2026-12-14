"""Streaming indicators, one closed bar at a time.

Each class mirrors a class in mql5/Include/GoldScalper/Indicators.mqh with the same seeding rules,
so the live EA and the offline research produce the same numbers (checked by the parity test).
`value` is None (MQL5: EMPTY_VALUE) until the indicator is ready.
"""

from __future__ import annotations

from collections import deque


class Ema:
    """EMA seeded with the simple average of the first n inputs; alpha = 2 / (n + 1)."""

    def __init__(self, n: int):
        self.n, self.alpha = n, 2.0 / (n + 1)
        self._count, self._sum, self.value = 0, 0.0, None

    def update(self, x: float):
        self._count += 1
        if self.value is None:
            self._sum += x
            if self._count == self.n:
                self.value = self._sum / self.n
        else:
            self.value = self.value + self.alpha * (x - self.value)
        return self.value


class WilderAtr:
    """Average true range with Wilder smoothing, seeded with the mean of the first n true ranges."""

    def __init__(self, n: int):
        self.n = n
        self._prev_close = None
        self._count, self._sum, self.value = 0, 0.0, None

    def update(self, high: float, low: float, close: float):
        tr = high - low if self._prev_close is None else max(high, self._prev_close) - min(low, self._prev_close)
        self._prev_close = close
        self._count += 1
        if self.value is None:
            self._sum += tr
            if self._count == self.n:
                self.value = self._sum / self.n
        else:
            self.value = (self.value * (self.n - 1) + tr) / self.n
        return self.value


class Rsi:
    """Wilder RSI. Seed: mean gain and loss of the first n changes."""

    def __init__(self, n: int):
        self.n = n
        self._prev = None
        self._count, self._g, self._l = 0, 0.0, 0.0
        self.value = None

    def update(self, close: float):
        if self._prev is None:
            self._prev = close
            return None
        ch = close - self._prev
        self._prev = close
        gain, loss = max(ch, 0.0), max(-ch, 0.0)
        self._count += 1
        if self._count <= self.n:
            self._g += gain
            self._l += loss
            if self._count < self.n:
                return None
            self._g /= self.n
            self._l /= self.n
        else:
            self._g = (self._g * (self.n - 1) + gain) / self.n
            self._l = (self._l * (self.n - 1) + loss) / self.n
        self.value = 100.0 if self._l == 0 else 100.0 - 100.0 / (1.0 + self._g / self._l)
        return self.value


class Adx:
    """Wilder ADX. +DM/-DM/TR are Wilder sums over n bars; ADX = mean of first n DX, then Wilder average.
    Ready after 2n bars (the first bar only provides the previous close/high/low)."""

    def __init__(self, n: int):
        self.n = n
        self._prev = None  # (high, low, close)
        self._count = 0
        self._tr = self._pdm = self._mdm = 0.0
        self._dx_count, self._dx_sum = 0, 0.0
        self.value = None
        self.plus_di = self.minus_di = None

    def update(self, high: float, low: float, close: float):
        if self._prev is None:
            self._prev = (high, low, close)
            return None
        ph, pl, pc = self._prev
        self._prev = (high, low, close)
        up, dn = high - ph, pl - low
        pdm = up if (up > dn and up > 0) else 0.0
        mdm = dn if (dn > up and dn > 0) else 0.0
        tr = max(high, pc) - min(low, pc)
        n = self.n
        self._count += 1
        if self._count <= n:
            self._tr += tr
            self._pdm += pdm
            self._mdm += mdm
            if self._count < n:
                return None
        else:
            self._tr = self._tr - self._tr / n + tr
            self._pdm = self._pdm - self._pdm / n + pdm
            self._mdm = self._mdm - self._mdm / n + mdm
        if self._tr <= 0:
            return self.value
        self.plus_di = 100.0 * self._pdm / self._tr
        self.minus_di = 100.0 * self._mdm / self._tr
        s = self.plus_di + self.minus_di
        dx = 0.0 if s == 0 else 100.0 * abs(self.plus_di - self.minus_di) / s
        if self.value is None:
            self._dx_count += 1
            self._dx_sum += dx
            if self._dx_count == n:
                self.value = self._dx_sum / n
        else:
            self.value = (self.value * (n - 1) + dx) / n
        return self.value


class RollingMedian:
    """Median of the last n values (lower-middle average for even n, like numpy.median)."""

    def __init__(self, n: int):
        self.n = n
        self._buf: deque[float] = deque(maxlen=n)
        self.value = None

    def update(self, x: float):
        self._buf.append(x)
        if len(self._buf) == self.n:
            s = sorted(self._buf)
            m = self.n // 2
            self.value = s[m] if self.n % 2 else (s[m - 1] + s[m]) / 2.0
        return self.value


class Swings:
    """Fractal swings: bar i is a swing high if its high is strictly above the k bars on each side.
    A swing is confirmed k bars after it happens, so it never uses future data at decision time."""

    def __init__(self, k: int = 2):
        self.k = k
        self._highs: deque[float] = deque(maxlen=2 * k + 1)
        self._lows: deque[float] = deque(maxlen=2 * k + 1)
        self.last_high = None
        self.last_low = None
        self.new_high = self.new_low = False

    def update(self, high: float, low: float):
        self._highs.append(high)
        self._lows.append(low)
        self.new_high = self.new_low = False
        if len(self._highs) < 2 * self.k + 1:
            return
        h, lo, c = list(self._highs), list(self._lows), self.k
        if all(h[c] > h[i] for i in range(len(h)) if i != c):
            self.last_high, self.new_high = h[c], True
        if all(lo[c] < lo[i] for i in range(len(lo)) if i != c):
            self.last_low, self.new_low = lo[c], True
