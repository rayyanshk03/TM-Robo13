# Phase 4d: trend-following on 4H and Daily, 12 coins

Entries 2018-01-01 to 2026-01-01 (holdout untouched), chandelier stop 3.0 ATR, 1R = 3.0 ATR at entry, 0.12% costs, one trade per coin at a time. Rules not tuned.

Pass rules, fixed before running: {"min_trades": 100, "avg_r_net_above": 0.0, "min_positive_year_share": 0.6, "min_positive_coins": 7}

12 configurations are tested, so one passing by luck is possible: a pass still needs the 2026 holdout.

| Config | Trades | Win rate | Avg net R | Total R | Total R w/o best trade | PF | Max DD (R) | Avg bars | Profitable years | Profitable coins | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1d_donchian55_long_only | 331 | 45.6% | 0.519 | 171.9 | 150.1 | 2.56 | 19.3 | 14.2 | 5/8 | 11/12 | PASS |
| 1d_donchian20_long_only | 512 | 45.7% | 0.474 | 242.7 | 220.9 | 2.46 | 22.5 | 15.5 | 6/8 | 12/12 | PASS |
| 1d_ema20_50_long_only | 245 | 39.6% | 0.377 | 92.3 | 80.8 | 2.19 | 14.8 | 15.8 | 4/8 | 10/12 | only 4/8 profitable years |
| 1d_donchian55_both | 552 | 42.0% | 0.324 | 178.8 | 157.1 | 2.05 | 24.1 | 17.4 | 7/8 | 10/12 | PASS |
| 1d_ema20_50_both | 440 | 44.1% | 0.285 | 125.5 | 114.0 | 2.04 | 15.7 | 20.9 | 6/8 | 12/12 | PASS |
| 1d_donchian20_both | 911 | 43.0% | 0.267 | 243.3 | 221.6 | 1.85 | 30.9 | 18.4 | 7/8 | 12/12 | PASS |
| 4h_donchian55_long_only | 1836 | 37.3% | 0.129 | 236.7 | 223.5 | 1.37 | 38.3 | 16.1 | 7/8 | 10/12 | PASS |
| 4h_donchian20_long_only | 3047 | 37.6% | 0.115 | 350.3 | 329.3 | 1.34 | 62.5 | 17.4 | 7/8 | 10/12 | PASS |
| 4h_donchian55_both | 3285 | 38.3% | 0.096 | 314.6 | 300.4 | 1.29 | 55.1 | 16.5 | 7/8 | 9/12 | PASS |
| 4h_ema20_50_long_only | 1627 | 38.2% | 0.09 | 147.2 | 129.1 | 1.27 | 30.7 | 18.0 | 6/8 | 9/12 | PASS |
| 4h_donchian20_both | 5547 | 38.2% | 0.081 | 449.6 | 428.7 | 1.25 | 70.4 | 17.9 | 6/8 | 11/12 | PASS |
| 4h_ema20_50_both | 2830 | 38.0% | 0.072 | 205.1 | 187.0 | 1.23 | 41.3 | 19.3 | 6/8 | 10/12 | PASS |

## 4h_donchian20_both

R by year: 2018: +103.9, 2019: +39.8, 2020: +132.4, 2021: -5.8, 2022: -6.5, 2023: +28.9, 2024: +102.5, 2025: +54.3

R by coin: ADA: +46.9, AVAX: +28.7, BNB: +69.5, BTC: +79.6, DOGE: +52.9, DOT: +7.0, ETH: +83.2, LINK: -11.7, LTC: +5.4, SOL: +29.1, TRX: +26.8, XRP: +32.0

## 4h_donchian20_long_only

R by year: 2018: +19.5, 2019: +30.2, 2020: +143.4, 2021: +48.6, 2022: -32.6, 2023: +55.3, 2024: +67.8, 2025: +18.0

R by coin: ADA: +26.9, AVAX: +17.2, BNB: +52.9, BTC: +69.6, DOGE: +36.7, DOT: -7.4, ETH: +71.1, LINK: +0.3, LTC: -3.2, SOL: +28.0, TRX: +32.2, XRP: +25.9

## 4h_donchian55_both

R by year: 2018: +78.2, 2019: +34.9, 2020: +83.5, 2021: +11.5, 2022: -1.7, 2023: +49.0, 2024: +31.2, 2025: +27.9

R by coin: ADA: +45.7, AVAX: +11.9, BNB: +51.0, BTC: +65.7, DOGE: +32.0, DOT: -17.0, ETH: +75.1, LINK: -5.1, LTC: -9.9, SOL: +20.3, TRX: +24.0, XRP: +21.1

