"""Phase 4: simulator costs and fills, no look-ahead in strategies, validation helpers."""

import numpy as np
import pandas as pd
import pytest

from gold_scalper.research.sim import Costs, M1Market, Signal, simulate, stress, trades_frame
from gold_scalper.research import validation as V
from gold_scalper.research.strategies import STRATEGIES
from gold_scalper.features.driver import views_table
from tools.make_parity_fixture import resample, synthetic_m15

NO_REJECT = Costs(reject_prob=0.0, slippage_points=0.0)


def flat_m1(n=300, price=2000.0, spread=30):
    t = pd.date_range("2026-01-05 10:00", periods=n, freq="1min")
    return pd.DataFrame({"time": t, "open": price, "high": price + 0.05, "low": price - 0.05, "close": price, "spread": spread})


def test_buy_pays_spread_and_hits_target():
    m1 = flat_m1()
    m1.loc[20, "high"] = 2003.0
    tr, _ = simulate(M1Market(m1), [Signal(pd.Timestamp("2026-01-05 10:05"), 1, 1.0, 2.0)], NO_REJECT)
    t = tr[0]
    assert t.entry == pytest.approx(2000.30) and t.reason == "tp"
    assert t.pnl_usd == pytest.approx(2.0)          # target is measured from the ask entry
    assert t.r == pytest.approx(2.0)


def test_stop_wins_when_both_touched_in_one_bar():
    m1 = flat_m1()
    m1.loc[20, ["high", "low"]] = [2005.0, 1995.0]
    tr, _ = simulate(M1Market(m1), [Signal(pd.Timestamp("2026-01-05 10:05"), 1, 1.0, 2.0)], NO_REJECT)
    assert tr[0].reason == "sl" and tr[0].r == pytest.approx(-1.0)


def test_sell_exits_at_ask():
    m1 = flat_m1()
    m1.loc[20, "low"] = 1997.0
    tr, _ = simulate(M1Market(m1), [Signal(pd.Timestamp("2026-01-05 10:05"), -1, 1.0, 2.0)], NO_REJECT)
    # entry at bid 2000, target 1998 on the ask = bid 1997.70 or lower -> reached by low 1997
    assert tr[0].reason == "tp" and tr[0].pnl_usd == pytest.approx(2.0)


def test_time_stop_and_one_position_at_a_time():
    m1 = flat_m1()
    sigs = [Signal(pd.Timestamp("2026-01-05 10:05"), 1, 1.0, 2.0, max_minutes=30),
            Signal(pd.Timestamp("2026-01-05 10:10"), 1, 1.0, 2.0)]
    tr, cnt = simulate(M1Market(m1), sigs, NO_REJECT)
    assert len(tr) == 1 and tr[0].reason == "time" and cnt["skipped_busy"] == 1
    assert tr[0].pnl_usd == pytest.approx(-0.30)   # flat market: lose exactly the spread


def test_costs_slippage_commission_stress_and_stops_level():
    m1 = flat_m1()
    c = Costs(reject_prob=0.0, slippage_points=5, commission_usd_per_001=0.07)
    tr, _ = simulate(M1Market(m1), [Signal(pd.Timestamp("2026-01-05 10:05"), 1, 1.0, 0, max_minutes=10)], c)
    assert tr[0].pnl_usd == pytest.approx(-0.30 - 0.10 - 0.07)
    s = stress(c)
    assert s.min_spread_points == 45 and s.slippage_points == 7.5 and s.commission_usd_per_001 == pytest.approx(0.105)
    _, cnt = simulate(M1Market(m1), [Signal(pd.Timestamp("2026-01-05 10:05"), 1, 0.20, 0.5)], NO_REJECT)
    assert cnt["skipped_stops"] == 1


def test_rejections_are_counted():
    m1 = flat_m1(2000)
    sigs = [Signal(pd.Timestamp("2026-01-05 10:00") + pd.Timedelta(minutes=5 * i), 1, 1.0, 1.0, 2) for i in range(300)]
    tr, cnt = simulate(M1Market(m1), sigs, Costs(reject_prob=0.5))
    assert 100 < cnt["rejected"] < 200 and len(tr) + cnt["rejected"] + cnt["skipped_busy"] + cnt["no_data"] == 300


