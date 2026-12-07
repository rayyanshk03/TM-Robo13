"""Phase 2: model features, each one computable in Pine Script with the same result.

Usage:
    python -m tmrobo.features                   # BTCUSDT, base 15m and 1h
    python -m tmrobo.features --base 1h

Output: data/<SYMBOL>_<base>_features.parquet (one row per closed base candle).

Rules every feature follows:
* Uses only `ta.*` functions from tmrobo.ta (same maths as TradingView).
* Is a ratio, %, or oscillator, never a raw price, so it means the same thing in 2020 and 2026.
* Uses only data available at the close of its bar. Higher timeframes use the last
  *completed* candle, exactly like `request.security(..., expr[1], lookahead=barmerge.lookahead_on)`.
"""

from __future__ import annotations

import argparse

import numpy as np
import pandas as pd

from tmrobo import ta
from tmrobo.data import DATA_DIR, load

# Higher timeframes: name -> (data interval, pandas floor frequency)
HTFS = {"h4": ("4h", "4h"), "d": ("1d", "1D")}

WARMUP_BARS = 1500  # base bars dropped at the start so EMA 200 has converged

FEATURES = {
    # trend (distance in ATR units)
    "dist_ema20_atr": "(close - EMA20) / ATR14",
    "dist_ema50_atr": "(close - EMA50) / ATR14",
    "dist_ema200_atr": "(close - EMA200) / ATR14",
    "ema20_vs_50_atr": "(EMA20 - EMA50) / ATR14",
    "ema50_slope_atr": "(EMA50 - EMA50[3]) / ATR14",
    # higher timeframes, last completed candle (%)
    "h4_dist_ema50": "4H: (close - EMA50) / EMA50 * 100",
    "h4_dist_ema200": "4H: (close - EMA200) / EMA200 * 100",
    "h4_ema50_vs_200": "4H: (EMA50 - EMA200) / EMA200 * 100",
    "d_dist_ema50": "1D: (close - EMA50) / EMA50 * 100",
    "d_dist_ema200": "1D: (close - EMA200) / EMA200 * 100",
    "d_ema50_vs_200": "1D: (EMA50 - EMA200) / EMA200 * 100",
    # momentum
    "rsi14": "ta.rsi(close, 14)",
    "rsi_chg3": "RSI14 - RSI14[3]",
    "macd_hist_atr": "MACD(12,26,9) histogram / ATR14",
    "roc3": "ta.roc(close, 3)",
    "roc12": "ta.roc(close, 12)",
    "roc48": "ta.roc(close, 48)",
    # trend strength
    "adx14": "ta.dmi(14, 14) ADX",
    "di_diff": "+DI - -DI",
    # volatility
    "atr_pct": "ATR14 / close * 100",
    "bb_width_pct": "4 * stdev(close, 20) / sma(close, 20) * 100",
    "atr_ratio": "ATR14 / sma(ATR14, 50)",
    # volume
    "vol_z": "(volume - sma(volume, 20)) / stdev(volume, 20)",
    "up_vol_ratio": "sum(volume on up candles, 20) / sum(volume, 20)",
    # candle shape (share of the high-low range)
    "body_ratio": "|close - open| / range",
    "upper_wick": "(high - max(open, close)) / range",
    "lower_wick": "(min(open, close) - low) / range",
    "close_pos": "(close - low) / range",
    # time (UTC)
    "hour_sin": "sin(2*pi*hour/24)",
    "hour_cos": "cos(2*pi*hour/24)",
    "is_weekend": "Saturday or Sunday",
}


def htf_features(htf: pd.DataFrame) -> pd.DataFrame:
    c = htf["close"]
    e50, e200 = ta.ema(c, 50), ta.ema(c, 200)
    return pd.DataFrame({
        "dist_ema50": (c - e50) / e50 * 100,
        "dist_ema200": (c - e200) / e200 * 100,
        "ema50_vs_200": (e50 - e200) / e200 * 100,
    })


