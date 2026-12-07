import numpy as np
import pandas as pd

from tmrobo import ta
from tmrobo.features import FEATURES
from tmrobo.meta import flip_for_short
from tmrobo.train import simulate
from tmrobo.v9 import barssince, signals
from tests.test_features import candles, resample


def test_barssince_matches_pine():
    cond = pd.Series([False, True, False, False, True, False])
    out = barssince(cond)
    assert np.isnan(out.iloc[0])
    assert list(out.iloc[1:]) == [0, 1, 2, 0, 1]


def test_flip_for_short_mirrors_and_is_reversible():
    rng = np.random.default_rng(0)
    f = pd.DataFrame(rng.normal(size=(5, len(FEATURES))), columns=list(FEATURES))
    f["rsi14"], f["close_pos"] = 70.0, 0.9
    g = flip_for_short(f)
    assert (g["rsi14"] == 30).all() and np.allclose(g["close_pos"], 0.1)
    assert (g["dist_ema50_atr"] == -f["dist_ema50_atr"]).all()
    assert (g["upper_wick"] == f["lower_wick"]).all()
    pd.testing.assert_frame_equal(flip_for_short(g), f)


def test_v9_signals_respect_their_rules():
    base = candles(96 * 300, seed=14)  # this seed trends both up and down
    s = signals(base, {"h4": resample(base, "4h"), "d": resample(base, "1D")})
    c, o, h, l = base["close"], base["open"], base["high"], base["low"]
    ema50, ema200 = ta.ema(c, 50), ta.ema(c, 200)
    assert s["buy"].sum() > 0 and s["sell"].sum() > 0
    assert not (s["buy"] & s["sell"]).any()
    b = s["buy"]
    assert ((c > o) & (c > h.shift(1)) & (c > ema50) & (c > ema200) & (ema50 > ema200))[b].all()
    sl = s["sell"]
    assert ((c < o) & (c < l.shift(1)) & (c < ema50) & (c < ema200) & (ema50 < ema200))[sl].all()


def test_simulate_on_sparse_signals_with_cooldown():
    idx = pd.to_datetime(["2023-01-01 00:00", "2023-01-01 02:00", "2023-01-01 04:00"], utc=True)
    pred = pd.DataFrame({"p_long": [1.0, 1.0, 1.0], "p_short": -1.0, "long_r_net": 1.0, "short_r_net": 1.0,
                         "long_win": 1.0, "short_win": 1.0, "long_bars": 1, "short_bars": 1}, index=idx)
    # 1h candles: trade at 00:00 exits at 01:00; cooldown 2 -> free from 04:00
    trades = simulate(pred, 0.5, pd.Timedelta("1h"), cooldown=2)
    assert list(trades["time"]) == [idx[0], idx[2]]


def test_simulate_pooled_one_position_per_coin():
    from tmrobo.meta import simulate_pooled
    t = pd.to_datetime(["2023-01-01 00:00", "2023-01-01 01:00"], utc=True)
    oos = pd.DataFrame({"p": [0.9, 0.9, 0.9, 0.9], "side": ["long", "short", "long", "long"],
                        "win": 1.0, "r_net": 1.0, "bars": 5,
                        "symbol": ["AAA", "BBB", "AAA", "BBB"]},
                       index=[t[0], t[0], t[1], t[1]])
    trades = simulate_pooled(oos, 0.5, pd.Timedelta("1h"))
    # both coins trade at 00:00; neither can open again at 01:00 while its trade is still open
    assert sorted(trades["symbol"]) == ["AAA", "BBB"] and (trades["time"] == t[0]).all()
