"""Phase 3: triple-barrier labels, i.e. what the model learns to predict.

For every closed candle we imagine entering at its close, once long and once short:

    take profit = close +/- tp * ATR14      stop loss = close -/+ sl * ATR14

then walk forward up to `horizon` candles and record which barrier is touched first:

    tp       -> win,  R = +tp/sl
    sl       -> loss, R = -1 (worse if the candle opens past the stop: filled at the open)
    timeout  -> no win, R = (close after `horizon` candles - entry) / risk

If TP and SL are both inside one candle we cannot know which came first, so it counts
as a loss (conservative). Trading costs are subtracted as `cost_r` (in R units):
`*_r_net = *_r - cost_r`.

Usage:
    python -m tmrobo.labels                     # BTCUSDT 15m and 1h, tp 1.5, sl 1, horizon 20, cost 0.12%
    python -m tmrobo.labels --base 1h --tp 2 --sl 1 --horizon 30 --cost 0.1

Output: data/<SYMBOL>_<base>_labels.parquet and <...>_labels.json (settings + summary).
"""

from __future__ import annotations

import argparse
import json

import numpy as np
import pandas as pd

from tmrobo import ta
from tmrobo.data import DATA_DIR, INTERVAL_MS, load

OUTCOME = {0: "open", 1: "tp", -1: "sl", 2: "timeout"}


def _fwd(a: np.ndarray, k: int) -> np.ndarray:
    """a[i + k] at position i (nan past the end)."""
    out = np.full(len(a), np.nan)
    out[:-k] = a[k:]
    return out


def triple_barrier(base: pd.DataFrame, interval: str, tp: float = 1.5, sl: float = 1.0,
                   horizon: int = 20, cost_pct: float = 0.12, atr_len: int = 14) -> pd.DataFrame:
    o, h, l, c = (base[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    atr = ta.atr(base["high"], base["low"], base["close"], atr_len).to_numpy()
    n = len(c)
    risk = sl * atr

    # A label is valid only if the next `horizon` candles exist with no missing candles in between.
    # Milliseconds since epoch, whatever resolution pandas stores the index in.
    t = ((base.index - pd.Timestamp(0, tz="UTC")) // pd.Timedelta(milliseconds=1)).to_numpy("int64")
    end_t = np.full(n, -1, dtype="int64")
    end_t[:-horizon] = t[horizon:]
    valid = (end_t - t == horizon * INTERVAL_MS[interval]) & ~np.isnan(atr) & (atr > 0)

    out = pd.DataFrame(index=base.index)
    for side, name in ((1, "long"), (-1, "short")):
        tp_px = c + side * tp * atr
        sl_px = c - side * sl * atr
        outcome = np.zeros(n, dtype="int8")
        r = np.full(n, np.nan)
        bars = np.zeros(n, dtype="int16")

        for k in range(1, horizon + 1):
            ok, hk, lk = _fwd(o, k), _fwd(h, k), _fwd(l, k)
            if side == 1:
                hit_sl, hit_tp, gap_sl = lk <= sl_px, hk >= tp_px, ok <= sl_px
            else:
                hit_sl, hit_tp, gap_sl = hk >= sl_px, lk <= tp_px, ok >= sl_px
            open_ = outcome == 0
            sl_now = open_ & hit_sl
            tp_now = open_ & hit_tp & ~hit_sl
            exit_px = np.where(gap_sl, ok, sl_px)
            r[sl_now] = (side * (exit_px - c) / risk)[sl_now]
            r[tp_now] = tp / sl
            outcome[sl_now], outcome[tp_now] = -1, 1
            bars[sl_now | tp_now] = k

        timeout = outcome == 0
        r[timeout] = (side * (_fwd(c, horizon) - c) / risk)[timeout]
        outcome[timeout], bars[timeout] = 2, horizon

        win = (outcome == 1).astype(float)
        win[~valid] = np.nan
        r[~valid] = np.nan
        out[f"{name}_win"] = win
        out[f"{name}_r"] = r
        out[f"{name}_outcome"] = pd.Categorical([OUTCOME[x] for x in outcome], categories=["tp", "sl", "timeout", "open"])
        out[f"{name}_bars"] = bars

    out["cost_r"] = np.where(valid, cost_pct / 100 * c / risk, np.nan)
    out["long_r_net"] = out["long_r"] - out["cost_r"]
    out["short_r_net"] = out["short_r"] - out["cost_r"]
    return out[valid]


def summary(lab: pd.DataFrame, tp: float, sl: float) -> dict:
    s = {"rows": len(lab), "breakeven_win_rate_before_costs": round(100 * sl / (tp + sl), 2),
         "median_cost_r": round(float(lab["cost_r"].median()), 3)}
    for side in ("long", "short"):
        s[side] = {
            "win_rate": round(100 * lab[f"{side}_win"].mean(), 2),
            "timeout_pct": round(100 * (lab[f"{side}_outcome"] == "timeout").mean(), 2),
            "avg_r": round(float(lab[f"{side}_r"].mean()), 4),
            "avg_r_net": round(float(lab[f"{side}_r_net"].mean()), 4),
        }
    return s


def main() -> None:
    p = argparse.ArgumentParser(description="Build triple-barrier labels.")
    p.add_argument("--symbol", default="BTCUSDT")
    p.add_argument("--base", nargs="+", default=["15m", "1h"])
    p.add_argument("--tp", type=float, default=1.5, help="take profit in ATRs")
    p.add_argument("--sl", type=float, default=1.0, help="stop loss in ATRs")
    p.add_argument("--horizon", type=int, default=20, help="max candles in a trade")
    p.add_argument("--cost", type=float, default=0.12, help="round-trip fees + slippage, %% of price")
    a = p.parse_args()
    for iv in a.base:
        lab = triple_barrier(load(a.symbol, iv), iv, a.tp, a.sl, a.horizon, a.cost)
        path = DATA_DIR / f"{a.symbol}_{iv}_labels.parquet"
        lab.to_parquet(path)
        s = summary(lab, a.tp, a.sl)
        meta = {"symbol": a.symbol, "interval": iv, "tp_atr": a.tp, "sl_atr": a.sl,
                "horizon": a.horizon, "cost_pct": a.cost, "summary": s}
        path.with_suffix(".json").write_text(json.dumps(meta, indent=2))
        print(f"{a.symbol} {iv}: {s['rows']:,} labels  break-even win rate {s['breakeven_win_rate_before_costs']}%  "
              f"median cost {s['median_cost_r']}R")
        for side in ("long", "short"):
            d = s[side]
            print(f"  {side:5}  win {d['win_rate']}%  timeouts {d['timeout_pct']}%  "
                  f"avg R {d['avg_r']:+.3f}  after costs {d['avg_r_net']:+.3f}")


if __name__ == "__main__":
    main()
