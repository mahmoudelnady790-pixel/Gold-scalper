import numpy as np
import pandas as pd

from gold_scalper.data import quality as Q

POINT = 0.01


def make_ticks():
    # Mon 2026-12-07 10:00 server time, one tick per second for 30 minutes, spread 0.30
    t0 = pd.Timestamp("2026-12-07 10:00:00")
    times = [t0 + pd.Timedelta(seconds=i) for i in range(1800)]
    # a 20-minute gap (intraday) and a weekend gap
    times += [times[-1] + pd.Timedelta(minutes=20) + pd.Timedelta(seconds=i) for i in range(60)]
    times += [pd.Timestamp("2026-12-14 01:05:00") + pd.Timedelta(seconds=i) for i in range(60)]
    ms = (pd.DatetimeIndex(times) - pd.Timestamp(0)) // pd.Timedelta("1ms")
    bid = np.full(len(ms), 3700.00)
    ask = bid + 0.30
    return pd.DataFrame({"time_msc": ms, "bid": bid, "ask": ask, "flags": 6})


def test_tick_quality_counts_and_gaps():
    q = Q.tick_quality(make_ticks(), POINT)
    assert q["ticks"] == 1920
    assert q["duplicate_timestamps"] == 0
    assert q["out_of_order"] == 0
    assert q["crossed_quotes_bid_gt_ask"] == 0
    assert q["intraday_gaps"] == 1
    assert q["weekend_or_holiday_gaps"] == 1
    assert round(q["spread_points_max"]) == 30


def test_tick_quality_flags_bad_quotes():
    df = make_ticks()
    df.loc[5, "bid"] = df.loc[5, "ask"] + 1
    df.loc[6, "time_msc"] = df.loc[4, "time_msc"]
    q = Q.tick_quality(df, POINT)
    assert q["crossed_quotes_bid_gt_ask"] == 1
    assert q["out_of_order"] >= 1


def test_spread_by_hour():
    s = Q.spread_by_hour(make_ticks(), POINT)
    assert s.loc[10, "median"] == 30.0
    assert int(s["ticks"].sum()) == 1920


def make_m1():
    t = pd.date_range("2026-12-07 10:00", periods=120, freq="min")
    close = 3700 + np.arange(120) * 0.1
    df = pd.DataFrame({"time": (t - pd.Timestamp(0)) // pd.Timedelta("1s"), "open": close - 0.05, "high": close + 0.5,
                       "low": close - 0.5, "close": close, "tick_volume": 10, "spread": 30, "real_volume": 0})
    return df.drop(index=[50, 51, 52]).reset_index(drop=True)


def test_missing_m1_bars():
    m = Q.missing_m1_bars(make_m1())
    assert m["missing_minutes_intraday"] == 3
    assert m["gaps"] == 1


def test_true_range_and_profile():
    prof = Q.m1_profile_by_hour(make_m1())
    assert set(prof.index) == {10, 11}
    assert prof.loc[10, "tr_median_usd"] >= 1.0  # high-low is 1.0 per bar


def test_daily_range():
    d = Q.daily_ranges(make_m1())
    assert len(d) == 1
    assert d["range_usd"].iloc[0] > 12  # 120 minutes of +0.1 drift plus bar ranges


def test_report_builder_without_mt5(tmp_path):
    import importlib.util
    from pathlib import Path

    spec = importlib.util.spec_from_file_location("exp", Path(__file__).resolve().parents[1] / "tools" / "export_mt5_data.py")
    exp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(exp)
    make_m1().to_parquet(tmp_path / "bars_M1.parquet", index=False)
    (tmp_path / "ticks").mkdir()
    make_ticks().to_parquet(tmp_path / "ticks" / "ticks_2026-12.parquet", index=False)
    cov = {"bars": {"M1": {"bars": 117}}, "ticks_by_month": {"2026-12": 1920}}
    r = exp.build_report(tmp_path, POINT, cov, {"symbol": "TEST"})
    assert (tmp_path / "report" / "phase2_data_report.md").exists()
    assert r["tick_quality_last_3_months"]["ticks"] == 1920
    assert r["m1_missing"]["missing_minutes_intraday"] == 3
