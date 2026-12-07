import numpy as np
import pandas as pd
import pytest

from tmrobo.train import HOLDOUT_START, purged_split, simulate, stats


def pred_frame(p_long, p_short, bars=2, r=1.0):
    n = len(p_long)
    idx = pd.date_range("2023-01-01", periods=n, freq="1h", tz="UTC")
    return pd.DataFrame({"p_long": p_long, "p_short": p_short,
                         "long_r_net": r, "short_r_net": -r, "long_win": 1.0, "short_win": 0.0,
                         "long_bars": bars, "short_bars": bars}, index=idx)


def test_simulate_one_position_at_a_time():
    pred = pred_frame([0.9, 0.9, 0.9, 0.9, 0.9, 0.9], [0.1] * 6, bars=2)
    trades = simulate(pred, 0.5)
    # trade at 0 holds 2 bars (exits at bar 2), next free bar is 3
    assert list(trades["time"]) == [pred.index[0], pred.index[3]]


def test_simulate_threshold_and_side():
    pred = pred_frame([0.4, 0.3, 0.7], [0.45, 0.8, 0.2], bars=0)
    trades = simulate(pred, 0.5)
    assert list(trades["side"]) == ["short", "long"]   # bar 0 below threshold
    assert list(trades["r_net"]) == [-1.0, 1.0]


def test_stats():
    trades = pd.DataFrame({"r_net": [2.0, -1.0, -1.0, 2.0], "win": [1, 0, 0, 1]})
    s = stats(trades, months=2)
    assert s["trades"] == 4 and s["win_rate"] == 50 and s["avg_r_net"] == 0.5
    assert s["profit_factor"] == 2.0 and s["max_dd_r"] == 2.0 and s["per_month"] == 2


def test_purged_split_has_no_overlap_and_respects_holdout():
    idx = pd.date_range("2021-06-01", "2026-06-01", freq="1h", tz="UTC")
    df = pd.DataFrame({"x": np.arange(len(idx))}, index=idx)
    train, test = purged_split(df, 2023, "1h", horizon=40)
    start = pd.Timestamp("2023-01-01", tz="UTC")
    assert train.index.max() + pd.Timedelta(hours=40) < start
    assert test.index.min() == start and test.index.max() < pd.Timestamp("2024-01-01", tz="UTC")
    _, last = purged_split(df, 2026, "1h", horizon=40)
    assert last.empty or last.index.max() < HOLDOUT_START
