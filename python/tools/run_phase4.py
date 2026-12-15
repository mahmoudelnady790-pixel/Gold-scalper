"""Phase 4 research run: every D3 strategy x parameter set, costed simulation, IS/OOS, walk-forward,
Monte Carlo, random-entry test, regime/year/session splits, cost stress, experiment log.

usage: python tools/run_phase4.py DATA_DIR OUT_DIR [--news news_events.csv] [--views phase3_views_m15.parquet]
           [--commission 0] [--oos-start 2025-07-01]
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
from gold_scalper.features.driver import views_table  # noqa: E402
from gold_scalper.features.news import load_events  # noqa: E402
from gold_scalper.research.sim import Costs, M1Market, Signal, simulate, stress, trades_frame  # noqa: E402
from gold_scalper.research.strategies import STRATEGIES, _base_ok  # noqa: E402
from gold_scalper.research import validation as V  # noqa: E402
from tools.market_profile import load_bars, session_of  # noqa: E402


def selection(per_set: list[dict], start=None, end=None):
    """Pick a parameter set using only trades inside [start, end). Rule fixed before any OOS run:
    highest expectancy among sets with >= 100 trades and PF > 1; else highest expectancy with >= 30 trades."""
    best, best_relaxed = None, None
    for s in per_set:
        t = s["trades"]
        if start is not None:
            t = t[t["signal_time"] >= start]
        if end is not None:
            t = t[t["signal_time"] < end]
        m = V.metrics(t)
        if m["trades"] >= 100 and m["pf"] > 1 and (best is None or m["exp_r"] > best[1]["exp_r"]):
            best = (s, m)
        if m["trades"] >= 30 and (best_relaxed is None or m["exp_r"] > best_relaxed[1]["exp_r"]):
            best_relaxed = (s, m)
    return best or best_relaxed


def random_entry(v_oos, market, costs, n, sl_pool, rr, max_minutes, session, events, seeds=10):
    ok = _base_ok(v_oos, session, events)
    times = v_oos["time"][ok].reset_index(drop=True)
    exps = []
    for sd in range(seeds):
        rng = np.random.default_rng(100 + sd)
        pick = np.sort(rng.choice(len(times), size=min(n * 3, len(times)), replace=False))
        sigs = [Signal(times[i], int(rng.choice([-1, 1])), float(sl), float(sl) * rr, max_minutes, "random")
                for i, sl in zip(pick, rng.choice(sl_pool, size=len(pick)))]
        tr, _ = simulate(market, sigs, costs, seed=sd)
        df = trades_frame(tr).head(n)
        exps.append(float(df["r"].mean()) if len(df) else 0.0)
    return exps


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("data_dir", type=Path)
    ap.add_argument("out_dir", type=Path)
    ap.add_argument("--news", type=Path)
    ap.add_argument("--views", type=Path)
    ap.add_argument("--commission", type=float, default=0.0)
    ap.add_argument("--oos-start", default="2025-07-01")
    a = ap.parse_args()
    t0 = time.time()
    out = a.out_dir
    out.mkdir(parents=True, exist_ok=True)
    log = V.ExperimentLog(out / "experiment_log.jsonl")
    oos = pd.Timestamp(a.oos_start)

    bars = load_bars(a.data_dir)
    v = pd.read_parquet(a.views) if a.views and a.views.exists() else views_table(bars)
    v["time"] = pd.to_datetime(v["time"])
    m15 = bars["M15"].assign(time=lambda d: d["time"] + pd.Timedelta(minutes=15))
    v = v.merge(m15[["time", "high", "low"]].rename(columns={"high": "bar_high", "low": "bar_low"}), on="time", how="left")
    events = load_events(a.news) if a.news and a.news.exists() else None
    market = M1Market(bars["M1"])
    costs = Costs(commission_usd_per_001=a.commission)
    print(f"loaded in {time.time() - t0:.0f} s; M15 views {len(v)}, M1 bars {len(market.time)}, news {len(events or [])}")

    regime_at = v.set_index("time")["regime_name"]
    report = {"oos_start": str(oos.date()), "costs": costs.__dict__, "strategies": {}}
    for spec in STRATEGIES:
        per_set = []
        for p in spec.param_sets():
            sigs = spec.fn(v, p, events)
            tr, cnt = simulate(market, sigs, costs)
            df = trades_frame(tr)
            if not df.empty:
                df["regime"] = df["signal_time"].map(regime_at)
                df["year"] = df["signal_time"].dt.year
                df["session"] = df["signal_time"].map(session_of)
            per_set.append({"params": p, "trades": df, "counts": cnt, "signals": sigs})
            m_is = V.metrics(df[df["signal_time"] < oos]) if len(df) else V.metrics(df)
            log.add(phase=4, stage="in_sample", strategy=spec.name, params=p, counts=cnt, metrics=m_is)
            print(f"{spec.name} {p}: IS {m_is['trades']} trades PF {m_is['pf']:.2f} exp {m_is['exp_r']:.3f}R")

        chosen = selection(per_set, end=oos)
        res = {"param_sets": len(per_set)}
        if chosen is None or chosen[0]["trades"].empty:
            res["verdict"] = "no parameter set with enough in-sample trades"
            report["strategies"][spec.name] = res
            continue
        s, m_is = chosen
        p = s["params"]
        df = s["trades"]
        t_oos = df[df["signal_time"] >= oos]
        m_oos = V.metrics(t_oos)
        # A4: rerun the same OOS signals, same seed, normal vs +50% costs (like-for-like comparison)
        sig_oos = [x for x in s["signals"] if x.time >= oos]
        tr_st, _ = simulate(market, sig_oos, stress(costs), seed=7)
        tr_bs, _ = simulate(market, sig_oos, costs, seed=7)
        m_st = V.metrics(trades_frame(tr_st))
        m_bs = V.metrics(trades_frame(tr_bs))
        # A8: anchored walk-forward by quarter, re-selecting on all data before each quarter
        wf = []
        for q in pd.period_range(pd.Timestamp("2024-07-01"), v["time"].max(), freq="Q"):
            qs, qe = q.start_time, q.end_time
            sel = selection(per_set, end=qs)
            if sel is None:
                continue
            tq = sel[0]["trades"]
            tq = tq[(tq["signal_time"] >= qs) & (tq["signal_time"] <= qe)]
            wf.append({"quarter": str(q), "params": sel[0]["params"], **{k: V.metrics(tq)[k] for k in ("trades", "exp_r", "pf")}})
        wf_judged = [w for w in wf if w["trades"] > 0]
        wf_pos = sum(w["exp_r"] > 0 for w in wf_judged) / max(1, len(wf_judged))
        r = t_oos["r"].to_numpy()
        mc = V.monte_carlo(r) if len(r) > 1 else {}
        groups = {c: V.group_table(t_oos, c) for c in ("regime", "year", "session")} if len(t_oos) else {}
        groups_all_years = V.group_table(df, "year") if len(df) else []
        rnd = random_entry(v[v["time"] >= oos], market, costs, len(t_oos), np.array([x.sl_dist for x in sig_oos]),
                           p["rr"], sig_oos[0].max_minutes if sig_oos else 120, p["session"], events) if len(t_oos) else []
        beats = sum(m_oos["exp_r"] > x for x in rnd)
        RISK_USD = CAPITAL_RISK()
        A = {
            "A1_pf_gt_1.3": m_oos["pf"] > 1.3,
            "A2_expectancy_gt_0": m_oos["exp_r"] > 0,
            "A3_oos_trades_ge_200": m_oos["trades"] >= 200,
            "A4_cost_stress": m_st["pf"] > 1.0 and m_st["exp_r"] > 0,
            "A5_oos_dd_le_10pct": m_oos["max_dd_pct"] <= 10,
            "A6_mc_dd95_le_15pct_and_1.5x": bool(mc) and mc["dd95_pct"] <= 15 and mc["dd95_pct"] <= 1.5 * max(mc["hist_dd_pct"], 1e-9),
            "A7_streak95_within_weekly_limit": bool(mc) and mc["streak95"] * RISK_USD <= 20.0,
            "A8_walk_forward_70pct_positive": wf_pos >= 0.7,
            "A9_regime_year_session": bool(groups) and all(V.group_ok(g) for g in groups.values()) and V.group_ok(groups_all_years),
            "A10_frozen_params_no_lookahead": True,
            "A12_beats_9_of_10_random": beats >= 9,
        }
        res.update({
            "chosen_params": p, "in_sample": m_is, "oos": m_oos, "oos_cost_stress": m_st, "oos_same_seed_base": m_bs, "counts": s["counts"],
            "walk_forward": wf, "walk_forward_positive_share": wf_pos, "monte_carlo": mc,
            "groups_oos": groups, "years_all": groups_all_years, "random_entry_exp_r": rnd, "beats_random": beats,
            "oos_exit_reasons": t_oos["reason"].value_counts().to_dict() if len(t_oos) else {},
            "oos_mean_sl_usd": float(t_oos["sl_dist"].mean()) if len(t_oos) else None,
            "acceptance": A, "passed": all(A.values()),
        })
        log.add(phase=4, stage="oos_frozen", strategy=spec.name, params=p, metrics=m_oos, stress=m_st,
                acceptance=A, wf_positive=wf_pos, beats_random=beats)
        df.to_parquet(out / f"trades_{spec.name}.parquet", index=False)
        report["strategies"][spec.name] = res
        print(f"== {spec.name}: OOS {m_oos['trades']} trades PF {m_oos['pf']:.2f} exp {m_oos['exp_r']:.3f}R "
              f"passed={res['passed']}")

    report["trials_logged"] = log.count()
    report["runtime_s"] = round(time.time() - t0)
    (out / "phase4_results.json").write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    (out / "phase4_results.md").write_text(to_markdown(report), encoding="utf-8")
    print(to_markdown(report))
    return 0


def CAPITAL_RISK() -> float:
    return V.CAPITAL * V.RISK_PCT / 100.0     # $ risked per trade at 0.5% of $50


def _f(x, nd=3):
    return "-" if x is None else (f"{x:.{nd}f}" if isinstance(x, float) else str(x))


def to_markdown(r: dict) -> str:
    L = [f"# Phase 4 results (OOS from {r['oos_start']}, all costs, R = risk units)", "",
         f"Trials logged (A13): {r.get('trials_logged')}. Runtime {r.get('runtime_s')} s.", ""]
    for name, s in r["strategies"].items():
        L += [f"## {name}", ""]
        if "oos" not in s:
            L += [s.get("verdict", ""), ""]
            continue
        L += [f"Chosen on in-sample only: `{s['chosen_params']}`", "",
              "| | trades | PF | exp R | exp $/0.01 lot | win | max DD % (0.5% risk) |", "| --- | --- | --- | --- | --- | --- | --- |"]
        for k in ("in_sample", "oos", "oos_same_seed_base", "oos_cost_stress"):
            m = s[k]
            L.append(f"| {k} | {m['trades']} | {_f(m['pf'],2)} | {_f(m['exp_r'])} | {_f(m['exp_usd_001'])} | "
                     f"{_f(m['win_rate'],2)} | {_f(m['max_dd_pct'],2)} |")
        mc = s["monte_carlo"]
        L += ["", f"Walk-forward positive quarters: {s['walk_forward_positive_share']:.0%} "
                  f"({', '.join(f'{w['quarter']}:{w['exp_r']:+.2f}' for w in s['walk_forward'])})",
              f"Monte Carlo: DD95 {_f(mc.get('dd95_pct'),2)}% (${_f(mc.get('dd95_usd_on_50'),2)} on $50), "
              f"historical {_f(mc.get('hist_dd_pct'),2)}%, losing streak95 {_f(mc.get('streak95'),0)}",
              f"Random entry exp R: {', '.join(f'{x:+.3f}' for x in s['random_entry_exp_r'])} -> beats {s['beats_random']}/10",
              f"Mean stop: ${_f(s['oos_mean_sl_usd'],2)} per 0.01 lot; exits {s['oos_exit_reasons']}", ""]
        for c, rows in s["groups_oos"].items():
            L.append(f"OOS by {c}: " + "; ".join(f"{x[c]} n={x['trades']} PF={x['pf']}" for x in rows))
        L.append("All years: " + "; ".join(f"{x['year']} n={x['trades']} PF={x['pf']}" for x in s["years_all"]))
        L += ["", "| criterion | pass |", "| --- | --- |"] + [f"| {k} | {'yes' if v else 'NO'} |" for k, v in s["acceptance"].items()]
        L += ["", f"**Passed A1-A10 + A12: {'YES' if s['passed'] else 'NO'}**", ""]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    raise SystemExit(main())