def align_last_closed(htf_values: pd.DataFrame, ltf_index: pd.DatetimeIndex, freq: str) -> pd.DataFrame:
    """For each base bar, the values of the most recently *completed* higher-timeframe candle.

    Same as Pine's request.security(sym, tf, expr[1], lookahead=barmerge.lookahead_on):
    take the HTF candle containing the base bar, then step back one candle.
    """
    prev = htf_values.shift(1)
    out = prev.reindex(ltf_index.floor(freq))
    out.index = ltf_index
    return out


def build(base: pd.DataFrame, htf: dict[str, pd.DataFrame], warmup: int = WARMUP_BARS) -> pd.DataFrame:
    o, h, l, c, v = (base[k] for k in ("open", "high", "low", "close", "volume"))
    atr = ta.atr(h, l, c, 14)
    e20, e50, e200 = ta.ema(c, 20), ta.ema(c, 50), ta.ema(c, 200)
    rsi = ta.rsi(c, 14)
    _, _, hist = ta.macd(c, 12, 26, 9)
    plus_di, minus_di, adx = ta.dmi(h, l, c, 14, 14)
    rng = h - l
    safe_rng = rng.where(rng > 0)
    hour = base.index.hour

    f = pd.DataFrame(index=base.index)
    f["dist_ema20_atr"] = (c - e20) / atr
    f["dist_ema50_atr"] = (c - e50) / atr
    f["dist_ema200_atr"] = (c - e200) / atr
    f["ema20_vs_50_atr"] = (e20 - e50) / atr
    f["ema50_slope_atr"] = ta.change(e50, 3) / atr

    for name, (_, freq) in HTFS.items():
        aligned = align_last_closed(htf_features(htf[name]), base.index, freq)
        for col in aligned:
            f[f"{name}_{col}"] = aligned[col]

    f["rsi14"] = rsi
    f["rsi_chg3"] = ta.change(rsi, 3)
    f["macd_hist_atr"] = hist / atr
    f["roc3"] = ta.roc(c, 3)
    f["roc12"] = ta.roc(c, 12)
    f["roc48"] = ta.roc(c, 48)
    f["adx14"] = adx
    f["di_diff"] = plus_di - minus_di
    f["atr_pct"] = atr / c * 100
    f["bb_width_pct"] = 4 * ta.stdev(c, 20) / ta.sma(c, 20) * 100
    f["atr_ratio"] = atr / ta.sma(atr, 50)
    f["vol_z"] = (v - ta.sma(v, 20)) / ta.stdev(v, 20)
    f["up_vol_ratio"] = ta.msum(v.where(c > o, 0.0), 20) / ta.msum(v, 20)
    f["body_ratio"] = ((c - o).abs() / safe_rng).fillna(0.0)
    f["upper_wick"] = ((h - np.maximum(o, c)) / safe_rng).fillna(0.0)
    f["lower_wick"] = ((np.minimum(o, c) - l) / safe_rng).fillna(0.0)
    f["close_pos"] = ((c - l) / safe_rng).fillna(0.5)
    f["hour_sin"] = np.sin(2 * np.pi * hour / 24)
    f["hour_cos"] = np.cos(2 * np.pi * hour / 24)
    f["is_weekend"] = (base.index.day_of_week >= 5).astype(float)

    assert list(f.columns) == list(FEATURES), "feature list and FEATURES registry are out of sync"
    f = f.replace([np.inf, -np.inf], np.nan).iloc[warmup:]
    return f.dropna()


def main() -> None:
    p = argparse.ArgumentParser(description="Build model features from saved candles.")
    p.add_argument("--symbol", default="BTCUSDT")
    p.add_argument("--base", nargs="+", default=["15m", "1h"])
    a = p.parse_args()
    htf = {name: load(a.symbol, iv) for name, (iv, _) in HTFS.items()}
    for base_iv in a.base:
        base = load(a.symbol, base_iv)
        f = build(base, htf)
        out = DATA_DIR / f"{a.symbol}_{base_iv}_features.parquet"
        f.to_parquet(out)
        print(f"{a.symbol} {base_iv}: {len(f):,} rows x {f.shape[1]} features  "
              f"{f.index[0]} -> {f.index[-1]}  (dropped {len(base) - len(f):,} warm-up/gap rows)  -> {out.name}")


if __name__ == "__main__":
    main()
