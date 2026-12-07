# TM Robo: ML-trained TradingView indicator

Train a model in Python on years of data, then export it to a Pine Script indicator
that shows BUY/SELL with a probability %.

## Roadmap

| Phase | What | Status |
|---|---|---|
| 1 | Data: download + clean Binance candles | ✅ done |
| 2 | Features calculated exactly like Pine (`ta.ema`, `ta.rsi`, `ta.atr`, ...) | ✅ done |
| 3 | Triple-barrier labels (TP before SL within N bars) | ✅ done |
| 4 | Find an edge: every-candle model, V9 filter, V9 on 12 coins (all fail); trend-following on 4H/Daily (passes) | ✅ |
| 4e | One-time 2026 holdout on Daily Donchian-20 | ✅ PASS |
| 5-6 | Pine v6 indicator: signals, trailing stop, tracker dashboard, alerts | ✅ [pine/TM_Robo_Trend_D20.pine](pine/TM_Robo_Trend_D20.pine) |
| 7 | Parity check: TradingView dashboard vs Python | ✅ exact match on BINANCE:BTCUSDT 1D (2026-12-07) |
| 8 | Forward test 4+ weeks (free daily checker + Mac notifications) | running from 2026-12-08 |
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

## Phase 3: labels

```bash
.venv/bin/python -m tmrobo.labels            # tp 1.5 ATR, sl 1 ATR, 20 candles, 0.12% round-trip cost
```

For every candle: enter at its close, long and short, and record whether take profit or stop loss is hit first
within the horizon (`*_win`, `*_r` in R units, `*_outcome`, `*_bars`). Conservative rules: both barriers in one
candle count as a loss, a candle opening past the stop fills at the open, labels whose window contains a
missing candle are dropped. `cost_r` is fees + slippage in R units; `*_r_net = *_r - cost_r`.

Baseline (every candle, no model), BTCUSDT 2020-2026, 0.12% cost:

| Timeframe | TP / SL (ATR) | Horizon | Median cost | Long net R | Short net R |
|---|---|---|---|---|---|
| 15m | 1.5 / 1 | 20 | 0.35R | -0.45 | -0.42 |
| 15m | 4.5 / 3 | 60 | 0.12R | -0.14 | -0.15 |
| 1h | 1.5 / 1 | 20 | 0.17R | -0.21 | -0.21 |
| 1h | 4.5 / 3 | 60 | 0.06R | -0.04 | -0.08 |

Random entries are about break-even before costs, as expected. Costs are the main hurdle, and they shrink with
wider barriers and higher timeframes. The model has to beat these numbers to be worth anything.

## Phase 4: training and walk-forward results

```bash
.venv/bin/python -m tmrobo.train                       # all configs -> reports/phase4.md
.venv/bin/python -m tmrobo.train --save <config name>  # export an lr model's weights to models/
```

Each test year (2021-2025) is predicted by a model trained only on earlier data, with label windows purged at the
boundary. 2026 is a locked holdout, never used here. The simulator holds one position at a time, includes 0.12% costs,
and takes the side with the higher win probability if it clears the threshold.

**Result (first run): no configuration has a reliable edge after costs.** 9 of 10 lose money at their best
threshold. The only positive one (1h, TP 4.5 / SL 3 ATR, logistic regression, +0.04R per trade) is not robust:
neighbouring thresholds lose, and most of its profit comes from one year. The models do rank trades slightly
better than chance (AUC 0.55-0.57 on 15m), just not by enough to pay for costs. Full tables: [reports/phase4.md](reports/phase4.md).

### Phase 4b: model as a filter on V9 signals

```bash
.venv/bin/python -m tmrobo.meta                        # -> reports/phase4b_meta.md
```

