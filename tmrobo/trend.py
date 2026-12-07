"""Phase 4d: classic trend-following rules on 4H and Daily, 12 coins.

No machine learning here: these are standard textbook rules, chosen before running and not tuned.
If one holds up, an ML filter can be tried on it later; if none do, that is the answer.

Entries (on a closed candle, enter at its close):
  donchian20  : close breaks above the highest high of the previous 20 candles (short: below lowest low)
  donchian55  : same with 55 candles
  ema20_50    : EMA20 crosses above EMA50 (short: below)
Exit: chandelier trailing stop, 3 x ATR14 below the highest high since entry (above the lowest low for
shorts). Starts at entry -/+ 3 ATR, only moves in the trade's favour. A candle opening past the stop
fills at the open. Signals are ignored while a trade is open. One trade per coin at a time.
Risk (1R) = 3 x ATR at entry. Costs 0.12% round trip.

Tested period: entries from 2018-01-01 up to the 2026 holdout (open trades are closed at the last
pre-holdout candle). Each rule is run on both sides and long-only (crypto has drifted up).

Usage:
    python -m tmrobo.trend                      # -> reports/phase4d_trend.md
"""

from __future__ import annotations

import argparse
import json

import numpy as np
import pandas as pd

from tmrobo import ta
from tmrobo.data import load
from tmrobo.train import HOLDOUT_START, ROOT, stats

SYMBOLS = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT", "ADAUSDT",
           "DOGEUSDT", "LTCUSDT", "LINKUSDT", "AVAXUSDT", "DOTUSDT", "TRXUSDT"]
INTERVALS = ["4h", "1d"]
RULES = ["donchian20", "donchian55", "ema20_50"]
MODES = ["both", "long_only"]
START = pd.Timestamp("2018-01-01", tz="UTC")
STOP_ATR = 3.0
COST_PCT = 0.12

PASS_RULES = {
    "min_trades": 100,              # pooled over all coins
    "avg_r_net_above": 0.0,
    "min_positive_year_share": 0.6,  # of calendar years with trades
    "min_positive_coins": 7,         # of 12
}


def entries(df: pd.DataFrame, rule: str) -> tuple[pd.Series, pd.Series]:
    h, l, c = df["high"], df["low"], df["close"]
    if rule.startswith("donchian"):
        n = int(rule.removeprefix("donchian"))
        upper = h.shift(1).rolling(n, min_periods=n).max()   # ta.highest(high, n)[1]
        lower = l.shift(1).rolling(n, min_periods=n).min()
        return c > upper, c < lower
    if rule == "ema20_50":
        fast, slow = ta.ema(c, 20), ta.ema(c, 50)
        above = fast > slow
        return above & ~above.shift(1, fill_value=True), ~above & above.shift(1, fill_value=False) & slow.notna()
    raise ValueError(rule)


def backtest(df: pd.DataFrame, long_sig: pd.Series, short_sig: pd.Series, stop_atr: float = STOP_ATR,
             cost_pct: float = COST_PCT, start: pd.Timestamp | None = None) -> pd.DataFrame:
    """Trailing-stop backtest. Returns one row per trade."""
    o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    atr = ta.atr(df["high"], df["low"], df["close"], 14).to_numpy()
    ls, ss = long_sig.to_numpy(bool), short_sig.to_numpy(bool)
    idx = df.index
    first = 0 if start is None else int(idx.searchsorted(start))

    trades = []
    pos = 0
    entry = risk = stop = extreme = 0.0
    entry_i = 0

    def close_trade(i, px):
        r = pos * (px - entry) / risk - cost_pct / 100 * entry / risk
        trades.append((idx[entry_i], idx[i], "long" if pos == 1 else "short", entry, px, r, i - entry_i, risk))

    for i in range(len(c)):
        if pos != 0:
            if pos == 1 and (o[i] <= stop or l[i] <= stop):
                close_trade(i, min(o[i], stop))
                pos = 0
            elif pos == -1 and (o[i] >= stop or h[i] >= stop):
                close_trade(i, max(o[i], stop))
                pos = 0
            else:
                if pos == 1:
                    extreme = max(extreme, h[i])
                    stop = max(stop, extreme - stop_atr * atr[i])
                else:
                    extreme = min(extreme, l[i])
                    stop = min(stop, extreme + stop_atr * atr[i])
                continue
            continue  # no re-entry on the exit candle
        if i < first or np.isnan(atr[i]) or atr[i] <= 0:
            continue
        side = 1 if ls[i] else -1 if ss[i] else 0
        if side:
            pos, entry_i, entry = side, i, c[i]
            risk = stop_atr * atr[i]
            stop = entry - side * risk
            extreme = entry
    still_open = pos != 0
    if still_open:  # close at the last candle we are allowed to see
        close_trade(len(c) - 1, c[-1])

    cols = ["entry_time", "exit_time", "side", "entry", "exit", "r_net", "bars", "risk"]
    out = pd.DataFrame(trades, columns=cols)
    out["win"] = (out["r_net"] > 0).astype(float)
    out["closed"] = True
    if still_open:
        out.loc[out.index[-1], "closed"] = False
        out.attrs["open_stop"] = stop  # trailing stop of the open trade (for comparing with the chart)
    return out


