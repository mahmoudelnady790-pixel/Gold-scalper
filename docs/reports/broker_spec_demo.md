# Broker specs read from the demo terminal (2026-12-14)

Read-only via `python/tools/dump_symbol_spec.py` on the user's PC. Values are what the terminal reported at capture time.

| Item | Value |
| --- | --- |
| Terminal / server | MetaTrader 5, ValetaxGlobal-Live3 (account trade_mode = demo) |
| Symbol | XAUUSD.vx |
| Contract size | 100 |
| Tick size / tick value | 0.01 / 1.0 USD (per 1 lot) |
| Digits | 2 |
| Volume min / step / max | 0.01 / 0.01 / 50 |
| Stops level / freeze level | 31 points / 0 |
| Spread at capture | 30 points (0.30 USD), floating |
| Swap long / short | -23.7 / 0 (swap_mode 1 = points), triple swap Wednesday |
| Margin for 0.01 lot | 1.85 USD |
| Leverage | 1:2000 |
| Margin mode | Hedging |
| Account currency / balance | USD / 50 |
| Server offset | about UTC+2 (winter) |

## Still unknown (not exposed by the terminal)
- Commission per lot: confirm on Valetax site or from DEAL_COMMISSION of a demo trade.
- Server DST rule: confirm with broker (expected UTC+3 in summer).
- Whether the live Cent/Micro account uses the same feed and conditions.

## Implication at 0.5% risk on 50 USD
Risk budget = 0.25 USD. Min volume 0.01 lot = 1 USD per 1 USD move, so the stop would have to be under 0.25 USD,
below the 0.31 USD stops level and near the 0.30 USD spread. On this account every trade would be rejected by the
risk rule (D2). Demo testing can use a larger demo balance; the live path stays Cent/Micro (D1).
