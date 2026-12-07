import pandas as pd

from tmrobo.data import INTERVAL_MS, clean, find_gaps, to_frame

STEP = INTERVAL_MS["15m"]
T0 = 1_577_836_800_000  # 2020-01-01 00:00 UTC


def row(t, o=100.0, h=110.0, l=90.0, c=105.0, v=1.0):
    return [t, o, h, l, c, v, t + STEP - 1, v * c, 10, v / 2, v * c / 2, 0]


def test_to_frame_types_and_index():
    df = to_frame([row(T0), row(T0 + STEP)])
    assert str(df.index.tz) == "UTC"
    assert df.index[0] == pd.Timestamp("2020-01-01", tz="UTC")
    assert df["trades"].dtype == "int64"


def test_microsecond_timestamps_normalised():
    df = to_frame([row(T0 * 1000)])
    assert df.index[0] == pd.Timestamp("2020-01-01", tz="UTC")


def test_clean_dedupes_sorts_and_drops_open_and_invalid():
    rows = [row(T0 + STEP), row(T0), row(T0),                    # out of order + duplicate
            row(T0 + 2 * STEP, h=80.0),                            # high below low -> invalid
            row(T0 + 3 * STEP)]                                    # still open at "now"
    now = T0 + 3 * STEP + 60_000
    df = clean(to_frame(rows), "15m", now_ms=now)
    assert list(df.index) == list(pd.to_datetime([T0, T0 + STEP], unit="ms", utc=True))


def test_find_gaps():
    df = to_frame([row(T0), row(T0 + STEP), row(T0 + 5 * STEP)])
    gaps = find_gaps(df, "15m")
    assert len(gaps) == 1 and gaps[0]["missing_bars"] == 3
