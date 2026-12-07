import pandas as pd
import pytest

from tmrobo.labels import triple_barrier

FLAT = (100.0, 101.0, 99.0, 100.0)  # true range 2 -> ATR 2 -> long TP 103 / SL 98, short TP 97 / SL 102
ENTRY = 19                          # the 20th flat candle: ATR has warmed up


def make(after, extra_flat=0, gap_at=None):
    rows = [FLAT] * 20 + list(after) + [FLAT] * extra_flat
    idx = pd.date_range("2024-01-01", periods=len(rows), freq="15min", tz="UTC", name="time")
    if gap_at is not None:  # drop one candle to simulate an exchange outage
        idx = idx.delete(gap_at).append(pd.DatetimeIndex([idx[-1] + pd.Timedelta("15min")]))
    df = pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=idx)
    return triple_barrier(df, "15m", tp=1.5, sl=1.0, horizon=3, cost_pct=0.12)


ENTRY_TIME = pd.Timestamp("2024-01-01", tz="UTC") + ENTRY * pd.Timedelta("15min")


def at_entry(lab):
    return lab.loc[ENTRY_TIME]


def test_take_profit_first():
    row = at_entry(make([(100, 103.5, 99.5, 103), FLAT, FLAT]))
    assert row.long_win == 1 and row.long_r == 1.5 and row.long_outcome == "tp" and row.long_bars == 1
    assert row.short_win == 0 and row.short_r == -1 and row.short_outcome == "sl"


def test_stop_loss_first():
    row = at_entry(make([(100, 100.5, 97.5, 98), (98, 104, 98, 103), FLAT]))
    assert row.long_outcome == "sl" and row.long_r == -1 and row.long_bars == 1


def test_both_barriers_in_one_candle_counts_as_loss():
    row = at_entry(make([(100, 104, 97, 100), FLAT, FLAT]))
    assert row.long_outcome == "sl" and row.short_outcome == "sl"


def test_gap_past_stop_fills_at_open():
    row = at_entry(make([(96, 97, 95, 96), FLAT, FLAT]))
    assert row.long_r == pytest.approx(-2.0)  # (96 - 100) / 2


def test_timeout_uses_close_after_horizon():
    bar = (100, 101.5, 99.5, 101)
    row = at_entry(make([bar, bar, bar]))
    assert row.long_outcome == "timeout" and row.long_win == 0 and row.long_r == pytest.approx(0.5)
    assert row.short_r == pytest.approx(-0.5)


def test_cost_in_r_units():
    row = at_entry(make([FLAT, FLAT, FLAT]))
    assert row.cost_r == pytest.approx(0.06)  # 0.12% of 100 / risk 2
    assert row.long_r_net == pytest.approx(row.long_r - 0.06)


def test_last_candles_without_future_are_dropped():
    lab = make([FLAT, FLAT, FLAT])
    assert len(lab) == 23 - 3 - 13  # 23 candles, minus the 3 at the end, minus 13 before ATR exists


def test_missing_candle_inside_window_drops_label():
    entry_time = ENTRY_TIME
    full = make([FLAT, FLAT, FLAT], extra_flat=5)
    lab = make([FLAT, FLAT, FLAT], extra_flat=5, gap_at=21)  # candle 21 missing: inside entry's 3-candle window
    assert entry_time in full.index and entry_time not in lab.index
    later = entry_time + 4 * pd.Timedelta("15min")  # window starts after the gap
    assert later in lab.index
