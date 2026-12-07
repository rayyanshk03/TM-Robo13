"""Phase 7 helper: what the TradingView indicator's dashboard should show.

Runs the same Donchian-20 + chandelier rules on all available Daily candles (no holdout cut, like
TradingView) and prints, per coin, the dashboard numbers for CLOSED trades plus the open trade.
Open BINANCE:<COIN>USDT on the 1D chart with pine/TM_Robo_Trend_D20.pine and compare.

Usage:
    python -m tmrobo.data --symbol BTCUSDT --intervals 1d      # refresh first
    python -m tmrobo.parity                                     # all 12 coins -> reports/parity_d20.md
    python -m tmrobo.parity --symbols BTCUSDT --trades 10       # also list the last 10 trades
"""

from __future__ import annotations

import argparse

import pandas as pd

from tmrobo.data import load
from tmrobo.train import ROOT
from tmrobo.trend import SYMBOLS, START, backtest, entries


def dashboard(symbol: str) -> tuple[dict, pd.DataFrame]:
    df = load(symbol, "1d")
    long_sig, short_sig = entries(df, "donchian20")
    tr = backtest(df, long_sig, short_sig, start=START)
    closed = tr[tr["closed"]]
    r = closed["r_net"]
    eq = r.cumsum()
    gl = -r[r <= 0].sum()
    open_t = tr[~tr["closed"]]
    d = {
        "coin": symbol, "last_candle": str(df.index[-1].date()),
        "trades": len(closed), "long": int((closed.side == "long").sum()), "short": int((closed.side == "short").sum()),
        "win_rate": round(100 * (r > 0).mean(), 1) if len(r) else None,
        "avg_r": round(r.mean(), 3) if len(r) else None,
        "total_r": round(r.sum(), 1),
        "profit_factor": round(r[r > 0].sum() / gl, 2) if gl > 0 else None,
        "max_dd": round((eq.cummax() - eq).max(), 1) if len(r) else 0.0,
        "open": open_t.side.iat[0].upper() if len(open_t) else "none",
        "entry": round(open_t.entry.iat[0], 6) if len(open_t) else None,
        "stop": round(tr.attrs["open_stop"], 6) if len(open_t) else None,
    }
    return d, tr


def main() -> None:
    p = argparse.ArgumentParser(description="Expected dashboard values for the Pine indicator.")
    p.add_argument("--symbols", nargs="+", default=SYMBOLS)
    p.add_argument("--trades", type=int, default=0, help="also print the last N trades per coin")
    a = p.parse_args()
    rows = []
    for s in a.symbols:
        d, tr = dashboard(s)
        rows.append(d)
        if a.trades:
            print(f"\n{s} last {a.trades} trades:")
            print(tr.tail(a.trades)[["entry_time", "exit_time", "side", "entry", "exit", "r_net", "closed"]]
                  .to_string(index=False))
    t = pd.DataFrame(rows)
    md = ["# Expected TradingView dashboard values (TM Trend D20, closed trades since 2018-01-01)", "",
          "Chart: BINANCE:<COIN>USDT, 1D. Small differences in the newest candle are normal if the data was",
          "refreshed at a different time.", "", t.to_markdown(index=False)]
    (ROOT / "reports" / "parity_d20.md").write_text("\n".join(md) + "\n")
    print()
    print(t.to_string(index=False))
    print("\nreport -> reports/parity_d20.md")


if __name__ == "__main__":
    main()