## 4h_donchian55_long_only

R by year: 2018: +3.6, 2019: +33.0, 2020: +86.1, 2021: +40.8, 2022: -19.1, 2023: +47.9, 2024: +29.6, 2025: +14.7

R by coin: ADA: +31.6, AVAX: +5.9, BNB: +31.6, BTC: +59.5, DOGE: +25.7, DOT: -19.3, ETH: +55.6, LINK: +2.1, LTC: -11.3, SOL: +22.0, TRX: +14.4, XRP: +19.0

## 4h_ema20_50_both

R by year: 2018: +66.9, 2019: +15.6, 2020: +71.2, 2021: -10.3, 2022: +15.5, 2023: -9.1, 2024: +44.1, 2025: +11.3

R by coin: ADA: +26.4, AVAX: -5.6, BNB: +39.3, BTC: +45.7, DOGE: +14.2, DOT: +1.3, ETH: +57.8, LINK: +8.7, LTC: -4.8, SOL: +9.4, TRX: +2.7, XRP: +10.1

## 4h_ema20_50_long_only

R by year: 2018: +13.9, 2019: +14.2, 2020: +72.0, 2021: +17.9, 2022: -13.5, 2023: +17.2, 2024: +33.7, 2025: -8.2

R by coin: ADA: +23.0, AVAX: -9.6, BNB: +33.6, BTC: +39.3, DOGE: +8.6, DOT: +4.4, ETH: +53.7, LINK: +3.2, LTC: -13.7, SOL: +2.7, TRX: +9.8, XRP: -7.7

## 1d_donchian20_both

R by year: 2018: +5.5, 2019: +20.7, 2020: +69.1, 2021: +104.3, 2022: -2.3, 2023: +38.4, 2024: +5.5, 2025: +2.2

R by coin: ADA: +23.6, AVAX: +29.4, BNB: +35.7, BTC: +24.4, DOGE: +31.0, DOT: +8.2, ETH: +18.0, LINK: +14.4, LTC: +2.2, SOL: +29.5, TRX: +5.1, XRP: +21.9

## 1d_donchian20_long_only

R by year: 2018: -7.7, 2019: +18.8, 2020: +66.5, 2021: +111.9, 2022: -13.2, 2023: +39.2, 2024: +20.2, 2025: +7.0

R by coin: ADA: +24.7, AVAX: +25.0, BNB: +38.8, BTC: +26.0, DOGE: +28.0, DOT: +5.6, ETH: +16.4, LINK: +15.3, LTC: +3.7, SOL: +27.5, TRX: +9.9, XRP: +21.7

## 1d_donchian55_both

R by year: 2018: +12.7, 2019: +15.6, 2020: +39.4, 2021: +89.0, 2022: +1.1, 2023: +20.4, 2024: +2.9, 2025: -2.2

R by coin: ADA: +27.0, AVAX: +28.2, BNB: +29.4, BTC: +16.1, DOGE: +21.3, DOT: +3.8, ETH: +19.0, LINK: +5.5, LTC: -6.3, SOL: +22.4, TRX: -1.8, XRP: +14.2

## 1d_donchian55_long_only

R by year: 2018: -3.2, 2019: +19.4, 2020: +43.5, 2021: +88.2, 2022: -8.5, 2023: +23.3, 2024: +12.1, 2025: -2.9

R by coin: ADA: +24.2, AVAX: +24.5, BNB: +30.3, BTC: +12.4, DOGE: +23.1, DOT: +4.2, ETH: +12.4, LINK: +6.9, LTC: -5.5, SOL: +23.0, TRX: +2.6, XRP: +13.8

## 1d_ema20_50_both

R by year: 2018: -1.6, 2019: -4.6, 2020: +43.6, 2021: +40.1, 2022: +9.5, 2023: +27.4, 2024: +3.2, 2025: +7.9

R by coin: ADA: +21.5, AVAX: +19.5, BNB: +2.9, BTC: +12.8, DOGE: +15.9, DOT: +1.7, ETH: +14.7, LINK: +0.9, LTC: +2.8, SOL: +14.8, TRX: +0.3, XRP: +17.7

## 1d_ema20_50_long_only

R by year: 2018: -4.4, 2019: -0.8, 2020: +39.3, 2021: +38.0, 2022: -11.7, 2023: +24.8, 2024: +10.5, 2025: -3.4

R by coin: ADA: +16.3, AVAX: +13.2, BNB: -1.7, BTC: +11.4, DOGE: +8.7, DOT: -1.6, ETH: +5.8, LINK: +6.3, LTC: +2.7, SOL: +14.1, TRX: +1.6, XRP: +15.4
