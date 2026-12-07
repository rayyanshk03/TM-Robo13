"""Phase 4b: meta-labeling, i.e. a model that filters V9's signals.

V9 decides *where* to look (its buy/sell signals). The model only answers:
"is this particular signal likely to hit its take profit?"

Shorts are mirrored into "long-equivalent" features (see `flip_for_short`), so one model learns
from both sides and the rules are symmetric. Same walk-forward, purging, holdout and
one-position simulator as Phase 4, plus V9's 2-candle cooldown.

The pass rules are fixed in advance (PASS_RULES) so results can't be talked into passing.

Usage:
    python -m tmrobo.meta                       # all configs -> reports/phase4b_meta.md
"""

from __future__ import annotations

import argparse
import json

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from tmrobo.data import INTERVAL_MS, load
from tmrobo.features import FEATURES, HTFS
from tmrobo.train import HOLDOUT_START, ROOT, TEST_YEARS, Config, dataset, purged_split, simulate, stats
from tmrobo.v9 import signals

THRESHOLDS = [0.0, 0.30, 0.35, 0.40, 0.45, 0.50]  # 0.0 = take every V9 signal (the baseline)
COOLDOWN = 2
CONFIGS = [Config(iv, tp, sl, hz, "lr") for iv in ("15m", "1h") for tp, sl, hz in ((1.5, 1, 20), (3, 2, 40))]

PASS_RULES = {
    "min_trades": 60,                 # over 5 test years
    "neighbours_positive": True,      # thresholds either side must also be profitable
    "min_positive_years": 3,          # of 5
    "must_beat_baseline": True,       # better avg net R than taking every V9 signal
}

NEGATE = ["dist_ema20_atr", "dist_ema50_atr", "dist_ema200_atr", "ema20_vs_50_atr", "ema50_slope_atr",
          "h4_dist_ema50", "h4_dist_ema200", "h4_ema50_vs_200", "d_dist_ema50", "d_dist_ema200",
          "d_ema50_vs_200", "rsi_chg3", "macd_hist_atr", "roc3", "roc12", "roc48", "di_diff"]


def flip_for_short(f: pd.DataFrame) -> pd.DataFrame:
    """Mirror features so a short setup looks like the equivalent long setup."""
    g = f.copy()
    g[NEGATE] = -g[NEGATE]
    g["rsi14"] = 100 - g["rsi14"]
    g["up_vol_ratio"] = 1 - g["up_vol_ratio"]
    g["close_pos"] = 1 - g["close_pos"]
    g["upper_wick"], g["lower_wick"] = f["lower_wick"], f["upper_wick"]
    return g


def signal_dataset(symbol: str, cfg: Config) -> pd.DataFrame:
    """One row per V9 signal: side-normalised features, side, win, r_net, bars."""
    df = dataset(symbol, cfg)  # features + labels, holdout removed
    sig = signals(load(symbol, cfg.interval), {n: load(symbol, iv) for n, (iv, _) in HTFS.items()})
    sig = sig.reindex(df.index).fillna(False)
    cols = list(FEATURES)
    parts = []
    for side, mask in (("long", sig["buy"]), ("short", sig["sell"])):
        rows = df[mask.to_numpy(bool)]
        feats = rows[cols] if side == "long" else flip_for_short(rows[cols])
        out = feats.assign(side=side, win=rows[f"{side}_win"], r_net=rows[f"{side}_r_net"], bars=rows[f"{side}_bars"])
        parts.append(out)
    return pd.concat(parts).sort_index()


def model():
    return make_pipeline(StandardScaler(), LogisticRegression(C=0.05, max_iter=2000))


def walk_forward(sd: pd.DataFrame, cfg: Config) -> pd.DataFrame:
    cols = list(FEATURES)
    parts = []
    for year in TEST_YEARS:
        train, test = purged_split(sd, year, cfg.interval, cfg.horizon)
        if len(train) < 50 or train["win"].nunique() < 2 or test.empty:
            continue
        p = model().fit(train[cols], train["win"].astype(int)).predict_proba(test[cols])[:, 1]
        parts.append(test.assign(p=p, year=year))
    return pd.concat(parts)


def to_pred(oos: pd.DataFrame) -> pd.DataFrame:
    """Shape for train.simulate: p_long/p_short etc. (0 on the side that did not signal)."""
    is_long = oos["side"] == "long"
    return pd.DataFrame({
        "p_long": np.where(is_long, oos["p"], -1.0), "p_short": np.where(~is_long, oos["p"], -1.0),
        "long_r_net": oos["r_net"], "short_r_net": oos["r_net"],
        "long_win": oos["win"], "short_win": oos["win"],
        "long_bars": oos["bars"], "short_bars": oos["bars"],
    }, index=oos.index)


def pooled_dataset(symbols: list[str], cfg: Config) -> pd.DataFrame:
    """V9 signals from several coins in one table (features are scale-free, so they pool)."""
    return pd.concat([signal_dataset(s, cfg).assign(symbol=s) for s in symbols]).sort_index(kind="stable")


def simulate_pooled(oos: pd.DataFrame, threshold: float, step: pd.Timedelta) -> pd.DataFrame:
    """One position at a time *per coin*, all coins' trades merged in time order."""
    parts = [simulate(to_pred(g), threshold, step, COOLDOWN).assign(symbol=s) for s, g in oos.groupby("symbol")]
    parts = [p for p in parts if len(p)]
    if not parts:
        return pd.DataFrame(columns=["time", "side", "p", "r_net", "win", "symbol"])
    return pd.concat(parts).sort_values("time", kind="stable").reset_index(drop=True)


