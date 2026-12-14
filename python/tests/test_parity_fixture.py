"""The committed MQL5 parity fixture must equal what the current Python code produces."""

from pathlib import Path

import pandas as pd

from tools.make_parity_fixture import OUT, build

FIX = Path(OUT)


def test_fixture_is_current():
    _, exp = build()
    on_disk = pd.read_csv(FIX / "parity_expected.csv", sep=";", keep_default_na=False)
    assert len(on_disk) == len(exp)
    for col in ("regime", "structure", "sweep_dir", "trend_dir_h1", "trend_dir_h4"):
        assert (on_disk[col].astype(int).to_numpy() == exp[col].astype(int).to_numpy()).all(), col
    for col in ("adx_h1", "atr_m15", "rsi_m1", "vol_ratio", "resistance", "support"):
        a = pd.to_numeric(on_disk[col].replace("", None))
        b = pd.to_numeric(exp[col])
        assert ((a - b).abs().fillna(0) < 1e-6).all(), col
        assert (a.isna() == b.isna()).all(), col


def test_fixture_covers_every_regime():
    _, exp = build()
    assert set(exp["regime_name"]) >= {"UNKNOWN", "TREND_UP", "TREND_DN", "RANGE", "HIGH_VOL", "LOW_VOL"}
    assert (exp["sweep_dir"] != 0).sum() > 20