def run(rule: str, interval: str, mode: str, symbols=SYMBOLS) -> pd.DataFrame:
    parts = []
    for s in symbols:
        df = load(s, interval)
        df = df[df.index < HOLDOUT_START]
        long_sig, short_sig = entries(df, rule)
        if mode == "long_only":
            short_sig = short_sig & False
        t = backtest(df, long_sig, short_sig, start=START)
        parts.append(t.assign(symbol=s))
    return pd.concat(parts).sort_values("entry_time", kind="stable").reset_index(drop=True)


def evaluate(rule: str, interval: str, mode: str) -> dict:
    tr = run(rule, interval, mode)
    months = (HOLDOUT_START - START).days / 30.44
    s = stats(tr.rename(columns={"entry_time": "time"}), months)
    yearly = {int(y): round(g["r_net"].sum(), 1) for y, g in tr.groupby(tr["entry_time"].dt.year)}
    coins = {c: round(g["r_net"].sum(), 1) for c, g in tr.groupby("symbol")}
    s["avg_bars"] = round(tr["bars"].mean(), 1)
    s["best_trade_r"] = round(tr["r_net"].max(), 1)
    pos_years = sum(v > 0 for v in yearly.values())
    pos_coins = sum(v > 0 for v in coins.values())

    reasons = []
    if s["trades"] < PASS_RULES["min_trades"]:
        reasons.append("too few trades")
    if s["avg_r_net"] <= PASS_RULES["avg_r_net_above"]:
        reasons.append("not profitable")
    if pos_years < PASS_RULES["min_positive_year_share"] * len(yearly):
        reasons.append(f"only {pos_years}/{len(yearly)} profitable years")
    if pos_coins < PASS_RULES["min_positive_coins"]:
        reasons.append(f"only {pos_coins}/12 profitable coins")
    # Without its single best trade, is it still profitable? (guards against one lucky outlier)
    s["total_r_without_best"] = round(tr["r_net"].sum() - tr["r_net"].max(), 1)
    return {"name": f"{interval}_{rule}_{mode}", "stats": s, "yearly": yearly, "coins": coins,
            "positive_years": f"{pos_years}/{len(yearly)}", "positive_coins": f"{pos_coins}/{len(coins)}",
            "verdict": "PASS" if not reasons else "; ".join(reasons)}


def report(results: list[dict]) -> str:
    L = ["# Phase 4d: trend-following on 4H and Daily, 12 coins", "",
         f"Entries {START.date()} to {HOLDOUT_START.date()} (holdout untouched), chandelier stop {STOP_ATR} ATR, "
         f"1R = {STOP_ATR} ATR at entry, {COST_PCT}% costs, one trade per coin at a time. Rules not tuned.", "",
         "Pass rules, fixed before running: " + json.dumps(PASS_RULES), "",
         "12 configurations are tested, so one passing by luck is possible: a pass still needs the 2026 holdout.", "",
         "| Config | Trades | Win rate | Avg net R | Total R | Total R w/o best trade | PF | Max DD (R) | Avg bars | Profitable years | Profitable coins | Verdict |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in sorted(results, key=lambda r: -r["stats"]["avg_r_net"]):
        s = r["stats"]
        L.append(f"| {r['name']} | {s['trades']} | {s['win_rate']}% | {s['avg_r_net']} | {s['total_r']} | "
                 f"{s['total_r_without_best']} | {s['profit_factor']} | {s['max_dd_r']} | {s['avg_bars']} | "
                 f"{r['positive_years']} | {r['positive_coins']} | {r['verdict']} |")
    for r in results:
        L += ["", f"## {r['name']}", "",
              "R by year: " + ", ".join(f"{y}: {v:+}" for y, v in r["yearly"].items()), "",
              "R by coin: " + ", ".join(f"{c.removesuffix('USDT')}: {v:+}" for c, v in r["coins"].items())]
    return "\n".join(L) + "\n"


def main() -> None:
    argparse.ArgumentParser(description="Trend-following test.").parse_args()
    results = []
    for iv in INTERVALS:
        for rule in RULES:
            for mode in MODES:
                r = evaluate(rule, iv, mode)
                results.append(r)
                s = r["stats"]
                print(f"{r['name']:26} trades {s['trades']:5}  win {s['win_rate']:5}%  avg net R {s['avg_r_net']:+.3f}  "
                      f"PF {s['profit_factor']}  years {r['positive_years']}  coins {r['positive_coins']}  -> {r['verdict']}",
                      flush=True)
    (ROOT / "reports" / "phase4d_trend.md").write_text(report(results))
    (ROOT / "reports" / "phase4d_trend.json").write_text(json.dumps(results, indent=2, default=str))
    print("report -> reports/phase4d_trend.md")


if __name__ == "__main__":
    main()