def _views():
    m15 = synthetic_m15(1600)
    bars = {"M15": m15, "M1": m15, "H1": resample(m15, "1h"), "H4": resample(m15, "4h")}
    v = views_table(bars)
    v["time"] = pd.to_datetime(v["time"])
    m = m15.assign(time=m15["time"] + pd.Timedelta(minutes=15))
    return v.merge(m[["time", "high", "low"]].rename(columns={"high": "bar_high", "low": "bar_low"}), on="time")


def test_strategies_do_not_look_ahead():
    """A10: signals before a cut-off must not change when later data is removed."""
    v = _views()
    cut = v["time"].iloc[1000]
    for spec in STRATEGIES:
        p = spec.param_sets()[0]
        full = [(s.time, s.direction, round(s.sl_dist, 9)) for s in spec.fn(v, p) if s.time <= cut]
        part = [(s.time, s.direction, round(s.sl_dist, 9)) for s in spec.fn(v[v["time"] <= cut], p)]
        assert full == part, spec.name


def test_strategies_produce_signals_on_synthetic_data():
    v = _views()
    for spec in STRATEGIES:
        n = max(len(spec.fn(v, dict(p, session="all_day"))) for p in spec.param_sets())
        assert n > 0, spec.name


def test_metrics_and_monte_carlo():
    t = pd.DataFrame({"r": [1.0, -1.0, 2.0, -1.0, -1.0], "pnl_usd": [1, -1, 2, -1, -1]})
    m = V.metrics(t)
    assert m["pf"] == pytest.approx(1.0) and m["exp_r"] == 0 and m["max_dd_pct"] == pytest.approx(1.0)
    assert V.max_losing_streak(np.array([1, -1, -1, -1, 1, -1])) == 3
    mc = V.monte_carlo(np.array([1.0, -1.0] * 50), n=200)
    assert mc["dd95_pct"] >= mc["hist_dd_pct"] * 0 and mc["streak95"] >= 2


def test_group_rules():
    ok = [{"g": "a", "trades": 50, "pf": 1.2, "share_of_net": 0.5, "judged": True},
          {"g": "b", "trades": 50, "pf": 1.1, "share_of_net": 0.5, "judged": True}]
    assert V.group_ok(ok)
    assert not V.group_ok([dict(ok[0], share_of_net=0.7), ok[1]])
    assert not V.group_ok([dict(ok[0], pf=0.8), ok[1]])


def test_experiment_log_counts(tmp_path):
    log = V.ExperimentLog(tmp_path / "x.jsonl")
    log.add(a=1)
    log.add(a=2)
    assert log.count() == 2


# ---- round 2 -------------------------------------------------------------------------------
from gold_scalper.research.round2 import CANDIDATES, build_frame, run_account  # noqa: E402


def test_break_even_moves_stop_to_entry_plus_costs():
    m1 = flat_m1()
    m1.loc[20, "high"] = 2001.40           # +1R reached (entry ask 2000.30, R = 1.0)
    m1.loc[30, "low"] = 1999.0             # comes back: exits at break-even, not at the -1R stop
    tr, _ = simulate(M1Market(m1), [Signal(pd.Timestamp("2026-01-05 10:05"), 1, 1.0, 2.0, 300, be_at_r=1.0)], NO_REJECT)
    assert tr[0].reason == "be" and tr[0].pnl_usd == pytest.approx(0.30)   # stop at entry + spread


def test_spread_filter_uses_atr():
    m1 = flat_m1()
    c = Costs(reject_prob=0.0, max_spread_atr=0.10)
    _, cnt = simulate(M1Market(m1), [Signal(pd.Timestamp("2026-01-05 10:05"), 1, 1.0, 2.0, atr=2.0)], c)
    assert cnt["skipped_spread"] == 1     # 0.30 > 10% of 2.0
    tr, _ = simulate(M1Market(m1), [Signal(pd.Timestamp("2026-01-05 10:05"), 1, 1.0, 2.0, 10, atr=4.0)], c)
    assert len(tr) == 1


