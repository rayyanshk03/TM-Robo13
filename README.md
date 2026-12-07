# TM Robo: ML-trained TradingView indicator

Train a model in Python on years of data, then export it to a Pine Script indicator
that shows BUY/SELL with a probability %.

## Roadmap

| Phase | What | Status |
|---|---|---|
| 1 | Data: download + clean Binance candles | ✅ done |
| 2 | Features calculated exactly like Pine (`ta.ema`, `ta.rsi`, `ta.atr`, ...) | ✅ done |
| 3 | Triple-barrier labels (TP before SL within N bars) | next |
| 4 | Train exportable model (logistic regression / small trees), walk-forward | |
| 5 | Auto-export trained model to Pine v6 | |
| 6 | Indicator: probability, signals, TP/SL, tracker dashboard | |
| 7 | Parity check: TradingView values vs Python | |
| 8 | Forward test 4+ weeks | |
| 9 | Monthly retraining, more symbols (ETH, EURUSD, ...) | |

## Setup

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## Phase 1: data

```bash
.venv/bin/python -m tmrobo.data
```

Downloads BTCUSDT 15m and 1h candles from 2020-01-01, and 4h and 1d from the 2017 listing (so their EMA 200 is warmed up), into `data/` (about 25 MB, not committed).
Re-running only fetches new candles. Options: `--symbol ETHUSDT --intervals 15m 1h --start 2021-01-01`.

Each file gets a `_report.json` with coverage and gaps. Gaps (Binance maintenance outages)
are reported, never filled, because invented candles would create fake signals.

**Chart `BINANCE:BTCUSDT` in TradingView**: the indicator only matches the model on the same feed it was trained on.

## Phase 2: features

```bash
.venv/bin/python -m tmrobo.features
```

Builds 31 features per closed candle for the 15m and 1h base timeframes into `data/BTCUSDT_<tf>_features.parquet`.
The full list with formulas is `FEATURES` in [tmrobo/features.py](tmrobo/features.py).

- [tmrobo/ta.py](tmrobo/ta.py) reimplements Pine's `ta.ema`, `ta.rma`, `ta.rsi`, `ta.atr`, `ta.dmi`, `ta.macd`, `ta.stdev` and friends
  with Pine's own warm-up and `na` rules, so the indicator will compute the same numbers as the model.
- Every feature is a ratio or oscillator (no raw prices).
- 4H and Daily features use the last **completed** candle, like `request.security(..., expr[1], lookahead=barmerge.lookahead_on)`.
  A test rebuilds features with data cut off mid-candle and checks nothing changes, which proves no future data leaks in.
- The first 1500 base candles are dropped so EMA 200 has converged.

## Tests

```bash
.venv/bin/python -m pytest -q
```
