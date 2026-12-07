"""The V9 "Pullback + ATR Tracker" entry rules, ported line by line from Pine.

V9 buys when, on a closed candle:
  trend   : close > EMA200, EMA50 > EMA200, EMA50 rising over 3 bars,
            4H and Daily (last completed candle) close > EMA200 and EMA50 > EMA200,
            ADX >= 20 and +DI > -DI
  pullback: low touched EMA50 within the last 5 bars
  resume  : RSI dipped to <= 50 within 5 bars, is now > 50 and rising
  trigger : green candle, body >= 50% of range, close > previous high, close > EMA50
  filter  : 0.05% <= ATR% <= 2%
Sells are the mirror image.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from tmrobo import ta
from tmrobo.features import HTFS, align_last_closed

P = dict(fast=50, slow=200, rsi_len=14, adx_len=14, adx_min=20.0, pb_len=5, body_min=0.5,
         atr_len=14, min_atr_pct=0.05, max_atr_pct=2.0)


def barssince(cond: pd.Series) -> pd.Series:
    """ta.barssince: bars since cond was last true (0 on a true bar), na if never."""
    pos = np.arange(len(cond), dtype=float)
    last = pd.Series(np.where(cond.to_numpy(), pos, np.nan), index=cond.index).ffill()
    return pos - last


def _htf_trend(htf: pd.DataFrame, index: pd.DatetimeIndex, freq: str):
    c = htf["close"]
    vals = pd.DataFrame({"c": c, "fast": ta.ema(c, P["fast"]), "slow": ta.ema(c, P["slow"])})
    a = align_last_closed(vals, index, freq)
    bull = (a["c"] > a["slow"]) & (a["fast"] > a["slow"])
    bear = (a["c"] < a["slow"]) & (a["fast"] < a["slow"])
    return bull, bear


def signals(base: pd.DataFrame, htf: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Boolean columns `buy` and `sell` for every closed candle (before V9's one-trade-at-a-time rule)."""
    o, h, l, c = (base[k] for k in ("open", "high", "low", "close"))
    ema_f, ema_s = ta.ema(c, P["fast"]), ta.ema(c, P["slow"])
    rsi = ta.rsi(c, P["rsi_len"])
    plus_di, minus_di, adx = ta.dmi(h, l, c, P["adx_len"], P["adx_len"])
    atr = ta.atr(h, l, c, P["atr_len"])
    atr_pct = atr / c * 100

    local_bull = (c > ema_s) & (ema_f > ema_s) & (ema_f > ema_f.shift(3))
    local_bear = (c < ema_s) & (ema_f < ema_s) & (ema_f < ema_f.shift(3))
    h4_bull, h4_bear = _htf_trend(htf["h4"], base.index, HTFS["h4"][1])
    d_bull, d_bear = _htf_trend(htf["d"], base.index, HTFS["d"][1])
    trend_bull = local_bull & h4_bull & d_bull & (adx >= P["adx_min"]) & (plus_di > minus_di)
    trend_bear = local_bear & h4_bear & d_bear & (adx >= P["adx_min"]) & (minus_di > plus_di)

    pb = P["pb_len"]
    pulled_bull = barssince(l <= ema_f).fillna(9999) <= pb
    pulled_bear = barssince(h >= ema_f).fillna(9999) <= pb
    rsi_resume_bull = (rsi.rolling(pb).min() <= 50) & (rsi > 50) & (rsi > rsi.shift(1))
    rsi_resume_bear = (rsi.rolling(pb).max() >= 50) & (rsi < 50) & (rsi < rsi.shift(1))

    rng = h - l
    body = ((c - o).abs() / rng.where(rng > 0)).fillna(0.0)
    bull_trigger = (c > o) & (body >= P["body_min"]) & (c > h.shift(1)) & (c > ema_f)
    bear_trigger = (c < o) & (body >= P["body_min"]) & (c < l.shift(1)) & (c < ema_f)
    atr_ok = (atr_pct >= P["min_atr_pct"]) & (atr_pct <= P["max_atr_pct"])

    return pd.DataFrame({
        "buy": trend_bull & pulled_bull & rsi_resume_bull & bull_trigger & atr_ok,
        "sell": trend_bear & pulled_bear & rsi_resume_bear & bear_trigger & atr_ok,
    }, index=base.index)