[tmrobo/v9.py](tmrobo/v9.py) ports V9's entry rules from Pine. The model only judges V9's signals ("will this one hit
TP?"), with short setups mirrored into long-equivalent features so one model learns from both sides. Pass rules were
fixed before running (enough trades, profitable at neighbouring thresholds too, at least 3 profitable years, better
than unfiltered V9).

**Result: nothing passes.** On 15m, V9 loses 0.42R per trade after costs and the filter makes it worse (too few
training examples, so the model learns noise). On 1h, V9 alone is near break-even (-0.03R) and the filter improves
steadily with the threshold (+0.27R at 0.5), but on only 31 trades, which is not evidence. Full tables:
[reports/phase4b_meta.md](reports/phase4b_meta.md).

### Phase 4c: V9 filter pooled over 12 coins

```bash
.venv/bin/python -m tmrobo.data --symbol ETHUSDT --intervals 1h 4h 1d     # repeat per coin
.venv/bin/python -m tmrobo.meta --intervals 1h --out phase4c_pooled \
  --symbols BTCUSDT ETHUSDT BNBUSDT SOLUSDT XRPUSDT ADAUSDT DOGEUSDT LTCUSDT LINKUSDT AVAXUSDT DOTUSDT TRXUSDT
```

Same rules, one position per coin at a time, 1,911 V9 signals instead of 185.

**Result: V9 has no edge on 1h, and the filter cannot find one.** Unfiltered V9 loses -0.16R per trade (TP 1.5 /
SL 1) and -0.07R (TP 3 / SL 2) across the 12 coins. The model's win rate stays near 38% at every threshold, so it
cannot tell good V9 signals from bad ones. The promising BTC-only 1h result was luck. Full tables:
[reports/phase4c_pooled.md](reports/phase4c_pooled.md).

### Phase 4d: trend-following on 4H and Daily, 12 coins

```bash
.venv/bin/python -m tmrobo.trend                       # -> reports/phase4d_trend.md
```

No ML: three textbook entries (Donchian 20 and 55 breakouts, EMA 20/50 cross) with a 3-ATR chandelier trailing
stop, untuned, on 4H and Daily, both sides and long-only, 2018 to the 2026 holdout, 0.12% costs. Pass rules fixed in
advance: 100+ trades, profitable, at least 60% profitable years, at least 7 of 12 coins profitable.

**Result: 11 of 12 configurations pass**, e.g. Daily Donchian-20 both sides: 911 trades, 43% win rate, +0.27R per
trade, profit factor 1.85, 7/8 years and 12/12 coins profitable; 4H Donchian-55 both sides: 3,285 trades, +0.10R,
profit factor 1.29, shorts profitable too (+76R). Full tables: [reports/phase4d_trend.md](reports/phase4d_trend.md).

What this edge looks like, and its caveats:
- Low win rate, big winners: the median trade loses, the top 5% of trades make all the profit.
- On Daily the profit comes from longs (shorts about break-even); on 4H shorts add to it.
- Survivorship bias: the 12 coins are today's large caps; coins that collapsed or were delisted are missing,
  which flatters long-only results most.
- 12 configurations were tested and trend-following was chosen knowing its history, so the one-time 2026 holdout
  is still the real test.

### Phase 4e: 2026 holdout (one-time) — PASS

```bash
.venv/bin/python -m tmrobo.holdout                     # -> reports/phase4e_holdout.md
```

Chosen and committed before running (commit 78c461a): Daily Donchian-20, both sides, pass if avg net R > 0 and
profit factor > 1.

| | Trades | Win rate | Avg net R | Profit factor | Max DD (R) |
|---|---|---|---|---|---|
| **2026 holdout** | 117 | 48.7% | **+0.31** | **2.07** | 10.8 |
| 2018-2025 | 911 | 43.0% | +0.27 | 1.85 | 30.9 |

11 of 12 coins profitable. 2026 was a crash year (BTC -48%, most coins -50% to -74%), and the profit came from
shorts (+39.8R) while longs lost slightly (-3.9R): the opposite of history, which is why both sides matter.
Caveats: one year and 117 trades; 12 trades were still open and are valued at the last close; shorting needs
futures, whose funding payments are not included. The holdout is now used and cannot be reused as a clean test;
from here, forward testing (live, on new candles) is the check.

## Phase 5-6: the TradingView indicator

[pine/TM_Robo_Trend_D20.pine](pine/TM_Robo_Trend_D20.pine) implements the exact rules of `tmrobo/trend.py`:
BUY/SELL labels on 20-candle breakouts (decided on candle close, no repainting), the trailing stop line,
exit labels with the result in R, a dashboard (trades, win rate, avg R, total R, profit factor, drawdown,
open trade, entry, stop, open P/L) and alerts for entries and exits.

Use it on the **1D chart of BINANCE:&lt;COIN&gt;USDT**. Defaults are the tested settings; changing them means untested rules.

## Phase 7: parity check

```bash
.venv/bin/python -m tmrobo.parity                      # expected dashboard values per coin -> reports/parity_d20.md
.venv/bin/python -m tmrobo.parity --symbols BTCUSDT --trades 10
```

Add the indicator to BINANCE:BTCUSDT 1D and compare the dashboard with the BTCUSDT row
(trades, long/short split, win rate, total R, open trade, entry, stop). They should match.

**Result (2026-12-07, BINANCE:BTCUSDT 1D): exact match.** 98 trades (55 / 43), 40.8% win rate, +0.311R,
30.5R total, profit factor 1.92, max drawdown 4.2R, open SHORT at 52,853.16 with stop 52,495.77, identical
in TradingView and Python.

## Phase 8: free daily forward test

TradingView's free plan has no alerts on custom indicators, so the same rules run daily in Python instead:

```bash
.venv/bin/python -m tmrobo.forward          # download new Daily candles, check 12 coins, Mac notification
scripts/install_daily.sh                     # run it automatically every day at 05:45 (macOS launchd)
scripts/uninstall_daily.sh                   # remove the daily job
```

Output (local, not committed): `forward/forward.md` (open trades with entry, stop and open R, plus forward-test
results for trades entered from 2026-12-08), `forward/events.csv` (every signal and exit), `forward/daily.log`.
It places no orders. Judge the forward test only after 20+ closed trades.

## Tests

```bash
.venv/bin/python -m pytest -q
```
