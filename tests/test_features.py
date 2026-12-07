import numpy as np
import pandas as pd
import pytest

from tmrobo import ta
from tmrobo.features import FEATURES, align_last_closed, build


def candles(n: int, freq: str = "15min", seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    close = 30_000 * np.exp(np.cumsum(rng.normal(0, 0.003, n)))
    open_ = np.r_[close[0], close[:-1]]
    high = np.maximum(open_, close) * (1 + rng.uniform(0, 0.002, n))
    low = np.minimum(open_, close) * (1 - rng.uniform(0, 0.002, n))
    vol = rng.uniform(10, 1000, n)
    idx = pd.date_range("2021-01-01", periods=n, freq=freq, tz="UTC", name="time")
    return pd.DataFrame({"open": open_, "high": high, "low": low, "close": close, "volume": vol}, index=idx)


def resample(base: pd.DataFrame, rule: str) -> pd.DataFrame:
    return base.resample(rule).agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna()


def seeded_ewm(x: pd.Series, length: int, alpha: float) -> pd.Series:
    """Independent check: SMA seed, then pandas ewm (adjust=False)."""
    y = x.iloc[length - 1:].copy()
    y.iloc[0] = x.iloc[:length].mean()
    return y.ewm(alpha=alpha, adjust=False).mean()


@pytest.fixture(scope="module")
def series():
    return candles(500)["close"]


def test_ema_matches_pine_definition(series):
    out = ta.ema(series, 20)
    assert out.iloc[:19].isna().all()
    np.testing.assert_allclose(out.iloc[19:], seeded_ewm(series, 20, 2 / 21), rtol=1e-12)


def test_rma_matches_pine_definition(series):
    np.testing.assert_allclose(ta.rma(series, 14).iloc[13:], seeded_ewm(series, 14, 1 / 14), rtol=1e-12)


def test_ema_waits_for_full_window_after_leading_na(series):
    s = series.copy()
    s.iloc[:5] = np.nan
    out = ta.ema(s, 10)
    assert out.iloc[:14].isna().all() and out.iloc[14] == pytest.approx(s.iloc[5:15].mean())


def test_rsi_extremes_and_formula(series):
    up = pd.Series(np.arange(1, 60, dtype=float))
    assert ta.rsi(up, 14).dropna().eq(100).all()
    assert ta.rsi(-up, 14).dropna().eq(0).all()
    r = ta.rsi(series, 14)
    ch = series.diff()
    u, d = ta.rma(ch.clip(lower=0), 14), ta.rma((-ch).clip(lower=0), 14)
    np.testing.assert_allclose(r.dropna(), (100 - 100 / (1 + u / d)).dropna())
    assert r.dropna().between(0, 100).all()


def test_atr_first_true_range_is_high_minus_low():
    c = candles(50)
    tr = ta.tr(c["high"], c["low"], c["close"], handle_na=True)
    assert tr.iloc[0] == c["high"].iloc[0] - c["low"].iloc[0]
    assert ta.atr(c["high"], c["low"], c["close"], 14).iloc[13] == pytest.approx(tr.iloc[:14].mean())


def test_dmi_uptrend():
    n = 100
    close = pd.Series(np.linspace(100, 200, n))
    plus, minus, adx = ta.dmi(close + 1, close - 1, close, 14, 14)
    assert (plus.dropna() > minus.dropna()).all()
    assert adx.dropna().between(0, 100).all() and adx.iloc[-1] > 50


def test_align_uses_previous_completed_htf_candle():
    htf = pd.DataFrame({"x": [1.0, 2.0, 3.0]},
                       index=pd.date_range("2021-01-01", periods=3, freq="4h", tz="UTC"))
    ltf = pd.date_range("2021-01-01 03:45", periods=3, freq="15min", tz="UTC")  # 03:45, 04:00, 04:15
    out = align_last_closed(htf, ltf, "4h")["x"]
    assert np.isnan(out.iloc[0])                 # no completed 4H candle yet
    assert out.iloc[1] == 1.0 and out.iloc[2] == 1.0  # 00:00 candle closed at 04:00


def test_no_future_data_leaks_into_features():
    """Features computed with data up to time T must equal those computed with all data."""
    base = candles(96 * 260, seed=1)
    full = build(base, {"h4": resample(base, "4h"), "d": resample(base, "1D")}, warmup=0)

    cut = base.index[96 * 240 + 37]  # mid-day, mid-4H candle
    part = base[base.index <= cut]
    # The still-forming 4H/daily candle is built only from data up to `cut`.
    trunc = build(part, {"h4": resample(part, "4h"), "d": resample(part, "1D")}, warmup=0)

    assert len(trunc) > 1000 and list(trunc.columns) == list(FEATURES)
    common = trunc.index.intersection(full.index)
    pd.testing.assert_frame_equal(trunc.loc[common], full.loc[common], rtol=1e-9)
