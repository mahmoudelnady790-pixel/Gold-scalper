"""Phase 2: export gold ticks and bars from the logged-in MT5 demo terminal to Parquet,
then write a data-quality and market-profile report.

Read-only: sends no orders, takes no login or password, refuses real accounts.
Windows + `pip install MetaTrader5 pandas pyarrow numpy`.

Usage:
  python -I tools/export_mt5_data.py SYMBOL START END OUT_DIR
  e.g. python -I tools/export_mt5_data.py XAUUSD.vx 2024-01-01 2026-12-14 ..\\data

Writes:
  OUT_DIR/bars_<TF>.parquet               time (server), open, high, low, close, tick_volume, spread, real_volume
  OUT_DIR/ticks/ticks_YYYY-MM.parquet     time_msc (server), bid, ask, flags
  OUT_DIR/report/phase2_data_report.json  coverage, quality, spread and volatility by hour
  OUT_DIR/report/phase2_data_report.md    the same, readable
Timestamps are broker server time as MT5 returns it (no conversion).
"""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from gold_scalper.data import quality as Q  # noqa: E402

TIMEFRAMES = ("M1", "M15", "H1", "H4")


def month_starts(start: datetime, end: datetime):
    cur = datetime(start.year, start.month, 1)
    while cur < end:
        nxt = datetime(cur.year + (cur.month == 12), cur.month % 12 + 1, 1)
        yield max(cur, start), min(nxt, end)
        cur = nxt


def export(mt5, symbol: str, start: datetime, end: datetime, out: Path) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    (out / "ticks").mkdir(exist_ok=True)
    coverage = {"bars": {}, "ticks_by_month": {}}

    for tf in TIMEFRAMES:
        rates = mt5.copy_rates_range(symbol, getattr(mt5, f"TIMEFRAME_{tf}"), start, end)
        if rates is None or len(rates) == 0:
            coverage["bars"][tf] = {"bars": 0, "error": str(mt5.last_error())}
            continue
        df = pd.DataFrame(rates)
        df.to_parquet(out / f"bars_{tf}.parquet", index=False)
        coverage["bars"][tf] = {
            "bars": int(len(df)),
            "first": str(pd.to_datetime(df["time"].iloc[0], unit="s")),
            "last": str(pd.to_datetime(df["time"].iloc[-1], unit="s")),
        }
        print(f"{tf}: {len(df)} bars")

    for a, b in month_starts(start, end):
        ticks = mt5.copy_ticks_range(symbol, a, b, mt5.COPY_TICKS_ALL)
        key = a.strftime("%Y-%m")
        if ticks is None or len(ticks) == 0:
            coverage["ticks_by_month"][key] = 0
            continue
        df = pd.DataFrame(ticks)[["time_msc", "bid", "ask", "flags"]]
        df.to_parquet(out / "ticks" / f"ticks_{key}.parquet", index=False)
        coverage["ticks_by_month"][key] = int(len(df))
        print(f"ticks {key}: {len(df)}")
    return coverage


def build_report(out: Path, point: float, coverage: dict, spec: dict) -> dict:
    report = {"generated": datetime.now().isoformat(timespec="seconds"), "symbol_spec": spec, "coverage": coverage}

    m1_path = out / "bars_M1.parquet"
    if m1_path.exists():
        m1 = pd.read_parquet(m1_path)
        report["m1_missing"] = Q.missing_m1_bars(m1)
        prof = Q.m1_profile_by_hour(m1)
        report["m1_true_range_by_server_hour"] = prof.reset_index().to_dict("records")
        dr = Q.daily_ranges(m1)
        dr.index = pd.to_datetime(dr.index)
        by_year = dr.groupby(dr.index.year)["range_usd"].agg(["count", "median", "mean", "max"]).round(2)
        report["daily_range_by_year"] = by_year.reset_index(names="year").to_dict("records")

    files = sorted((out / "ticks").glob("ticks_*.parquet"))
    if files:
        recent = pd.concat([pd.read_parquet(f) for f in files[-3:]], ignore_index=True)  # last 3 months for the profile
        report["tick_quality_last_3_months"] = Q.tick_quality(recent, point)
        report["spread_points_by_server_hour_last_3_months"] = Q.spread_by_hour(recent, point).reset_index().to_dict("records")

    (out / "report").mkdir(exist_ok=True)
    (out / "report" / "phase2_data_report.json").write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    (out / "report" / "phase2_data_report.md").write_text(to_markdown(report), encoding="utf-8")
    return report


def _table(rows: list[dict]) -> str:
    if not rows:
        return "(no data)\n"
    cols = list(rows[0].keys())
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    lines += ["| " + " | ".join(str(r[c]) for c in cols) + " |" for r in rows]
    return "\n".join(lines) + "\n"


def to_markdown(r: dict) -> str:
    md = [f"# Phase 2 data report\n\nGenerated {r['generated']} (server-time data).\n"]
    md.append("## Coverage\n")
    md.append(_table([{"timeframe": k, **v} for k, v in r["coverage"]["bars"].items()]))
    md.append("\nTicks per month:\n\n" + _table([{"month": k, "ticks": v} for k, v in r["coverage"]["ticks_by_month"].items()]))
    if "m1_missing" in r:
        md.append(f"\nM1 missing minutes inside trading stretches: {r['m1_missing']}\n")
        md.append("\n## Daily range by year (USD)\n\n" + _table(r["daily_range_by_year"]))
        md.append("\n## One-minute true range by server hour (USD)\n\n" + _table(r["m1_true_range_by_server_hour"]))
    if "tick_quality_last_3_months" in r:
        tq = dict(r["tick_quality_last_3_months"])
        md.append("\n## Tick quality, last 3 months\n\n```\n" + json.dumps(tq, indent=2, default=str) + "\n```\n")
        md.append("\n## Spread by server hour, last 3 months (points)\n\n" + _table(r["spread_points_by_server_hour_last_3_months"]))
    return "".join(md)


def main() -> int:
    if len(sys.argv) != 5:
        print(__doc__)
        return 1
    symbol, start, end, out = sys.argv[1], datetime.fromisoformat(sys.argv[2]), datetime.fromisoformat(sys.argv[3]), Path(sys.argv[4])
    import MetaTrader5 as mt5  # type: ignore

    if not mt5.initialize():
        print("Cannot attach to MT5 (open it and log in to the demo first):", mt5.last_error())
        return 2
    try:
        acc = mt5.account_info()
        if acc is None or acc.trade_mode == mt5.ACCOUNT_TRADE_MODE_REAL:
            print("REFUSED: no account or real account. Demo only.")
            return 3
        if not mt5.symbol_select(symbol, True):
            print("Symbol not available:", symbol)
            return 4
        s = mt5.symbol_info(symbol)
        spec = {"symbol": symbol, "point": s.point, "digits": s.digits, "server": acc.server}
        coverage = export(mt5, symbol, start, end, out)
    finally:
        mt5.shutdown()
    build_report(out, spec["point"], coverage, spec)
    print("Report:", out / "report" / "phase2_data_report.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
