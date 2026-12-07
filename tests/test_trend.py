import pandas as pd
import pytest

from tmrobo.trend import backtest, entries

FLAT = (100.0, 101.0, 99.0, 100.0)  # ATR 2 -> 1R = 3 ATR = 6, initial long stop 94
COST_R = 0.12 / 100 * 100 / 6


def frame(after, signal_at=(19,), short=False):
    rows = [FLAT] * 20 + list(after)
    idx = pd.date_range("2024-01-01", periods=len(rows), freq="4h", tz="UTC")
    df = pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=idx)
    sig = pd.Series(False, index=idx)
    sig.iloc[list(signal_at)] = True
    none = pd.Series(False, index=idx)
    return df, (none, sig) if short else (sig, none)


def test_trailing_stop_follows_highest_high():
    df, (ls, ss) = frame([(100, 110, 100, 109), (109, 109, 101, 102), FLAT])
    t = backtest(df, ls, ss)
    atr20 = (2 * 13 + 10) / 14                     # Wilder ATR after the 10-point candle
    stop = 110 - 3 * atr20
    assert len(t) == 1 and t.side[0] == "long" and t.exit[0] == pytest.approx(stop)
    assert t.r_net[0] == pytest.approx((stop - 100) / 6 - COST_R)
    assert t.bars[0] == 2


def test_gap_through_stop_fills_at_open():
    df, (ls, ss) = frame([(90, 91, 89, 90), FLAT])
    t = backtest(df, ls, ss)
    assert t.exit[0] == 90 and t.r_net[0] == pytest.approx(-10 / 6 - COST_R)


def test_short_side_mirror():
    df, (ls, ss) = frame([(100, 100, 90, 91), (91, 99, 91, 98), FLAT], short=True)
    t = backtest(df, ls, ss)
    stop = 90 + 3 * (2 * 13 + 10) / 14
    assert t.side[0] == "short" and t.exit[0] == pytest.approx(stop)


def test_signals_ignored_while_in_trade_and_open_trade_closed_at_end():
    df, (ls, ss) = frame([FLAT, FLAT, (100, 101, 99, 100.5)], signal_at=(19, 20, 21))
    t = backtest(df, ls, ss)
    assert len(t) == 1 and t.exit[0] == 100.5   # never stopped, closed at the last candle


def test_donchian_entry_uses_previous_candles_only():
    rows = [FLAT] * 25 + [(100, 102, 100, 101.5)]
    idx = pd.date_range("2024-01-01", periods=len(rows), freq="1D", tz="UTC")
    df = pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=idx)
    long_sig, short_sig = entries(df, "donchian20")
    assert long_sig.iloc[-1] and not long_sig.iloc[:-1].any() and not short_sig.any()
