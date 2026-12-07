# Phase 4b: model as a filter on V9 signals

Walk-forward over 2021-2025, holdout from 2026-01-01 untouched, one position at a time, V9's 2-candle cooldown, 0.12% costs. Threshold 0.0 = every V9 signal (baseline).

Pass rules, fixed before running: {"min_trades": 60, "neighbours_positive": true, "min_positive_years": 3, "must_beat_baseline": true}

## 1h_1.5_1_20_lr

1911 V9 signals, 1752 in test years, base win rate 38.0%.

| Threshold | Trades | Win rate | Avg net R | Total R | PF | Max DD | R by year | Verdict |
|---|---|---|---|---|---|---|---|---|
| 0.0 | 1340 | 38.4% | -0.163 | -218.5 | 0.76 | 255.4 | 2021: -12.1, 2022: -63.5, 2023: -76.7, 2024: -41.5, 2025: -24.7 | baseline |
| 0.3 | 1191 | 38.4% | -0.165 | -196.9 | 0.76 | 228.4 | 2021: -7.5, 2022: -54.6, 2023: -69.6, 2024: -32.1, 2025: -33.1 | not profitable; neighbour threshold loses; only 0 profitable years; no better than unfiltered V9 |
| 0.35 | 1000 | 39.2% | -0.148 | -147.6 | 0.78 | 177.3 | 2021: -3.6, 2022: -42.1, 2023: -63.8, 2024: -18.7, 2025: -19.4 | not profitable; neighbour threshold loses; only 0 profitable years |
| 0.4 | 686 | 39.4% | -0.144 | -98.8 | 0.79 | 112.2 | 2021: -7.1, 2022: -36.6, 2023: -40.1, 2024: -3.3, 2025: -11.7 | not profitable; neighbour threshold loses; only 0 profitable years |
| 0.45 | 358 | 38.3% | -0.155 | -55.5 | 0.77 | 68.1 | 2021: +2.5, 2022: -26.2, 2023: -22.4, 2024: -6.0, 2025: -3.3 | not profitable; neighbour threshold loses; only 1 profitable years |
| 0.5 | 184 | 37.5% | -0.178 | -32.8 | 0.74 | 42.1 | 2021: +3.9, 2022: -18.0, 2023: -10.2, 2024: -0.1, 2025: -8.4 | not profitable; neighbour threshold loses; only 1 profitable years; no better than unfiltered V9 |

Total R by coin:

| Threshold | BTCUSDT | ETHUSDT | BNBUSDT | SOLUSDT | XRPUSDT | ADAUSDT | DOGEUSDT | LTCUSDT | LINKUSDT | AVAXUSDT | DOTUSDT | TRXUSDT |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0.0 | -7.3 | -44.2 | -46.7 | -11.7 | -17.2 | -13.2 | -13.3 | -33.9 | +34.6 | -14.0 | -26.7 | -24.9 |
| 0.3 | -2.4 | -37.0 | -49.9 | -12.1 | -9.0 | -14.4 | -14.9 | -25.2 | +24.6 | -10.5 | -24.0 | -21.9 |
| 0.35 | -4.2 | -32.6 | -46.1 | -3.7 | -7.7 | -10.6 | -9.0 | -15.8 | +16.1 | -5.2 | -17.6 | -11.3 |
| 0.4 | -8.7 | -30.0 | -34.5 | -4.2 | +1.4 | -4.9 | -6.0 | -0.3 | +8.6 | -5.9 | -6.4 | -7.8 |
| 0.45 | +0.1 | -6.2 | -15.4 | -0.4 | -0.3 | -7.5 | -5.5 | -10.0 | +2.5 | -1.4 | -5.3 | -6.0 |
| 0.5 | -3.8 | +1.8 | -9.2 | -0.1 | +1.0 | -4.2 | -4.5 | -5.6 | +1.6 | -0.1 | +2.6 | -12.3 |

## 1h_3_2_40_lr

1905 V9 signals, 1747 in test years, base win rate 36.6%.

| Threshold | Trades | Win rate | Avg net R | Total R | PF | Max DD | R by year | Verdict |
|---|---|---|---|---|---|---|---|---|
| 0.0 | 1243 | 36.0% | -0.067 | -83.5 | 0.89 | 119.4 | 2021: -2.5, 2022: -32.9, 2023: -38.2, 2024: -0.4, 2025: -9.4 | baseline |
| 0.3 | 1057 | 36.0% | -0.071 | -75.1 | 0.88 | 107.7 | 2021: +4.4, 2022: -28.8, 2023: -38.2, 2024: -0.9, 2025: -11.6 | not profitable; neighbour threshold loses; only 1 profitable years; no better than unfiltered V9 |
| 0.35 | 820 | 36.2% | -0.077 | -63.0 | 0.87 | 99.3 | 2021: +6.9, 2022: -20.0, 2023: -49.5, 2024: -0.7, 2025: +0.3 | not profitable; neighbour threshold loses; only 2 profitable years; no better than unfiltered V9 |
| 0.4 | 507 | 35.5% | -0.091 | -45.9 | 0.85 | 74.6 | 2021: +5.3, 2022: -24.0, 2023: -35.2, 2024: +8.0, 2025: -0.0 | not profitable; neighbour threshold loses; only 2 profitable years; no better than unfiltered V9 |
| 0.45 | 244 | 32.8% | -0.156 | -38.1 | 0.76 | 57.5 | 2021: +5.7, 2022: -26.4, 2023: -24.4, 2024: +3.5, 2025: +3.5 | not profitable; neighbour threshold loses; no better than unfiltered V9 |
| 0.5 | 98 | 27.6% | -0.29 | -28.4 | 0.59 | 35.5 | 2021: +1.9, 2022: -17.9, 2023: -6.1, 2024: -3.4, 2025: -2.9 | not profitable; neighbour threshold loses; only 1 profitable years; no better than unfiltered V9 |

Total R by coin:

| Threshold | BTCUSDT | ETHUSDT | BNBUSDT | SOLUSDT | XRPUSDT | ADAUSDT | DOGEUSDT | LTCUSDT | LINKUSDT | AVAXUSDT | DOTUSDT | TRXUSDT |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0.0 | -13.4 | -39.2 | -26.3 | +7.8 | -1.4 | +10.8 | -8.1 | -16.9 | +12.4 | +1.7 | +2.7 | -13.6 |
| 0.3 | -5.9 | -30.0 | -25.8 | -3.1 | +1.9 | +14.3 | -9.5 | -16.0 | +12.2 | +10.0 | -7.5 | -15.8 |
| 0.35 | -5.5 | -19.6 | -24.1 | -3.6 | +1.4 | +16.3 | -8.0 | -11.9 | +10.2 | +8.4 | -13.0 | -13.5 |
| 0.4 | -3.2 | -17.7 | -18.8 | -4.4 | -3.5 | +13.1 | +2.4 | -10.6 | -3.3 | +5.8 | -3.2 | -2.6 |
| 0.45 | +1.7 | -8.5 | -7.4 | -0.3 | -1.3 | -1.8 | -2.2 | -2.2 | -2.5 | -1.2 | -8.0 | -4.2 |
| 0.5 | -10.4 | +1.1 | -4.5 | +2.3 | -3.7 | -2.0 | -3.5 | +0.8 | -1.6 | -1.8 | -3.5 | -1.6 |
