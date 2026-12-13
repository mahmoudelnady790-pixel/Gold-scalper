# Gold Scalper (XAUUSD, MT5)

Autonomous XAUUSD scalping EA, built in phases with approval gates. **Demo only.** No strategy is proven profitable yet.

- Master prompt (v2, with all approved decisions): `docs/MASTER_PROMPT_v2.md`
- Architecture: `docs/architecture.md` · Decisions: `docs/adr/`
- Phase reports: `docs/reports/`

## Install on the MT5 computer (Windows)

1. In MT5: File > Open Data Folder. Copy `mql5/Experts`, `mql5/Include`, `mql5/Scripts` into its `MQL5` folder.
2. Copy `config/config.example.json` to `MQL5/Files/GoldScalper/config.json`. Keep `TRADING_ENABLED` false.
3. Open MetaEditor, compile `GoldScalper.mq5`, `DumpSymbolSpec.mq5`, `Tests/RunTests.mq5`.
4. Run the script `RunTests` on any chart; the Experts tab prints `N passed, 0 failed`.
5. Run `DumpSymbolSpec` on the gold chart; it saves `MQL5/Files/GoldScalper/symbol_spec_<SYMBOL>.json`.

## Python tests

```
cd python
pip install pytest
python -m pytest -q
```

## Rules enforced in code

- Real accounts are refused (EA and Python tools).
- Risk per trade at most 1%, one open position, no martingale, grid or recovery multipliers.
- Trading stays disabled until every limit in the config is decided.
- No credentials in the repository.
