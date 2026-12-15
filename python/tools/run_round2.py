"""Round 2 screening run on history (cent-account plan). Pre-registered, fixed settings, no grid.

usage: python tools/run_round2.py DATA_DIR OUT_DIR --views phase3_views_m15.parquet [--news news_events.csv]
       [--log reports/phase4/experiment_log.jsonl] [--commission 0] [--start-units 885]
History 2024-2026 was already seen in round 1, so this is screening only. The real verdict is the forward demo.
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
from gold_scalper.features.news import load_events  # noqa: E402
from gold_scalper.research import validation as V  # noqa: E402
from gold_scalper.research.round2 import (CANDIDATES, NEWS_MIN, SESSIONS_ALL, BE_AT_R, MAX_MINUTES, RR,  # noqa: E402
                                          build_frame, run_account)
from gold_scalper.research.round3 import CANDIDATES3, build_frame3  # noqa: E402
from gold_scalper.research.round4 import (CANDIDATES4, HOLDOUT_START, SESSION_CLOSE4, build_ctx,  # noqa: E402
                                          load_key_events)
from gold_scalper.research.sim import Costs, M1Market, Signal, simulate, stress, trades_frame  # noqa: E402
from gold_scalper.research.strategies import news_mask, session_mask  # noqa: E402
from tools.market_profile import load_bars, session_of  # noqa: E402


def in_period(times, period):
    t = pd.to_datetime(pd.Series(times))
    if period == "dev":
        return (t < HOLDOUT_START).to_numpy()
    if period == "holdout":
        return (t >= HOLDOUT_START).to_numpy()
    return np.ones(len(t), bool)


def random_entry(f, market, costs, n, pool, events, seeds=10, period="all"):
    """A12: random time (in session, outside news) and random side, with exits drawn from the candidate's own
    signals (stop, target, time stop, break-even), same costs."""
    ok = session_mask(f["time"], SESSIONS_ALL) & ~news_mask(f["time"], events, NEWS_MIN, NEWS_MIN) & f["atr"].notna().to_numpy()
    ok &= in_period(f["time"], period)
    cand = f[ok].reset_index(drop=True)
    exps = []
    for sd in range(seeds):
        rng = np.random.default_rng(200 + sd)
        pick = np.sort(rng.choice(len(cand), size=min(n * 3, len(cand)), replace=False))
        tmpl = rng.integers(0, len(pool), size=len(pick))
        sigs = [Signal(cand["time"][i], int(rng.choice([-1, 1])), pool[j].sl_dist, pool[j].tp_dist, pool[j].max_minutes,
                       "random", atr=float(cand["atr"][i]), be_at_r=pool[j].be_at_r) for i, j in zip(pick, tmpl)]
        tr, _ = simulate(market, sigs, costs, seed=sd)
        df = trades_frame(tr).head(n)
        exps.append(float(df["r"].mean()) if len(df) else 0.0)
    return exps


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("data_dir", type=Path)
    ap.add_argument("out_dir", type=Path)
    ap.add_argument("--views", type=Path, required=True)
    ap.add_argument("--news", type=Path)
    ap.add_argument("--log", type=Path)
    ap.add_argument("--commission", type=float, default=0.0)
    ap.add_argument("--start-units", type=float, default=885.0)
    ap.add_argument("--round", type=int, default=2, choices=[2, 3, 4])
    ap.add_argument("--period", default="all", choices=["all", "dev", "holdout"],
                    help="round 4: dev = 2024-2025 only; holdout = 2026 only (sealed, run once)")
    a = ap.parse_args()
    t0 = time.time()
    out = a.out_dir
    out.mkdir(parents=True, exist_ok=True)
    log = V.ExperimentLog(a.log or out / "experiment_log.jsonl")
    bars = load_bars(a.data_dir)
    views = pd.read_parquet(a.views)
    f = build_frame(bars["M15"], bars["H1"], views)
    cands = CANDIDATES
    if a.round == 3:
        # round 3 reads its own features; regime labels still come from the Phase 3 views (reporting only)
        f = build_frame3(bars["M15"], bars["H1"]).merge(f[["time", "regime_name"]], on="time", how="left")
        cands = CANDIDATES3
    events = load_events(a.news) if a.news and a.news.exists() else None
    ctx = None
    if a.round == 4:
        cands = CANDIDATES4
        key = load_key_events(a.news) if a.news and a.news.exists() else []
        ctx = build_ctx(bars["M1"], bars["M15"], key)
        # round 4 uses the real M1 bar spread (bar minimum, floored at 30 points by Costs)
        raw_m1 = pd.read_parquet(a.data_dir / "bars_M1.parquet")
        if "spread" in raw_m1:
            t = raw_m1["time"]
            raw_m1["time"] = pd.to_datetime(t, unit="s") if np.issubdtype(t.dtype, np.number) else pd.to_datetime(t)
            bars["M1"] = bars["M1"].merge(raw_m1[["time", "spread"]], on="time", how="left")
        print(f"round 4 key news releases {len(key)}, M5 rows {len(ctx['m5'])}, period {a.period}, "
              f"M1 spread column {'yes' if 'spread' in bars['M1'] else 'NO'}")
    market = M1Market(bars["M1"])
    costs = Costs(commission_usd_per_001=a.commission, max_spread_atr=0.10)
    extra = (f"H1 trend up/down share {(f.h1_trend == 1).mean():.1%}/{(f.h1_trend == -1).mean():.1%}" if "h1_trend" in f
             else f"H1 ADX<20 share {(f.adx_h1 < 20).mean():.1%}")
    print(f"loaded in {time.time() - t0:.0f} s; M15 rows {len(f)}, {extra}, news {len(events or [])}")

    regime_tab = f[["time", "regime_name"]].sort_values("time")
    report = {"round": a.round, "period": a.period, "costs": costs.__dict__, "start_units": a.start_units, "candidates": {}}
    for name, fn in cands.items():
        sigs = fn(ctx if ctx is not None else f, events)
        keep = in_period([s.time for s in sigs], a.period) if sigs else []
        sigs = [s for s, k in zip(sigs, keep) if k]
        sc = SESSION_CLOSE4.get(name, "21:00")
        tr, cnt = simulate(market, sigs, costs, session_close=sc)
        raw = trades_frame(tr)
        if raw.empty:
            report["candidates"][name] = {"signals": len(sigs), "counts": cnt, "verdict": "no trades"}
            continue
        acc = {}
        # user choice 2026-12-15: 4% per trade, 20% daily loss cap, max 5 entries a day;
        # 1% and 2% shown for comparison with a 3x daily cap
        for rp in (1.0, 2.0, 4.0):
            taken, summ = run_account(raw, a.start_units, rp, daily_loss_pct=20.0 if rp == 4.0 else 3 * rp,
                                      max_trades_day=5 if rp == 4.0 else 3)
            acc[str(rp)] = summ
            if rp == 4.0:
                t = taken
        if t.empty:
            t = raw.copy()
        t = t.sort_values("signal_time").reset_index(drop=True)
        t["regime"] = pd.merge_asof(t[["signal_time"]].rename(columns={"signal_time": "time"}).astype("datetime64[ns]"),
                                    regime_tab.astype({"time": "datetime64[ns]"}), on="time", direction="backward")["regime_name"].to_numpy()
        t["year"] = pd.to_datetime(t["signal_time"]).dt.year
        t["session"] = pd.to_datetime(t["signal_time"]).map(session_of)
        t["quarter"] = pd.to_datetime(t["signal_time"]).dt.to_period("Q").astype(str)
        m = V.metrics(t)
        tr_st, _ = simulate(market, sigs, stress(costs), session_close=sc, seed=7)
        tr_bs, _ = simulate(market, sigs, costs, session_close=sc, seed=7)
        m_st, m_bs = V.metrics(trades_frame(tr_st)), V.metrics(trades_frame(tr_bs))
        q = t.groupby("quarter")["r"].mean()
        wf_pos = float((q > 0).mean())
        mc = V.monte_carlo(t["r"].to_numpy())
        groups = {c: V.group_table(t, c) for c in ("regime", "year", "session")}
        rnd = random_entry(f, market, costs, len(t), sigs, events, period=a.period)
        beats = sum(m["exp_r"] > x for x in rnd)
        A = {
            "A1_pf_gt_1.3": m["pf"] > 1.3,
            "A2_expectancy_gt_0": m["exp_r"] > 0,
            "A3_trades_ge_200": m["trades"] >= 200,
            "A4_cost_stress": m_st["pf"] > 1.0 and m_st["exp_r"] > 0,
            "A5_dd_le_10pct_at_0.5pct": m["max_dd_pct"] <= 10,
            "A6_mc_dd95_le_15pct_and_1.5x": mc["dd95_pct"] <= 15 and mc["dd95_pct"] <= 1.5 * max(mc["hist_dd_pct"], 1e-9),
            "A8_quarters_70pct_positive": wf_pos >= 0.7,
            "A9_regime_year_session": all(V.group_ok(g) for g in groups.values()),
            "A12_beats_9_of_10_random": beats >= 9,
        }
        res = {"signals": len(sigs), "counts": cnt, "metrics": m, "same_seed_base": m_bs, "cost_stress": m_st,
               "quarters": {k: round(float(v), 3) for k, v in q.items()}, "quarters_positive": wf_pos, "monte_carlo": mc,
               "groups": groups, "random_entry_exp_r": rnd, "beats_random": beats, "account": acc,
               "exit_reasons": t["reason"].value_counts().to_dict(), "mean_sl_usd": float(t["sl_dist"].mean()),
               "acceptance": A, "passed_screening": all(A.values())}
        report["candidates"][name] = res
        log.add(phase=4, stage=f"round{a.round}_screen_{a.period}", strategy=name, params=f"fixed (round{a.round}.py)", metrics=m,
                stress=m_st, acceptance=A, beats_random=beats, account=acc)
        t.to_parquet(out / f"trades_{name}.parquet", index=False)
        print(f"== {name}: {m['trades']} trades PF {m['pf']:.2f} exp {m['exp_r']:.3f}R passed={res['passed_screening']}")
    report["trials_logged_total"] = log.count()
    report["runtime_s"] = round(time.time() - t0)
    sfx = f"_{a.period}" if a.round == 4 else ""
    (out / f"round{a.round}{sfx}_results.json").write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    md = to_markdown(report)
    (out / f"round{a.round}{sfx}_results.md").write_text(md, encoding="utf-8")
    print(md)
    return 0


def to_markdown(r: dict) -> str:
    L = [f"# Round {r.get('round', 2)} screening, period {r.get('period', 'all')}", "",
         f"Start {r['start_units']} units (cents, or $ on the standard mirror). Trials logged in total: "
         f"{r['trials_logged_total']}. Runtime {r['runtime_s']} s.", ""]
    for name, s in r["candidates"].items():
        L += [f"## {name}", ""]
        if "metrics" not in s:
            L += [f"{s.get('verdict')} (signals {s['signals']}, counts {s['counts']})", ""]
            continue
        m, b, st = s["metrics"], s["same_seed_base"], s["cost_stress"]
        L += [f"Signals {s['signals']}; sim counts {s['counts']}", "",
              "| | trades | PF | exp R | exp $/0.01 lot | win | max DD % at 0.5% |", "| --- | --- | --- | --- | --- | --- | --- |"]
        for k, x in (("taken (daily rules, 4%)", m), ("all signals, base", b), ("all signals, +50% costs", st)):
            L.append(f"| {k} | {x['trades']} | {x['pf']:.2f} | {x['exp_r']:.3f} | {x['exp_usd_001']:.3f} | {x['win_rate']:.2f} | {x['max_dd_pct']:.2f} |")
        mc = s["monte_carlo"]
        L += ["", "Quarters exp R: " + ", ".join(f"{k}:{v:+.2f}" for k, v in s["quarters"].items()) +
              f" -> positive {s['quarters_positive']:.0%}",
              f"Monte Carlo DD95 {mc['dd95_pct']:.2f}% (hist {mc['hist_dd_pct']:.2f}%), losing streak95 {mc['streak95']:.0f}",
              f"Random entry exp R: {', '.join(f'{x:+.3f}' for x in s['random_entry_exp_r'])} -> beats {s['beats_random']}/10",
              f"Mean stop ${s['mean_sl_usd']:.2f}; exits {s['exit_reasons']}", ""]
        for c, rows in s["groups"].items():
            L.append(f"By {c}: " + "; ".join(f"{x[c]} n={x['trades']} PF={x['pf']}" for x in rows))
        L += ["", "| account risk/trade | end | return % | max DD % | trades | skipped: min lot too risky | skipped: daily rules |",
              "| --- | --- | --- | --- | --- | --- | --- |"]
        for rp, x in s["account"].items():
            L.append(f"| {rp}% | {x['end']:.0f} | {x['return_pct']:.1f} | {x['max_dd_pct']:.1f} | {x['trades']} | "
                     f"{x['skipped_min_lot_too_risky']} | {x['skipped_daily_rules']} |")
        L += ["", "| criterion | pass |", "| --- | --- |"] + [f"| {k} | {'yes' if v else 'NO'} |" for k, v in s["acceptance"].items()]
        L += ["", f"**Passed screening: {'YES' if s['passed_screening'] else 'NO'}**", ""]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    raise SystemExit(main())
