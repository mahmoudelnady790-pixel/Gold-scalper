"""Phase 3 research run: replays the exported bars through the market-analysis engine and
describes what each layer sees. Descriptive only: it does not test a strategy.

usage: python tools/market_profile.py DATA_DIR OUT_DIR [--news PATH_TO_news_events.csv]
DATA_DIR holds bars_M1/M15/H1/H4.parquet from tools/export_mt5_data.py. Times are server time.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from gold_scalper.features.analysis import in_window  # noqa: E402
from gold_scalper.features.driver import views_table  # noqa: E402
from gold_scalper.features.news import in_blackout, load_events  # noqa: E402

SESSIONS = {"asia": "01:00-09:00", "london": "10:00-13:00", "newyork": "15:00-19:00"}
HORIZON = 4  # M15 bars = 1 hour


def load_bars(d: Path) -> dict[str, pd.DataFrame]:
    out = {}
    for tf in ("M1", "M15", "H1", "H4"):
        df = pd.read_parquet(d / f"bars_{tf}.parquet")
        t = df["time"]
        df["time"] = pd.to_datetime(t, unit="s") if np.issubdtype(t.dtype, np.number) else pd.to_datetime(t)
        out[tf] = df[["time", "open", "high", "low", "close"]].sort_values("time").reset_index(drop=True)
    return out


def session_of(t) -> str:
    for name, w in SESSIONS.items():
        if in_window(t, w):
            return name
    return "other"


def profile(v: pd.DataFrame, events=None) -> dict:
    v = v.copy()
    v["year"] = v["time"].dt.year
    v["session"] = v["time"].map(session_of)
    # forward move over the next hour, in $ and in direction-free size (for describing regimes)
    v["fwd"] = v["close"].shift(-HORIZON) - v["close"]
    v["fwd_abs"] = v["fwd"].abs()
    known = v[v["regime_name"] != "UNKNOWN"]

    def share(df, col):
        return (df[col].value_counts(normalize=True).round(3)).to_dict()

    runs = (known["regime"] != known["regime"].shift()).cumsum()
    run_len = known.groupby(runs).size().groupby(known.groupby(runs)["regime_name"].first()).median()

    by_regime = known.groupby("regime_name").agg(
        bars=("close", "size"), fwd_abs_median=("fwd_abs", "median"), fwd_mean=("fwd", "mean"),
        atr_m15_median=("atr_m15", "median")).round(3)

    sweeps = v[v["sweep_dir"] != 0].copy()
    sweeps["fwd_in_dir"] = sweeps["fwd"] * sweeps["sweep_dir"]
    sweep_tbl = sweeps.groupby("sweep_level").agg(
        count=("fwd", "size"), fwd_in_dir_mean=("fwd_in_dir", "mean"),
        fwd_in_dir_median=("fwd_in_dir", "median"), share_positive=("fwd_in_dir", lambda s: (s > 0).mean())).round(3)

    trend = known[known["regime_name"].isin(["TREND_UP", "TREND_DN"])].copy()
    trend["fwd_in_dir"] = trend["fwd"] * np.where(trend["regime_name"] == "TREND_UP", 1, -1)

    out = {
        "m15_bars": int(len(v)), "first": str(v["time"].iloc[0]), "last": str(v["time"].iloc[-1]),
        "unknown_share": round(float((v["regime_name"] == "UNKNOWN").mean()), 4),
        "regime_share": share(known, "regime_name"),
        "regime_share_by_year": {int(y): share(g, "regime_name") for y, g in known.groupby("year")},
        "regime_share_by_session": {s: share(g, "regime_name") for s, g in known.groupby("session")},
        "regime_median_run_m15_bars": {k: float(x) for k, x in run_len.items()},
        "by_regime": by_regime.reset_index().to_dict("records"),
        "trend_regime_fwd_1h_in_dir_mean": round(float(trend["fwd_in_dir"].mean()), 3),
        "sweeps_per_day": round(len(sweeps) / max(1, v["time"].dt.date.nunique()), 2),
        "sweeps": sweep_tbl.reset_index().to_dict("records"),
        "structure_flips": int((v["structure"].diff().fillna(0) != 0).sum()),
    }
    if events is not None:
        sess = v[v["session"].isin(["london", "newyork"])]
        blk = sess["time"].map(lambda t: in_blackout(events, t, 15, 15))
        out["news"] = {"high_impact_usd_events": len(events),
                       "london_ny_bars_in_15m_blackout_share": round(float(blk.mean()), 4)}
    return out


def to_markdown(p: dict) -> str:
    lines = [f"# Phase 3 market profile ({p['first']} .. {p['last']}, server time)", "",
             f"M15 views: {p['m15_bars']}, warm-up (UNKNOWN): {p['unknown_share']:.2%}", "",
             "## Regime share", "", "| regime | share | median run (M15 bars) |", "| --- | --- | --- |"]
    for k, s in sorted(p["regime_share"].items()):
        lines.append(f"| {k} | {s:.1%} | {p['regime_median_run_m15_bars'].get(k, '')} |")
    lines += ["", "## Regime share by year", ""]
    regs = sorted(p["regime_share"])
    lines += ["| year | " + " | ".join(regs) + " |", "| --- " * (len(regs) + 1) + "|"]
    for y, d in p["regime_share_by_year"].items():
        lines.append(f"| {y} | " + " | ".join(f"{d.get(r, 0):.1%}" for r in regs) + " |")
    lines += ["", "## Regime share by session", "", "| session | " + " | ".join(regs) + " |",
              "| --- " * (len(regs) + 1) + "|"]
    for s, d in p["regime_share_by_session"].items():
        lines.append(f"| {s} | " + " | ".join(f"{d.get(r, 0):.1%}" for r in regs) + " |")
    lines += ["", "## Next-hour move by regime ($)", "", "| regime | bars | median abs move | mean move | median ATR(M15) |",
              "| --- | --- | --- | --- | --- |"]
    for r in p["by_regime"]:
        lines.append(f"| {r['regime_name']} | {r['bars']} | {r['fwd_abs_median']} | {r['fwd_mean']} | {r['atr_m15_median']} |")
    lines += ["", f"Trend regimes, mean next-hour move in the trend direction: {p['trend_regime_fwd_1h_in_dir_mean']} $",
              "", f"## Liquidity sweeps ({p['sweeps_per_day']} per day)", "",
              "| level | count | mean next-hour move in sweep direction | median | share positive |",
              "| --- | --- | --- | --- | --- |"]
    for s in p["sweeps"]:
        lines.append(f"| {s['sweep_level']} | {s['count']} | {s['fwd_in_dir_mean']} | {s['fwd_in_dir_median']} | {s['share_positive']:.1%} |")
    lines += ["", f"Structure flips: {p['structure_flips']}"]
    if "news" in p:
        n = p["news"]
        lines += ["", f"News: {n['high_impact_usd_events']} high-impact USD events; "
                      f"{n['london_ny_bars_in_15m_blackout_share']:.1%} of London+NY M15 bars fall in a +-15 min blackout"]
    lines += ["", "Descriptive statistics only, before costs. Not a strategy result."]
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("data_dir", type=Path)
    ap.add_argument("out_dir", type=Path)
    ap.add_argument("--news", type=Path)
    a = ap.parse_args()
    t0 = time.time()
    bars = load_bars(a.data_dir)
    v = views_table(bars)
    events = load_events(a.news) if a.news and a.news.exists() else None
    p = profile(v, events)
    a.out_dir.mkdir(parents=True, exist_ok=True)
    (a.out_dir / "phase3_market_profile.json").write_text(json.dumps(p, indent=2, default=str), encoding="utf-8")
    (a.out_dir / "phase3_market_profile.md").write_text(to_markdown(p), encoding="utf-8")
    v.to_parquet(a.out_dir / "phase3_views_m15.parquet", index=False)
    print(to_markdown(p))
    print(f"done in {time.time() - t0:.0f} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