def evaluate(cfg: Config, symbols: list[str]) -> dict:
    sd = pooled_dataset(symbols, cfg)
    oos = walk_forward(sd, cfg)
    step = pd.Timedelta(milliseconds=INTERVAL_MS[cfg.interval])
    months = (pd.Timestamp(f"{TEST_YEARS[-1] + 1}-01-01", tz="UTC") - oos.index[0]).days / 30.44

    table, yearly, by_symbol = {}, {}, {}
    for thr in THRESHOLDS:
        tr = simulate_pooled(oos, thr, step)
        table[thr] = stats(tr, months)
        yearly[thr] = {int(y): round(g["r_net"].sum(), 1) for y, g in tr.groupby(tr["time"].dt.year)} if len(tr) else {}
        by_symbol[thr] = {s: round(g["r_net"].sum(), 1) for s, g in tr.groupby("symbol")} if len(tr) else {}

    base = table[0.0]
    verdicts = {}
    for i, thr in enumerate(THRESHOLDS[1:], start=1):
        s = table[thr]
        if s.get("trades", 0) < PASS_RULES["min_trades"]:
            verdicts[thr] = "too few trades"
            continue
        reasons = []
        if s["avg_r_net"] <= 0:
            reasons.append("not profitable")
        nb = [table[t] for t in THRESHOLDS[max(1, i - 1):i + 2] if t != thr]
        if any(n.get("trades", 0) == 0 or n["avg_r_net"] <= 0 for n in nb):
            reasons.append("neighbour threshold loses")
        pos_years = sum(v > 0 for v in yearly[thr].values())
        if pos_years < PASS_RULES["min_positive_years"]:
            reasons.append(f"only {pos_years} profitable years")
        if s["avg_r_net"] <= base.get("avg_r_net", -9):
            reasons.append("no better than unfiltered V9")
        verdicts[thr] = "PASS" if not reasons else "; ".join(reasons)

    return {"name": cfg.name, "symbols": symbols, "signals": len(sd), "oos_signals": len(oos),
            "base_win_rate": round(100 * oos["win"].mean(), 1),
            "table": table, "yearly": yearly, "by_symbol": by_symbol, "verdicts": verdicts,
            "passed": [t for t, v in verdicts.items() if v == "PASS"]}


def report(results: list[dict]) -> str:
    L = ["# Phase 4b: model as a filter on V9 signals", "",
         f"Walk-forward over {TEST_YEARS[0]}-{TEST_YEARS[-1]}, holdout from {HOLDOUT_START.date()} untouched, "
         f"one position at a time, V9's {COOLDOWN}-candle cooldown, 0.12% costs. "
         "Threshold 0.0 = every V9 signal (baseline).", "",
         "Pass rules, fixed before running: " + json.dumps(PASS_RULES), ""]
    for r in results:
        L += [f"## {r['name']}", "",
              f"{r['signals']} V9 signals, {r['oos_signals']} in test years, base win rate {r['base_win_rate']}%.", "",
              "| Threshold | Trades | Win rate | Avg net R | Total R | PF | Max DD | R by year | Verdict |",
              "|---|---|---|---|---|---|---|---|---|"]
        for thr, s in r["table"].items():
            yrs = ", ".join(f"{y}: {v:+}" for y, v in r["yearly"][thr].items())
            verdict = "baseline" if thr == 0.0 else r["verdicts"].get(thr, "")
            if s.get("trades", 0) == 0:
                L.append(f"| {thr} | 0 | | | | | | | {verdict} |")
                continue
            L.append(f"| {thr} | {s['trades']} | {s['win_rate']}% | {s['avg_r_net']} | {s['total_r']} | "
                     f"{s['profit_factor']} | {s['max_dd_r']} | {yrs} | {verdict} |")
        if len(r["symbols"]) > 1:
            L += ["", "Total R by coin:", "", "| Threshold | " + " | ".join(r["symbols"]) + " |",
                  "|---|" + "---|" * len(r["symbols"])]
            for thr, bs in r["by_symbol"].items():
                L.append(f"| {thr} | " + " | ".join(f"{bs.get(s, 0):+}" for s in r["symbols"]) + " |")
        L.append("")
    return "\n".join(L)


def main() -> None:
    p = argparse.ArgumentParser(description="Meta-label V9 signals.")
    p.add_argument("--symbols", nargs="+", default=["BTCUSDT"], help="one coin, or several to pool")
    p.add_argument("--intervals", nargs="+", default=["15m", "1h"])
    p.add_argument("--out", default="phase4b_meta", help="report file name (in reports/)")
    a = p.parse_args()
    results = []
    for cfg in [c for c in CONFIGS if c.interval in a.intervals]:
        r = evaluate(cfg, a.symbols)
        results.append(r)
        b = r["table"][0.0]
        print(f"{cfg.name:18} signals {r['signals']:4}  V9 alone: {b.get('trades', 0)} trades, "
              f"avg net R {b.get('avg_r_net', '-')}  | passed thresholds: {r['passed'] or 'none'}", flush=True)
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / f"{a.out}.md").write_text(report(results))
    (ROOT / "reports" / f"{a.out}.json").write_text(json.dumps(results, indent=2, default=str))
    print(f"report -> reports/{a.out}.md")


if __name__ == "__main__":
    main()
