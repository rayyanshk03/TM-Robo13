"""Phase 4e: the one-time 2026 holdout test.

Chosen before running (2026-12-07): Daily Donchian-20 breakout, both sides, 3-ATR chandelier stop,
12 coins, 0.12% costs. Exactly the rules tested on 2018-2025; nothing changed.

Only entries on or after HOLDOUT_START count. Indicators may use earlier candles (they are past data),
no parameters are fitted. Trades still open at the last candle are closed at its close.

Pass rule, fixed before running: average net R per trade > 0 AND profit factor > 1.
Context (not part of pass/fail): the 2018-2025 result was +0.267R per trade, profit factor 1.85.

Run once:
    python -m tmrobo.holdout                    # -> reports/phase4e_holdout.md
"""

from __future__ import annotations

import json

import pandas as pd

from tmrobo.data import load
from tmrobo.train import HOLDOUT_START, ROOT, stats
from tmrobo.trend import SYMBOLS, backtest, entries

RULE, INTERVAL, MODE = "donchian20", "1d", "both"
PASS = {"avg_r_net_above": 0.0, "profit_factor_above": 1.0}
HISTORY = {"avg_r_net": 0.267, "profit_factor": 1.85, "win_rate": 43.0}


def main() -> None:
    parts, moves = [], {}
    for s in SYMBOLS:
        df = load(s, INTERVAL)
        long_sig, short_sig = entries(df, RULE)
        parts.append(backtest(df, long_sig, short_sig, start=HOLDOUT_START).assign(symbol=s))
        h = df[df.index >= HOLDOUT_START]["close"]
        moves[s] = round(100 * (h.iloc[-1] / h.iloc[0] - 1), 1)  # market context only
    tr = pd.concat(parts).sort_values("entry_time", kind="stable").reset_index(drop=True)
    end = max(p["exit_time"].max() for p in parts if len(p))
    months = (end - HOLDOUT_START).days / 30.44
    s = stats(tr.rename(columns={"entry_time": "time"}), months)
    coins = {c.removesuffix("USDT"): round(g["r_net"].sum(), 1) for c, g in tr.groupby("symbol")}
    sides = {k: float(round(g["r_net"].sum(), 1)) for k, g in tr.groupby("side")}
    still_open = int((tr["exit_time"] == end).sum())
    passed = s["avg_r_net"] > PASS["avg_r_net_above"] and (s["profit_factor"] or 0) > PASS["profit_factor_above"]

    L = ["# Phase 4e: 2026 holdout (one-time test)", "",
         f"Config: {INTERVAL} {RULE}, {MODE} sides, 3-ATR chandelier stop, 12 coins, 0.12% costs. "
         f"Entries {HOLDOUT_START.date()} to {end.date()} ({months:.1f} months).", "",
         "Pass rule fixed before running: " + json.dumps(PASS), "",
         f"## Verdict: {'PASS' if passed else 'FAIL'}", "",
         "| | Trades | Win rate | Avg net R | Total R | Profit factor | Max DD (R) |", "|---|---|---|---|---|---|---|",
         f"| 2026 holdout | {s['trades']} | {s['win_rate']}% | {s['avg_r_net']} | {s['total_r']} | {s['profit_factor']} | {s['max_dd_r']} |",
         f"| 2018-2025 (for comparison) | 911 | {HISTORY['win_rate']}% | {HISTORY['avg_r_net']} | 243.3 | {HISTORY['profit_factor']} | 30.9 |", "",
         f"R by side: {sides}. Trades still open at the last candle (closed at its price): {still_open}.", "",
         "R by coin: " + ", ".join(f"{c}: {v:+}" for c, v in coins.items()), "",
         "Market context, price change in 2026: " + ", ".join(f"{c.removesuffix('USDT')}: {v:+}%" for c, v in moves.items())]
    (ROOT / "reports" / "phase4e_holdout.md").write_text("\n".join(L) + "\n")
    tr.to_csv(ROOT / "reports" / "phase4e_holdout_trades.csv", index=False)
    print("\n".join(L))


if __name__ == "__main__":
    main()
