"""Read gold symbol specifications from the MT5 terminal that is already open and logged in.

Read-only: sends no orders. Takes no login or password; it attaches to the running terminal.
Refuses to continue on a real (live) account (development rule 12).
Requires Windows and the `MetaTrader5` package:  pip install MetaTrader5

Usage:  python -I python/tools/dump_symbol_spec.py [SYMBOL] [OUT_JSON]
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone


def main() -> int:
    try:
        import MetaTrader5 as mt5  # type: ignore
    except ImportError:
        print("MetaTrader5 package not installed (Windows only): pip install MetaTrader5")
        return 2

    if not mt5.initialize():
        print("Could not attach to MT5. Open the terminal and log in to the demo account first.", mt5.last_error())
        return 2
    try:
        acc = mt5.account_info()
        if acc is None:
            print("No account info. Is the terminal logged in?")
            return 2
        if acc.trade_mode == mt5.ACCOUNT_TRADE_MODE_REAL:
            print("REFUSED: this is a real account. Development uses demo only.")
            return 3

        wanted = sys.argv[1] if len(sys.argv) > 1 else None
        if wanted is None:
            gold = [s.name for s in (mt5.symbols_get() or []) if s.name.upper().startswith(("XAUUSD", "GOLD"))]
            print("Gold symbols found:", gold)
            if not gold:
                return 4
            wanted = gold[0]
        if not mt5.symbol_select(wanted, True):
            print("Symbol not available:", wanted)
            return 4
        s = mt5.symbol_info(wanted)
        tick = mt5.symbol_info_tick(wanted)
        margin_001 = mt5.order_calc_margin(mt5.ORDER_TYPE_BUY, wanted, s.volume_min, tick.ask) if tick else None

        server_ts = tick.time if tick else None
        now_utc = datetime.now(timezone.utc).timestamp()
        offset_h = round((server_ts - now_utc) / 3600) if server_ts else None  # approximate, valid only while market is open

        out = {
            "captured_utc": datetime.now(timezone.utc).isoformat(),
            "account": {
                "company": acc.company,
                "server": acc.server,
                "trade_mode": {0: "demo", 1: "contest", 2: "real"}.get(acc.trade_mode, acc.trade_mode),
                "currency": acc.currency,
                "leverage": acc.leverage,
                "margin_mode": {0: "retail_netting", 1: "exchange", 2: "retail_hedging"}.get(acc.margin_mode, acc.margin_mode),
                "balance": acc.balance,
            },
            "symbol": {
                "name": s.name,
                "description": s.description,
                "digits": s.digits,
                "point": s.point,
                "contract_size": s.trade_contract_size,
                "tick_size": s.trade_tick_size,
                "tick_value": s.trade_tick_value,
                "volume_min": s.volume_min,
                "volume_step": s.volume_step,
                "volume_max": s.volume_max,
                "stops_level_points": s.trade_stops_level,
                "freeze_level_points": s.trade_freeze_level,
                "spread_points_now": s.spread,
                "spread_floating": s.spread_float,
                "swap_long": s.swap_long,
                "swap_short": s.swap_short,
                "swap_mode": s.swap_mode,
                "swap_rollover3days": s.swap_rollover3days,
                "trade_calc_mode": s.trade_calc_mode,
                "filling_mode": s.filling_mode,
                "margin_for_min_volume": margin_001,
                "bid": tick.bid if tick else None,
                "ask": tick.ask if tick else None,
            },
            "server_time_offset_hours_approx": offset_h,
            "not_available_from_terminal": [
                "commission per lot (read from DEAL_COMMISSION of demo deals or the broker's site)",
                "DST rule of the server (confirm with the broker; check offset in summer and winter)",
            ],
        }
        text = json.dumps(out, indent=2, ensure_ascii=False)
        print(text)
        if len(sys.argv) > 2:
            with open(sys.argv[2], "w", encoding="utf-8") as f:
                f.write(text)
        return 0
    finally:
        mt5.shutdown()


if __name__ == "__main__":
    raise SystemExit(main())
