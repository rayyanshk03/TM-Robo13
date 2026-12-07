# Phase 4b: model as a filter on V9 signals

Walk-forward over 2021-2025, holdout from 2026-01-01 untouched, one position at a time, V9's 2-candle cooldown, 0.12% costs. Threshold 0.0 = every V9 signal (baseline).

Pass rules, fixed before running: {"min_trades": 60, "neighbours_positive": true, "min_positive_years": 3, "must_beat_baseline": true}

## 15m_1.5_1_20_lr

591 V9 signals, 509 in test years, base win rate 37.3%.

| Threshold | Trades | Win rate | Avg net R | Total R | PF | Max DD | R by year | Verdict |
|---|---|---|---|---|---|---|---|---|
| 0.0 | 388 | 37.9% | -0.418 | -162.0 | 0.5 | 160.9 | 2021: -17.0, 2022: -37.0, 2023: -45.8, 2024: -37.8, 2025: -24.4 | baseline |
| 0.3 | 281 | 36.3% | -0.491 | -137.9 | 0.44 | 138.5 | 2021: -12.2, 2022: -35.7, 2023: -35.0, 2024: -28.7, 2025: -26.2 | not profitable; neighbour threshold loses; only 0 profitable years; no better than unfiltered V9 |
| 0.35 | 214 | 35.5% | -0.52 | -111.3 | 0.42 | 111.7 | 2021: -11.2, 2022: -29.9, 2023: -27.3, 2024: -29.7, 2025: -13.1 | not profitable; neighbour threshold loses; only 0 profitable years; no better than unfiltered V9 |
| 0.4 | 130 | 33.8% | -0.608 | -79.1 | 0.36 | 81.9 | 2021: -3.8, 2022: -21.1, 2023: -24.0, 2024: -19.7, 2025: -10.5 | not profitable; neighbour threshold loses; only 0 profitable years; no better than unfiltered V9 |
| 0.45 | 72 | 33.3% | -0.646 | -46.5 | 0.34 | 53.1 | 2021: +3.7, 2022: -20.8, 2023: -11.4, 2024: -15.9, 2025: -2.1 | not profitable; neighbour threshold loses; only 1 profitable years; no better than unfiltered V9 |
| 0.5 | 31 | 45.2% | -0.365 | -11.3 | 0.57 | 17.6 | 2021: +2.6, 2022: -7.6, 2023: -2.8, 2024: -3.5, 2025: +0.1 | too few trades |

## 15m_3_2_40_lr

591 V9 signals, 509 in test years, base win rate 33.8%.

| Threshold | Trades | Win rate | Avg net R | Total R | PF | Max DD | R by year | Verdict |
|---|---|---|---|---|---|---|---|---|
| 0.0 | 371 | 34.5% | -0.217 | -80.7 | 0.68 | 81.2 | 2021: -15.0, 2022: -19.2, 2023: -19.5, 2024: -21.3, 2025: -5.7 | baseline |
| 0.3 | 258 | 33.7% | -0.256 | -66.1 | 0.64 | 75.0 | 2021: -4.1, 2022: -16.2, 2023: -18.4, 2024: -15.8, 2025: -11.7 | not profitable; neighbour threshold loses; only 0 profitable years; no better than unfiltered V9 |
| 0.35 | 175 | 34.3% | -0.275 | -48.1 | 0.62 | 58.9 | 2021: -2.5, 2022: -8.3, 2023: -11.0, 2024: -16.5, 2025: -9.8 | not profitable; neighbour threshold loses; only 0 profitable years; no better than unfiltered V9 |
| 0.4 | 117 | 29.9% | -0.39 | -45.7 | 0.5 | 52.1 | 2021: -5.5, 2022: -3.4, 2023: -13.5, 2024: -12.4, 2025: -11.0 | not profitable; neighbour threshold loses; only 0 profitable years; no better than unfiltered V9 |
| 0.45 | 54 | 31.5% | -0.362 | -19.5 | 0.54 | 23.3 | 2021: -3.4, 2022: +1.1, 2023: -6.0, 2024: -4.9, 2025: -6.4 | too few trades |
| 0.5 | 23 | 30.4% | -0.34 | -7.8 | 0.56 | 13.1 | 2021: -2.1, 2022: -5.1, 2023: +0.6, 2025: -1.2 | too few trades |

## 1h_1.5_1_20_lr

185 V9 signals, 84 in test years, base win rate 44.0%.

| Threshold | Trades | Win rate | Avg net R | Total R | PF | Max DD | R by year | Verdict |
|---|---|---|---|---|---|---|---|---|
| 0.0 | 65 | 46.2% | -0.034 | -2.2 | 0.95 | 8.2 | 2023: -1.4, 2024: +4.0, 2025: -4.8 | baseline |
| 0.3 | 58 | 48.3% | 0.011 | 0.6 | 1.02 | 7.7 | 2023: -0.4, 2024: +3.5, 2025: -2.6 | too few trades |
| 0.35 | 53 | 47.2% | -0.018 | -0.9 | 0.97 | 7.7 | 2023: +0.7, 2024: +3.4, 2025: -5.0 | too few trades |
| 0.4 | 48 | 50.0% | 0.048 | 2.3 | 1.08 | 5.5 | 2023: +0.7, 2024: +3.2, 2025: -1.6 | too few trades |
| 0.45 | 39 | 51.3% | 0.053 | 2.1 | 1.09 | 6.3 | 2023: +2.9, 2024: +2.0, 2025: -2.8 | too few trades |
| 0.5 | 31 | 58.1% | 0.267 | 8.3 | 1.56 | 6.4 | 2023: +4.0, 2024: +3.2, 2025: +1.1 | too few trades |

## 1h_3_2_40_lr

184 V9 signals, 83 in test years, base win rate 32.5%.

| Threshold | Trades | Win rate | Avg net R | Total R | PF | Max DD | R by year | Verdict |
|---|---|---|---|---|---|---|---|---|
| 0.0 | 58 | 36.2% | -0.032 | -1.8 | 0.94 | 6.6 | 2023: -0.9, 2024: +2.6, 2025: -3.6 | baseline |
| 0.3 | 36 | 33.3% | -0.248 | -8.9 | 0.65 | 9.0 | 2023: -2.1, 2024: -4.3, 2025: -2.5 | too few trades |
| 0.35 | 26 | 26.9% | -0.372 | -9.7 | 0.5 | 10.7 | 2023: -0.2, 2024: -5.4, 2025: -4.1 | too few trades |
| 0.4 | 15 | 40.0% | -0.047 | -0.7 | 0.92 | 5.5 | 2023: +2.0, 2024: -4.4, 2025: +1.7 | too few trades |
| 0.45 | 8 | 25.0% | -0.361 | -2.9 | 0.5 | 3.3 | 2023: +0.4, 2024: -2.2, 2025: -1.1 | too few trades |
| 0.5 | 6 | 33.3% | -0.32 | -1.9 | 0.59 | 2.4 | 2023: +0.3, 2024: -1.1, 2025: -1.1 | too few trades |
