# Phase 4e: 2026 holdout (one-time test)

Config: 1d donchian20, both sides, 3-ATR chandelier stop, 12 coins, 0.12% costs. Entries 2026-01-01 to 2026-12-06 (11.1 months).

Pass rule fixed before running: {"avg_r_net_above": 0.0, "profit_factor_above": 1.0}

## Verdict: PASS

| | Trades | Win rate | Avg net R | Total R | Profit factor | Max DD (R) |
|---|---|---|---|---|---|---|
| 2026 holdout | 117 | 48.7% | 0.306 | 35.8 | 2.07 | 10.8 |
| 2018-2025 (for comparison) | 911 | 43.0% | 0.267 | 243.3 | 1.85 | 30.9 |

R by side: {'long': -3.9, 'short': 39.8}. Trades still open at the last candle (closed at its price): 12.

R by coin: ADA: -0.2, AVAX: +1.5, BNB: +3.2, BTC: +6.7, DOGE: +2.6, DOT: +2.3, ETH: +5.3, LINK: +1.9, LTC: +3.5, SOL: +2.1, TRX: +4.7, XRP: +2.2

Market context, price change in 2026: BTC: -47.7%, ETH: -52.3%, BNB: -46.9%, SOL: -51.8%, XRP: -59.1%, ADA: -63.8%, DOGE: -61.3%, LTC: -56.6%, LINK: -40.1%, AVAX: -58.3%, DOT: -73.8%, TRX: -8.0%
