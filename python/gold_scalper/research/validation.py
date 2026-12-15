"""Metrics and validation for A1-A13 (Phase 4). All money figures use R (risk units) and are converted
to the 0.5% normalized risk (D2 validation basis) and to $ on the $50 demo account."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

RISK_PCT = 0.5
CAPITAL = 50.0


def metrics(t: pd.DataFrame) -> dict:
    if t.empty:
        return {"trades": 0, "pf": 0.0, "exp_r": 0.0, "exp_usd_001": 0.0, "win_rate": 0.0, "max_dd_pct": 0.0, "net_r": 0.0}
    r = t["r"].to_numpy()
    gw, gl = r[r > 0].sum(), -r[r < 0].sum()
    eq = np.cumsum(r * RISK_PCT)
    dd = float(np.max(np.maximum.accumulate(np.concatenate([[0.0], eq]))[1:] - eq)) if len(eq) else 0.0
    return {
        "trades": int(len(r)),
        "pf": float(gw / gl) if gl > 0 else float("inf"),
        "exp_r": float(r.mean()),
        "exp_usd_001": float(t["pnl_usd"].mean()),
        "win_rate": float((r > 0).mean()),
        "max_dd_pct": dd,
        "net_r": float(r.sum()),
    }


def max_drawdown_pct(r: np.ndarray) -> float:
    eq = np.cumsum(r * RISK_PCT)
    peak = np.maximum.accumulate(np.concatenate([[0.0], eq]))[1:]
    return float(np.max(peak - eq)) if len(eq) else 0.0


def max_losing_streak(r: np.ndarray) -> int:
    best = cur = 0
    for x in r:
        cur = cur + 1 if x < 0 else 0
        best = max(best, cur)
    return best


def monte_carlo(r: np.ndarray, n: int = 1000, seed: int = 1) -> dict:
    """A6/A7: reshuffle trade order; 95th percentile drawdown and losing streak, plus 5-95% expectancy band."""
    rng = np.random.default_rng(seed)
    dds, streaks, exps = [], [], []
    for _ in range(n):
        x = rng.permutation(r)
        dds.append(max_drawdown_pct(x))
        streaks.append(max_losing_streak(x))
        exps.append(rng.choice(r, len(r), replace=True).mean())   # bootstrap for the A11 band
    dd95 = float(np.percentile(dds, 95))
    return {"dd95_pct": dd95, "dd95_usd_on_50": dd95 / 100 * CAPITAL, "hist_dd_pct": max_drawdown_pct(r),
            "streak95": float(np.percentile(streaks, 95)),
            "exp_r_p5": float(np.percentile(exps, 5)), "exp_r_p95": float(np.percentile(exps, 95))}


def group_table(t: pd.DataFrame, col: str, min_trades: int = 20) -> list[dict]:
    rows = []
    net = t["r"].sum()
    for k, g in t.groupby(col):
        m = metrics(g)
        rows.append({col: str(k), "trades": m["trades"], "pf": round(m["pf"], 3), "exp_r": round(m["exp_r"], 4),
                     "share_of_net": round(float(g["r"].sum() / net), 3) if net > 0 else None,
                     "judged": m["trades"] >= min_trades})
    return rows


def group_ok(rows: list[dict]) -> bool:
    """A9: no judged group with PF < 0.9, and no group above 60% of a positive net profit."""
    for x in rows:
        if x["judged"] and x["pf"] < 0.9:
            return False
        if x["share_of_net"] is not None and x["share_of_net"] > 0.6 and len(rows) > 1:
            return False
    return True


class ExperimentLog:
    """A13: append-only JSONL of every evaluated parameter set, including failures."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def add(self, **rec):
        rec["logged_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, default=str) + "\n")

    def count(self) -> int:
        if not self.path.exists():
            return 0
        return sum(1 for _ in open(self.path, encoding="utf-8"))