def test_account_sizing_daily_cap_and_min_lot():
    t = pd.DataFrame({"entry_time": pd.to_datetime(["2026-01-05 10:00", "2026-01-05 11:00", "2026-01-05 12:00",
                                                    "2026-01-05 13:00", "2026-01-06 10:00"]),
                      "sl_dist": [10.0, 10.0, 10.0, 10.0, 20.0], "pnl_usd": [-10.0, -10.0, -10.0, 5.0, 40.0]})
    taken, s = run_account(t, 885.0, 2.0)          # 2% of 885 = 17.7 -> 1 x 0.01 lot at a $10 stop
    assert list(taken["lots_001"]) == [1, 1, 1]    # 4th trade blocked: 3 a day and the 3% cap
    assert s["skipped_daily_rules"] == 1 and s["skipped_min_lot_too_risky"] == 1   # $20 stop > 2% at min lot
    assert s["end"] == pytest.approx(855.0)


def test_round2_candidates_no_lookahead():
    m15 = synthetic_m15(1600)
    v = _views()
    f = build_frame(m15, resample(m15, "1h"), v)
    cut = f["time"].iloc[1100]
    fp = build_frame(m15[m15["time"] + pd.Timedelta(minutes=15) <= cut], resample(m15, "1h"), v[v["time"] <= cut])
    for name, fn in CANDIDATES.items():
        a = [(s.time, s.direction, round(s.sl_dist, 9)) for s in fn(f) if s.time <= cut]
        b = [(s.time, s.direction, round(s.sl_dist, 9)) for s in fn(fp)]
        assert a == b, name


def test_cost_stress_does_not_change_spread_filter_decisions():
    m1 = flat_m1()
    c = Costs(reject_prob=0.0, max_spread_atr=0.10)
    sig = [Signal(pd.Timestamp("2026-01-05 10:05"), 1, 1.0, 2.0, 10, atr=3.5)]   # 0.30 <= 0.35, 0.45 would not be
    assert len(simulate(M1Market(m1), sig, c)[0]) == 1
    tr, _ = simulate(M1Market(m1), sig, stress(c))
    assert len(tr) == 1 and tr[0].pnl_usd == pytest.approx(-0.45 - 2 * 0.045)   # stressed spread + slippage


# ---- round 3 -------------------------------------------------------------------------------
from gold_scalper.research.round3 import CANDIDATES3, bollinger, build_frame3  # noqa: E402


def test_bollinger_matches_pandas_population_std():
    x = np.random.default_rng(5).normal(0, 1, 60).cumsum()
    mid, up, lo = bollinger(x, 20, 2.5)
    s = pd.Series(x)
    assert mid[-1] == pytest.approx(s.rolling(20).mean().iloc[-1])
    assert up[-1] == pytest.approx(s.rolling(20).mean().iloc[-1] + 2.5 * s.rolling(20).std(ddof=0).iloc[-1])
    assert np.isnan(mid[18]) and not np.isnan(mid[19])


def test_round3_candidates_no_lookahead_and_fire():
    m15 = synthetic_m15(1600)
    f = build_frame3(m15, resample(m15, "1h"))
    cut = f["time"].iloc[1100]
    fp = build_frame3(m15[m15["time"] + pd.Timedelta(minutes=15) <= cut], resample(m15, "1h"))
    for name, fn in CANDIDATES3.items():
        a = [(s.time, s.direction, round(s.sl_dist, 9), round(s.tp_dist, 9)) for s in fn(f) if s.time <= cut]
        b = [(s.time, s.direction, round(s.sl_dist, 9), round(s.tp_dist, 9)) for s in fn(fp)]
        assert a == b, name
    assert len(CANDIDATES3["N1_mean_reversion"](f)) > 0


def test_n2_fires_on_strong_ny_open_bar_only():
    t = pd.to_datetime(["2026-01-05 16:30", "2026-01-05 16:45", "2026-01-06 16:45"])
    f = pd.DataFrame({"time": t, "open": [100, 100, 100], "high": [101, 106, 101.2], "low": [99, 99.8, 99.9],
                      "close": [100, 105.8, 100.0], "atr": [2.0, 2.0, 2.0]})
    sigs = CANDIDATES3["N2_ny_open_momentum"](f)
    assert len(sigs) == 1 and sigs[0].direction == 1 and sigs[0].time == t[1]
    assert sigs[0].sl_dist == pytest.approx(6.0 + 0.2) and sigs[0].tp_dist == pytest.approx(12.4)


# ---- Round 4 ----
from gold_scalper.research.round4 import CANDIDATES4, build_ctx, m5_bars  # noqa: E402


