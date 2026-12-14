# Architecture (Phase 1)

One MQL5 Expert Advisor makes every live decision. Python works offline only. Decisions: see `docs/adr/`.

## Tick pipeline (a chain of gates; any failure = WAIT)

```
OnTick
  MarketData.OnTick()                 latest tick, spread
  Features.OnTick / OnNewBar(tf)      incremental; bar features only on closed bars
  MarketAnalysis.View(view)           regime, trend H1/H4, structure, liquidity, S/R, momentum, volatility, ticks, spread, session, news
     not ready -> WAIT
  PositionManager.Manage(view)        BE, trailing, structure/momentum/time/emergency exits
  Guardrails.CanOpenNew(cfg)          target lock, daily/weekly loss, cooldown, trade cap, TRADING_ENABLED
     blocked -> WAIT
  Strategies[i].Evaluate(view)        SessionBreakout, LiquiditySweep, MtfMomentum -> SSignal candidates
  Scoring.Decide(view, candidates)    BUY / SELL / WAIT / EXIT, at most one signal
  Risk.Approve(signal, spec, cfg)     volume from risk % and stop distance; reject if min volume + costs > budget
  Execution.Submit(signal, volume)    SL/TP attached, duplicate guard, retcode handling, slippage + latency log
OnTradeTransaction -> Execution + Guardrails (realized P&L)
OnTimer (1 s)      -> config reload, state persistence, connection check
```

## Modules and interfaces

| Module | File | Interface | Phase |
| --- | --- | --- | --- |
| Types | `Types.mqh` | `ENUM_GS_DECISION`, `SMarketView`, `SSignal` | 1 |
| Logger | `Logger.mqh` | `CLogger.Info/Warn/Error` to `Files/GoldScalper/logs/YYYYMMDD.log` | 1 |
| Config | `Config.mqh` | `CConfigLoader::Load(path, cfg, errors, undecided)` | 1 |
| Symbol specs | `SymbolSpec.mqh` | `CSymbolSpecReader::Read(symbol, spec, err)`, `IsRealAccount()` | 1 |
| Server time | `ServerTime.mqh` | `DayKey`, `WeekKey`, `InWindow` (server time only) | 1 |
| Market data | `MarketData.mqh` | `OnTick`, `SpreadPoints`, `IsNewBar(tf)` | 1 (tick buffers: 2) |
| Indicators | `Indicators.mqh` | streaming `CEma`, `CWilderAtr`, `CRsi`, `CAdx`, `CRollingMedian`, `CSwings` | 3 |
| Features | `Features.mqh` | `Init` (history warm-up), `OnTick` (tick stats), `OnNewBar(tf)` | 3 |
| Market analysis | `MarketAnalysis.mqh` | `UpdateM1/M15/H1/H4`, `Regime`, `View(...)` fills `SMarketView` | 3 |
| News | `News.mqh` | `Refresh(now)`, `InBlackout(now, before, after)`; unknown state = blackout | 3 |
| Strategy | `Strategy.mqh` | `CStrategyBase::Evaluate(view, signal)` | 4 |
| Scoring | `Scoring.mqh` | `Decide(view, candidates[], chosen)` | 5 |
| Risk | `Risk.mqh` | `Approve(signal, spec, cfg, volume, reason)` | 6 |
| Execution | `Execution.mqh` | `Submit(signal, volume, reason)`, `OnTradeTransaction` | 7 |
| Position manager | `PositionManager.mqh` | `Manage(view)`, `OpenBotPositions` | 8 |
| Guardrails | `Guardrails.mqh` | `CanOpenNew(cfg, reason)`, `State()` | 9 |

In Phase 1 every not-yet-built module returns its safe default: analysis not ready, scorer WAIT, guardrails block, risk refuses, execution disabled. The EA therefore cannot place an order.

## Python (offline)

| Path | Purpose | Phase |
| --- | --- | --- |
| `python/gold_scalper/config.py` | config schema and validation (mirrors Config.mqh) | 1 |
| `python/tools/dump_symbol_spec.py` | read specs from the logged-in demo terminal | 1 |
| `python/gold_scalper/data/` | tick and bar export to Parquet, quality checks | 2 |
| `python/gold_scalper/features/` | research versions of the features + parity test | 3 |
| `python/gold_scalper/sim/` | event-driven tick simulator with spread, commission, swap, slippage, rejections | 4 |
| `python/gold_scalper/validation/` | walk-forward, Monte Carlo, random-entry test, regime and session splits, experiment log | 4, 10 |

## Files on the MT5 machine

```
MQL5/Experts/GoldScalper/GoldScalper.mq5
MQL5/Include/GoldScalper/*.mqh
MQL5/Scripts/GoldScalper/DumpSymbolSpec.mq5
MQL5/Scripts/GoldScalper/Tests/RunTests.mq5
MQL5/Files/GoldScalper/config.json        (copy of config.example.json, edited locally, not in git)
MQL5/Files/GoldScalper/logs/               (EA log)
MQL5/Files/GoldScalper/state.json          (Phase 9)
```
