"""Phase 1: download, clean and store OHLCV candles from Binance (spot).

Usage:
    python -m tmrobo.data                       # BTCUSDT 15m/1h from 2020, 4h/1d from 2017 (listing)
    python -m tmrobo.data --symbol ETHUSDT --intervals 15m 1h --start 2021-01-01

Re-running only downloads candles newer than what is already saved.
Output: data/<SYMBOL>_<interval>.parquet and data/<SYMBOL>_<interval>_report.json

Train on the same feed you chart: these files match TradingView's BINANCE:<SYMBOL>.
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import pandas as pd
import requests

API_URL = "https://api.binance.com/api/v3/klines"
LIMIT = 1000  # max candles per request
DATA_DIR = Path(__file__).resolve().parent.parent / "data"

INTERVAL_MS = {
    "1m": 60_000,
    "5m": 300_000,
    "15m": 900_000,
    "30m": 1_800_000,
    "1h": 3_600_000,
    "4h": 14_400_000,
    "1d": 86_400_000,
}

# Higher timeframes start earlier so their EMA 200 has fully warmed up by 2020,
# like TradingView's, which computes them over all available history.
DEFAULT_START = {"4h": "2017-08-17", "1d": "2017-08-17"}

COLUMNS = ["open", "high", "low", "close", "volume", "quote_volume", "trades", "taker_buy_volume", "taker_buy_quote_volume"]


# ----------------------------------------------------------------------------
# Download
# ----------------------------------------------------------------------------

def fetch_klines(symbol: str, interval: str, start_ms: int, end_ms: int, session: requests.Session | None = None) -> list[list]:
    """Fetch raw klines in [start_ms, end_ms) by paging through the REST API."""
    s = session or requests.Session()
    step = INTERVAL_MS[interval]
    rows: list[list] = []
    cursor = start_ms
    while cursor < end_ms:
        params = {"symbol": symbol, "interval": interval, "startTime": cursor, "endTime": end_ms - 1, "limit": LIMIT}
        for attempt in range(5):
            r = s.get(API_URL, params=params, timeout=30)
            if r.status_code in (418, 429):  # rate limited: back off
                time.sleep(int(r.headers.get("Retry-After", 2 ** attempt)))
                continue
            r.raise_for_status()
            break
        else:
            raise RuntimeError(f"Binance kept rate-limiting at {cursor}")
        batch = r.json()
        if not batch:
            # No data in this window (e.g. before listing): jump ahead one page.
            cursor += step * LIMIT
            continue
        rows.extend(batch)
        cursor = int(batch[-1][0]) + step
        time.sleep(0.1)  # stay well inside rate limits
    return rows


def to_frame(rows: list[list]) -> pd.DataFrame:
    """Convert raw Binance kline rows to a typed DataFrame indexed by UTC open time."""
    if not rows:
        return pd.DataFrame(columns=COLUMNS, index=pd.DatetimeIndex([], tz="UTC", name="time"))
    raw = pd.DataFrame(rows).iloc[:, :11]
    raw.columns = ["open_time", "open", "high", "low", "close", "volume", "close_time",
                   "quote_volume", "trades", "taker_buy_volume", "taker_buy_quote_volume"]
    ts = raw["open_time"].astype("int64")
    # Binance moved some feeds to microseconds; normalise to milliseconds.
    ts = ts.where(ts < 10**14, ts // 1000)
    df = raw[COLUMNS].astype(float)
    df["trades"] = df["trades"].astype("int64")
    df.index = pd.to_datetime(ts, unit="ms", utc=True)
    df.index.name = "time"
    return df


# ----------------------------------------------------------------------------
# Clean + validate
# ----------------------------------------------------------------------------

def clean(df: pd.DataFrame, interval: str, now_ms: int | None = None) -> pd.DataFrame:
    """Sort, drop duplicates, drop the still-open candle and impossible rows.

    Gaps are NOT filled: inventing candles would create fake signals. They are reported instead.
    """
    step = pd.Timedelta(milliseconds=INTERVAL_MS[interval])
    now = pd.Timestamp(now_ms if now_ms is not None else time.time() * 1000, unit="ms", tz="UTC")
    df = df[~df.index.duplicated(keep="last")].sort_index()
    df = df[df.index + step <= now]  # only fully closed candles
    valid = (
        (df[["open", "high", "low", "close"]] > 0).all(axis=1)
        & (df["high"] >= df[["open", "close", "low"]].max(axis=1))
        & (df["low"] <= df[["open", "close"]].min(axis=1))
        & (df["volume"] >= 0)
    )
    return df[valid]


def find_gaps(df: pd.DataFrame, interval: str) -> list[dict]:
    """Return missing stretches as [{start, end, missing_bars}]."""
    step = pd.Timedelta(milliseconds=INTERVAL_MS[interval])
    if len(df) < 2:
        return []
    diffs = df.index.to_series().diff()
    gaps = []
    for t, d in diffs[diffs > step].items():
        gaps.append({"start": str(t - d + step), "end": str(t - step), "missing_bars": int(d / step) - 1})
    return gaps


def report(df: pd.DataFrame, interval: str, dropped: int) -> dict:
    gaps = find_gaps(df, interval)
    step = pd.Timedelta(milliseconds=INTERVAL_MS[interval])
    expected = int((df.index[-1] - df.index[0]) / step) + 1 if len(df) else 0
    return {
        "rows": len(df),
        "first": str(df.index[0]) if len(df) else None,
        "last": str(df.index[-1]) if len(df) else None,
        "expected_rows": expected,
        "coverage_pct": round(100 * len(df) / expected, 3) if expected else 0,
        "rows_dropped": dropped,  # invalid OHLC rows + unclosed candle
        "gap_count": len(gaps),
        "missing_bars": sum(g["missing_bars"] for g in gaps),
        "largest_gaps": sorted(gaps, key=lambda g: -g["missing_bars"])[:10],
    }


# ----------------------------------------------------------------------------
# Orchestration
# ----------------------------------------------------------------------------

def path_for(symbol: str, interval: str) -> Path:
    return DATA_DIR / f"{symbol}_{interval}.parquet"


def load(symbol: str, interval: str) -> pd.DataFrame:
    """Load a saved candle file (used by later phases)."""
    return pd.read_parquet(path_for(symbol, interval))


def update(symbol: str, interval: str, start: str) -> dict:
    DATA_DIR.mkdir(exist_ok=True)
    path = path_for(symbol, interval)
    existing = pd.read_parquet(path) if path.exists() else None
    start_ms = int(pd.Timestamp(start, tz="UTC").timestamp() * 1000)
    now_ms = int(time.time() * 1000)
    step = INTERVAL_MS[interval]

    if existing is not None and len(existing):
        first_ms = int(existing.index[0].timestamp() * 1000)
        last_ms = int(existing.index[-1].timestamp() * 1000)
        rows = fetch_klines(symbol, interval, start_ms, first_ms) if start_ms < first_ms else []  # backfill
        rows += fetch_klines(symbol, interval, last_ms + step, now_ms)                           # new candles
    else:
        rows = fetch_klines(symbol, interval, start_ms, now_ms)
    new = to_frame(rows)
    combined = pd.concat([existing, new]) if existing is not None else new
    before = len(combined[~combined.index.duplicated(keep="last")])
    cleaned = clean(combined, interval, now_ms)
    dropped = before - len(cleaned)  # invalid rows + the still-open candle
    cleaned.to_parquet(path)

    rep = report(cleaned, interval, dropped)
    rep.update({"symbol": symbol, "interval": interval, "new_rows_fetched": len(new)})
    path.with_name(f"{symbol}_{interval}_report.json").write_text(json.dumps(rep, indent=2))
    return rep


def main() -> None:
    p = argparse.ArgumentParser(description="Download and clean Binance candles.")
    p.add_argument("--symbol", default="BTCUSDT")
    p.add_argument("--intervals", nargs="+", default=["15m", "1h", "4h", "1d"], choices=list(INTERVAL_MS))
    p.add_argument("--start", default=None, help="Override start date for all intervals (YYYY-MM-DD)")
    a = p.parse_args()
    for iv in a.intervals:
        print(f"{a.symbol} {iv}: downloading...", flush=True)
        r = update(a.symbol, iv, a.start or DEFAULT_START.get(iv, "2020-01-01"))
        print(f"  {r['rows']:,} candles  {r['first']} -> {r['last']}  coverage {r['coverage_pct']}%  "
              f"gaps {r['gap_count']} ({r['missing_bars']} bars)  new {r['new_rows_fetched']:,}", flush=True)


if __name__ == "__main__":
    main()
