"""Builds the deterministic Python/MQL5 parity fixture (Phase 3).

Writes tests/fixtures/parity_{m15,h1,h4}.csv (synthetic bars, M15 is also fed as M1) and
parity_expected.csv (the Python view after every M15 bar). Copy all four files to
<MT5 data folder>/MQL5/Files/GoldScalper/fixtures/ and run Scripts/GoldScalper/Tests/RunTests.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from gold_scalper.features.driver import VIEW_COLUMNS, views_table  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "tests" / "fixtures"


def synthetic_m15(n: int = 1600, seed: int = 7) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    t = pd.date_range("2026-01-05 00:00", periods=n, freq="15min")
    # volatility regimes: calm, normal, spike, trend up, trend down
    vol = np.ones(n) * 1.5
    vol[300:500] = 0.4
    vol[800:860] = 6.0
    drift = np.zeros(n)
    drift[1000:1250] = 0.6
    drift[1300:1500] = -0.6
    close = np.round(2600 + np.cumsum(drift + rng.normal(0, vol)), 2)
    open_ = np.round(np.concatenate([[2600.0], close[:-1]]), 2)
    wick = np.abs(rng.normal(0, vol)) + 0.05
    high = np.round(np.maximum(open_, close) + wick, 2)
    low = np.round(np.minimum(open_, close) - np.abs(rng.normal(0, vol)) - 0.05, 2)
    return pd.DataFrame({"time": t, "open": open_, "high": high, "low": low, "close": close})


def resample(m15: pd.DataFrame, rule: str) -> pd.DataFrame:
    r = m15.set_index("time").resample(rule, label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last"}).dropna().reset_index()
    return r


def build():
    m15 = synthetic_m15()
    bars = {"M15": m15, "M1": m15, "H1": resample(m15, "1h"), "H4": resample(m15, "4h")}
    exp = views_table(bars)
    return bars, exp


def write(bars, exp):
    OUT.mkdir(parents=True, exist_ok=True)
    fmt = "%Y.%m.%d %H:%M"
    for tf in ("M15", "H1", "H4"):
        df = bars[tf].copy()
        df["time"] = df["time"].dt.strftime(fmt)
        df.to_csv(OUT / f"parity_{tf.lower()}.csv", sep=";", index=False, float_format="%.2f", lineterminator="\r\n")
    e = exp[["time"] + VIEW_COLUMNS].copy()
    e["time"] = pd.to_datetime(e["time"]).dt.strftime(fmt)
    e.to_csv(OUT / "parity_expected.csv", sep=";", index=False, float_format="%.8f", na_rep="", lineterminator="\r\n")


if __name__ == "__main__":
    b, e = build()
    write(b, e)
    print(f"{len(e)} expected rows; regimes: {e['regime_name'].value_counts().to_dict()}")
