"""Pine Script v6 `ta.*` functions, reimplemented to give the same numbers as TradingView.

Each function follows the reference implementation in the Pine v6 manual, including its
warm-up rules, because a model trained on slightly different formulas would not match
the indicator on the chart:

* `ta.ema` / `ta.rma` start with the simple average of the first `length` values,
  then smooth recursively (not pandas' default `ewm`, which starts at the first value).
* `ta.rsi`, `ta.atr`, `ta.dmi` use `ta.rma` (Wilder smoothing), not a simple average.
* `ta.stdev` is the population standard deviation (`biased=true`).
* `na` propagates exactly as in Pine: a window containing `na` gives `na`.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def _seeded(src: pd.Series, length: int, alpha: float) -> pd.Series:
    """Pine's recursive smoothing, seeded with ta.sma(src, length).

    sum := na(sum[1]) ? ta.sma(src, length) : alpha * src + (1 - alpha) * nz(sum[1])
    """
    x = src.to_numpy(dtype=float)
    out = np.full(len(x), np.nan)
    prev = np.nan
    run = 0  # consecutive non-na values, so the seed window has no na
    for i, v in enumerate(x):
        if np.isnan(v):
            run, prev = 0, np.nan
            continue
        run += 1
        if np.isnan(prev):
            if run >= length:
                prev = x[i - length + 1:i + 1].mean()
        else:
            prev = alpha * v + (1.0 - alpha) * prev
        out[i] = prev
    return pd.Series(out, index=src.index)


def sma(src: pd.Series, length: int) -> pd.Series:
    return src.rolling(length, min_periods=length).mean()


def stdev(src: pd.Series, length: int) -> pd.Series:
    return src.rolling(length, min_periods=length).std(ddof=0)


def msum(src: pd.Series, length: int) -> pd.Series:
    """math.sum(src, length)"""
    return src.rolling(length, min_periods=length).sum()


def ema(src: pd.Series, length: int) -> pd.Series:
    return _seeded(src, length, 2.0 / (length + 1))


def rma(src: pd.Series, length: int) -> pd.Series:
    return _seeded(src, length, 1.0 / length)


def change(src: pd.Series, length: int = 1) -> pd.Series:
    return src - src.shift(length)


def roc(src: pd.Series, length: int) -> pd.Series:
    prev = src.shift(length)
    return 100.0 * (src - prev) / prev


def tr(high: pd.Series, low: pd.Series, close: pd.Series, handle_na: bool = False) -> pd.Series:
    """ta.tr(handle_na). The plain `ta.tr` variable is handle_na=false: na on the first bar."""
    pc = close.shift(1)
    out = pd.concat([high - low, (high - pc).abs(), (low - pc).abs()], axis=1).max(axis=1, skipna=False)
    if handle_na:
        out = out.where(pc.notna(), high - low)
    return out


def atr(high: pd.Series, low: pd.Series, close: pd.Series, length: int) -> pd.Series:
    """ta.atr(length) = ta.rma(ta.tr(true), length)"""
    return rma(tr(high, low, close, handle_na=True), length)


def rsi(src: pd.Series, length: int) -> pd.Series:
    ch = change(src)
    up = rma(ch.clip(lower=0), length)
    dn = rma((-ch).clip(lower=0), length)
    out = np.where(dn == 0, 100.0, np.where(up == 0, 0.0, 100.0 - 100.0 / (1.0 + up / dn)))
    return pd.Series(out, index=src.index).where(up.notna() & dn.notna())


def dmi(high: pd.Series, low: pd.Series, close: pd.Series, di_length: int, adx_smoothing: int):
    """ta.dmi(diLength, adxSmoothing) -> (plus_di, minus_di, adx)"""
    up = change(high)
    down = -change(low)
    plus_dm = pd.Series(np.where((up > down) & (up > 0), up, 0.0), index=high.index).where(up.notna())
    minus_dm = pd.Series(np.where((down > up) & (down > 0), down, 0.0), index=high.index).where(down.notna())
    trur = rma(tr(high, low, close), di_length)
    plus = (100.0 * rma(plus_dm, di_length) / trur).ffill()    # fixnan()
    minus = (100.0 * rma(minus_dm, di_length) / trur).ffill()
    total = plus + minus
    adx = 100.0 * rma((plus - minus).abs() / total.where(total != 0, 1.0), adx_smoothing)
    return plus, minus, adx


def macd(src: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9):
    """ta.macd -> (macd_line, signal_line, hist)"""
    line = ema(src, fast) - ema(src, slow)
    sig = ema(line, signal)
    return line, sig, line - sig