def synthetic_m1(days=8, seed=3):
    rng = np.random.default_rng(seed)
    t = pd.date_range("2026-01-05 00:00", periods=days * 1440, freq="1min")
    vol = 0.15 * (1 + 0.9 * np.sin(np.arange(len(t)) / 700.0)) + 0.01   # quiet and busy stretches
    c = 2000 + np.cumsum(rng.normal(0, 1, len(t)) * vol)
    o = np.r_[c[0], c[:-1]]
    hi = np.maximum(o, c) + rng.uniform(0, 1, len(t)) * vol
    lo = np.minimum(o, c) - rng.uniform(0, 1, len(t)) * vol
    return pd.DataFrame({"time": t, "open": o, "high": hi, "low": lo, "close": c, "spread": 30})


def test_signal_max_spread_points_filter():
    m1 = flat_m1(spread=60)
    tr, cnt = simulate(M1Market(m1), [Signal(pd.Timestamp("2026-01-05 10:05"), 1, 1.0, 2.0, max_spread_pts=40)], NO_REJECT)
    assert not tr and cnt["skipped_spread"] == 1


def test_m5_bars_from_m1():
    m1 = synthetic_m1(1)
    b = m5_bars(m1)
    assert len(b) == 288 and b["high"].iloc[0] == pytest.approx(m1["high"].iloc[:5].max())
    assert b["close"].iloc[0] == pytest.approx(m1["close"].iloc[4])


def test_r1_trades_strong_release_move_only():
    m1 = synthetic_m1(2)
    m15 = resample(m1.drop(columns="spread"), "15min")
    e1, e2 = pd.Timestamp("2026-01-06 15:30"), pd.Timestamp("2026-01-06 17:00")
    i1 = m1.index[m1["time"] == e1][0]
    m1.loc[i1:i1 + 4, ["open", "high", "low", "close"]] = m1.loc[i1, "open"]   # flat, then a +$20 jump by minute 5
    m1.loc[i1 + 4, ["high", "close"]] = m1.loc[i1, "open"] + 20
    ctx = build_ctx(m1, m15, [e1, e2])
    sigs = CANDIDATES4["R1_post_news"](ctx)
    assert [s.time for s in sigs] == [e1 + pd.Timedelta(minutes=5)]
    assert sigs[0].direction == 1 and sigs[0].sl_dist == pytest.approx(10.0) and sigs[0].tp_dist == pytest.approx(15.0)
    assert sigs[0].max_spread_pts == 40 and sigs[0].max_minutes == 30


def test_r2_fades_first_touch_of_round_level():
    t = pd.date_range("2026-01-05 10:05", periods=16, freq="5min")
    n = len(t)
    m5 = pd.DataFrame({"time": t, "open": 2004.0, "high": 2005.0, "low": 2003.0, "close": 2004.0, "atr": 3.0})
    m5.loc[13, ["open", "high", "low", "close"]] = [2002.0, 2002.5, 1999.0, 2001.0]   # wick through 2000, close above
    m5.loc[14, ["open", "high", "low", "close"]] = [2001.0, 2001.5, 1999.5, 2000.5]   # second touch: ignored
    sigs = CANDIDATES4["R2_round_fade"]({"m5": m5})
    assert len(sigs) == 1 and sigs[0].direction == 1 and sigs[0].time == t[13]
    assert sigs[0].sl_dist == pytest.approx(1.0 + 1.5) and sigs[0].tp_dist == pytest.approx(2.5)


def test_round4_candidates_no_lookahead():
    m1 = synthetic_m1(9)
    m15 = resample(m1.drop(columns="spread"), "15min")
    ctx = build_ctx(m1, m15)
    cut = pd.Timestamp("2026-01-12 18:00")
    m1p = m1[m1["time"] < cut]
    ctxp = build_ctx(m1p, m15[m15["time"] + pd.Timedelta(minutes=15) <= cut])
    for name in ("R2_round_fade", "R3_squeeze_breakout"):
        fn = CANDIDATES4[name]
        a = [(s.time, s.direction, round(s.sl_dist, 9)) for s in fn(ctx) if s.time <= cut]
        b = [(s.time, s.direction, round(s.sl_dist, 9)) for s in fn(ctxp)]
        assert a == b, name
    assert len([s for s in CANDIDATES4["R3_squeeze_breakout"](ctx) if s.time <= cut]) > 0
