"""Phase 8: free daily forward test with Mac notifications (no TradingView alerts needed).

Run once a day after the daily candle closes (00:00 UTC = 05:30 India time):
    python -m tmrobo.forward

What it does:
1. Downloads the newest Daily candles for the 12 coins (Binance public data, free).
2. Runs the exact rules of the indicator (tmrobo/trend.py, identical to pine/TM_Robo_Trend_D20.pine).
3. Finds what happened since the last run: new BUY/SELL signals and exits.
4. Shows a Mac notification and writes forward/forward.md (open trades + forward-test results)
   and forward/events.csv (every signal and exit, in order).

Forward-test results only count trades entered on or after FORWARD_START, i.e. candles that did not
exist when the strategy was chosen. This is a paper-trading log: it places no orders.
"""

from __future__ import annotations

import argparse
import csv
import json
import subprocess
from pathlib import Path

import pandas as pd

from tmrobo.data import load, update
from tmrobo.train import ROOT
from tmrobo.trend import START, SYMBOLS, backtest, entries

FORWARD_START = pd.Timestamp("2026-12-08", tz="UTC")
OUT = ROOT / "forward"
EXPECTED = "+0.27R per trade, PF 1.85, 43% win rate (2018-2025); +0.31R, PF 2.07 (2026 holdout)"


def coin(s: str) -> str:
    return s.removesuffix("USDT")


def notify(title: str, text: str) -> None:
    """macOS notification (silently skipped elsewhere)."""
    safe = text.replace("\\", "").replace('"', "'")
    try:
        subprocess.run(["osascript", "-e", f'display notification "{safe}" with title "{title}"'],
                       check=False, capture_output=True, timeout=10)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass


def run(refresh: bool = True, quiet: bool = False) -> dict:
    OUT.mkdir(exist_ok=True)
    state_path = OUT / "state.json"
    state = json.loads(state_path.read_text()) if state_path.exists() else {}
    first_run = not state

    events, open_rows, fwd = [], [], []
    for s in SYMBOLS:
        if refresh:
            update(s, "1d", "2017-08-17")
        df = load(s, "1d")
        long_sig, short_sig = entries(df, "donchian20")
        tr = backtest(df, long_sig, short_sig, start=START)
        last = df.index[-1]
        prev = pd.Timestamp(state[s]) if s in state else last

        for _, t in tr.iterrows():
            if t.entry_time > prev:
                events.append({"candle": str(t.entry_time.date()), "coin": coin(s),
                               "event": "BUY" if t.side == "long" else "SELL",
                               "price": round(t.entry, 6), "r": ""})
            if t.closed and t.exit_time > prev:
                events.append({"candle": str(t.exit_time.date()), "coin": coin(s), "event": f"EXIT {t.side}",
                               "price": round(t.exit, 6), "r": round(t.r_net, 2)})

        open_t = tr[~tr["closed"]]
        if len(open_t):
            t = open_t.iloc[-1]
            sign = 1 if t.side == "long" else -1
            open_rows.append({"coin": coin(s), "side": t.side.upper(), "since": str(t.entry_time.date()),
                              "entry": round(t.entry, 6), "stop": round(tr.attrs["open_stop"], 6),
                              "last_close": round(df["close"].iat[-1], 6),
                              "open_r": round(sign * (df["close"].iat[-1] - t.entry) / t.risk, 2)})
        f = tr[tr["entry_time"] >= FORWARD_START]
        if len(f):
            fwd.append(f.assign(coin=coin(s)))
        state[s] = str(last)

    events.sort(key=lambda e: (e["candle"], e["coin"]))
    fwd_df = pd.concat(fwd) if fwd else pd.DataFrame(columns=["closed", "r_net"])
    closed = fwd_df[fwd_df["closed"] == True]  # noqa: E712
    r = closed["r_net"].astype(float) if len(closed) else pd.Series(dtype=float)
    summary = {
        "closed_trades": len(closed), "open_trades": int((fwd_df["closed"] == False).sum()) if len(fwd_df) else 0,  # noqa: E712
        "win_rate": round(100 * (r > 0).mean(), 1) if len(r) else None,
        "avg_r": round(r.mean(), 3) if len(r) else None,
        "total_r": round(r.sum(), 2) if len(r) else 0.0,
    }

    # files
    if events:
        log = OUT / "events.csv"
        new_file = not log.exists()
        with log.open("a", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=["candle", "coin", "event", "price", "r"])
            if new_file:
                w.writeheader()
            w.writerows(events)
    state_path.write_text(json.dumps(state, indent=2))
    last_candle = max(pd.Timestamp(v) for v in state.values()).date()
    L = [f"# TM Trend D20: forward test", "",
         f"Updated through the {last_candle} daily candle. Forward test counts entries from {FORWARD_START.date()}.",
         f"Expected (backtest): {EXPECTED}.", "",
         "## Forward-test results", "",
         f"Closed trades: {summary['closed_trades']}, open: {summary['open_trades']}, "
         f"win rate: {summary['win_rate'] if summary['win_rate'] is not None else 'n/a'}%, "
         f"avg R: {summary['avg_r'] if summary['avg_r'] is not None else 'n/a'}, total R: {summary['total_r']}.",
         "Judge it only after 20+ closed trades; a few trades say almost nothing.", "",
         "## Open trades right now (all coins, including ones entered before the forward test)", "",
         pd.DataFrame(open_rows).to_markdown(index=False) if open_rows else "None.", "",
         "## Events this run", "",
         pd.DataFrame(events).to_markdown(index=False) if events else ("First run: baseline recorded." if first_run else "No new signals or exits.")]
    (OUT / "forward.md").write_text("\n".join(L) + "\n")

    # notification
    if events:
        parts = [f"{e['event']} {e['coin']}" + (f" {e['r']:+}R" if e["r"] != "" else "") for e in events]
        text = ", ".join(parts[:6]) + (f" (+{len(parts) - 6} more)" if len(parts) > 6 else "")
    else:
        text = "First run done, baseline saved." if first_run else "No new signals today."
    text += f" Open trades: {len(open_rows)}."
    if not quiet:
        notify("TM Trend D20", text)
    return {"events": events, "open": open_rows, "summary": summary, "text": text}


def main() -> None:
    p = argparse.ArgumentParser(description="Daily forward test with notifications.")
    p.add_argument("--no-refresh", action="store_true", help="use saved candles, don't download")
    p.add_argument("--quiet", action="store_true", help="no Mac notification")
    a = p.parse_args()
    res = run(refresh=not a.no_refresh, quiet=a.quiet)
    print(res["text"])
    print(f"report -> {(OUT / 'forward.md').relative_to(ROOT)}")


if __name__ == "__main__":
    main()
