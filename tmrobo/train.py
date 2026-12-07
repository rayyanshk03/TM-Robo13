"""Phase 4: train exportable models and test them honestly.

Usage:
    python -m tmrobo.train                      # compare all configs below, write reports/phase4.md
    python -m tmrobo.train --save 1h_3_2_40_lr  # also fit that config on all pre-holdout data -> models/

How a model is judged:
* Walk-forward: for each test year, train only on earlier data, then predict that year.
* Purge: training rows whose label window reaches into the test year are dropped.
* Holdout: everything from HOLDOUT_START on is never used here. It is for one final test later.
* Trading simulation: one position at a time, take the side whose win probability is highest
  if it clears the threshold, hold until TP/SL/timeout, costs included.

Two model types, both writable as Pine code:
* lr  : logistic regression (weighted sum -> probability)
* gbt : small gradient-boosted trees (depth 3, 60 trees -> nested ifs)
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from tmrobo.data import DATA_DIR, INTERVAL_MS, load
from tmrobo.features import FEATURES, HTFS, build
from tmrobo.labels import triple_barrier

ROOT = Path(__file__).resolve().parent.parent
HOLDOUT_START = pd.Timestamp("2026-01-01", tz="UTC")
TEST_YEARS = [2021, 2022, 2023, 2024, 2025]
THRESHOLDS = [0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70]
MIN_TRADES = 100  # fewer trades than this over 5 years is not evidence


@dataclass(frozen=True)
class Config:
    interval: str
    tp: float
    sl: float
    horizon: int
    model: str  # "lr" or "gbt"
    cost_pct: float = 0.12

    @property
    def name(self) -> str:
        return f"{self.interval}_{self.tp:g}_{self.sl:g}_{self.horizon}_{self.model}"


CONFIGS = [Config(iv, tp, sl, hz, m)
           for iv, tp, sl, hz in (("15m", 3, 2, 40), ("15m", 4.5, 3, 60),
                                  ("1h", 1.5, 1, 20), ("1h", 3, 2, 40), ("1h", 4.5, 3, 60))
           for m in ("lr", "gbt")]


def make_model(kind: str):
    if kind == "lr":
        return make_pipeline(StandardScaler(), LogisticRegression(C=0.1, max_iter=2000))
    if kind == "gbt":
        return HistGradientBoostingClassifier(max_depth=3, max_iter=60, learning_rate=0.05,
                                              min_samples_leaf=500, l2_regularization=1.0, random_state=0)
    raise ValueError(kind)


# ----------------------------------------------------------------------------
# Data
# ----------------------------------------------------------------------------

_cache: dict = {}


def dataset(symbol: str, cfg: Config) -> pd.DataFrame:
    """Features joined with labels for this config, holdout removed."""
    key = (symbol, cfg.interval)
    if key not in _cache:
        fpath = DATA_DIR / f"{symbol}_{cfg.interval}_features.parquet"
        if fpath.exists():
            feats = pd.read_parquet(fpath)
        else:
            feats = build(load(symbol, cfg.interval), {n: load(symbol, iv) for n, (iv, _) in HTFS.items()})
        _cache[key] = (feats, load(symbol, cfg.interval))
    feats, base = _cache[key]
    lab = triple_barrier(base, cfg.interval, cfg.tp, cfg.sl, cfg.horizon, cfg.cost_pct)
    df = feats.join(lab, how="inner")
    return df[df.index < HOLDOUT_START]


def purged_split(df: pd.DataFrame, year: int, interval: str, horizon: int):
    """Train on everything before `year`, minus rows whose label window reaches into it."""
    start = pd.Timestamp(f"{year}-01-01", tz="UTC")
    end = min(pd.Timestamp(f"{year + 1}-01-01", tz="UTC"), HOLDOUT_START)
    purge = pd.Timedelta(milliseconds=INTERVAL_MS[interval] * horizon)
    train = df[df.index < start - purge]
    test = df[(df.index >= start) & (df.index < end)]
    return train, test


# ----------------------------------------------------------------------------
# Walk-forward predictions
# ----------------------------------------------------------------------------

def walk_forward(df: pd.DataFrame, cfg: Config) -> pd.DataFrame:
    """Out-of-sample win probabilities for long and short, one test year at a time."""
    cols = list(FEATURES)
    parts = []
    for year in TEST_YEARS:
        train, test = purged_split(df, year, cfg.interval, cfg.horizon)
        if len(train) < 1000 or len(test) == 0:
            continue
        out = test[["long_win", "short_win", "long_r_net", "short_r_net", "long_bars", "short_bars"]].copy()
        for side in ("long", "short"):
            m = make_model(cfg.model).fit(train[cols], train[f"{side}_win"].astype(int))
            out[f"p_{side}"] = m.predict_proba(test[cols])[:, 1]
        out["year"] = year
        parts.append(out)
    return pd.concat(parts)


# ----------------------------------------------------------------------------
# Trading simulation
# ----------------------------------------------------------------------------

def simulate(pred: pd.DataFrame, threshold: float, step: pd.Timedelta | None = None,
             cooldown: int = 0) -> pd.DataFrame:
    """One position at a time. Returns the trades taken (time, side, p, r_net, win).

    `pred` may hold every candle or only some (e.g. signal candles); `step` is the candle length
    (inferred from the index if not given). After a trade exits, `cooldown` candles are skipped.
    """
    if step is None:
        step = pred.index.to_series().diff().min()
    pl, ps = pred["p_long"].to_numpy(), pred["p_short"].to_numpy()
    best = np.maximum(pl, ps)
    cand = np.flatnonzero(best >= threshold)
    rows, free_at = [], pred.index[0] - step
    for i in cand:
        t = pred.index[i]
        if t < free_at:
            continue
        side = "long" if pl[i] >= ps[i] else "short"
        rows.append((t, side, best[i], pred[f"{side}_r_net"].iat[i], pred[f"{side}_win"].iat[i]))
        free_at = t + (int(pred[f"{side}_bars"].iat[i]) + 1 + cooldown) * step
    return pd.DataFrame(rows, columns=["time", "side", "p", "r_net", "win"])


def stats(trades: pd.DataFrame, months: float) -> dict:
    if trades.empty:
        return {"trades": 0}
    r = trades["r_net"]
    equity = r.cumsum()
    gains, losses = r[r > 0].sum(), -r[r < 0].sum()
    return {
        "trades": len(r),
        "per_month": round(len(r) / months, 1),
        "win_rate": round(100 * trades["win"].mean(), 1),
        "avg_r_net": round(r.mean(), 3),
        "total_r": round(r.sum(), 1),
        "profit_factor": round(gains / losses, 2) if losses > 0 else None,
        "max_dd_r": round((equity.cummax() - equity).max(), 1),
    }


def evaluate(cfg: Config, symbol: str = "BTCUSDT") -> dict:
    df = dataset(symbol, cfg)
    pred = walk_forward(df, cfg)
    months = (pred.index[-1] - pred.index[0]).days / 30.44
    auc = {s: round(roc_auc_score(pred[f"{s}_win"], pred[f"p_{s}"]), 4) for s in ("long", "short")}
    base_rate = {s: round(100 * pred[f"{s}_win"].mean(), 1) for s in ("long", "short")}
    table = {thr: stats(simulate(pred, thr), months) for thr in THRESHOLDS}
    usable = {t: s for t, s in table.items() if s.get("trades", 0) >= MIN_TRADES}
    best_thr = max(usable, key=lambda t: usable[t]["avg_r_net"]) if usable else None
    yearly = {}
    if best_thr is not None:
        tr = simulate(pred, best_thr)
        for y, g in tr.groupby(tr["time"].dt.year):
            yearly[int(y)] = stats(g, 12)
    return {"config": asdict(cfg), "name": cfg.name, "auc": auc, "base_win_rate": base_rate,
            "thresholds": table, "best_threshold": best_thr, "yearly_at_best": yearly}


# ----------------------------------------------------------------------------
# Final fit + export of parameters (for Phase 5)
# ----------------------------------------------------------------------------

def fit_final(cfg: Config, threshold: float | None, symbol: str = "BTCUSDT") -> Path:
    df = dataset(symbol, cfg)  # all pre-holdout data
    cols = list(FEATURES)
    out = {"symbol": symbol, "config": asdict(cfg), "features": cols, "threshold": threshold,
           "trained_until": str(df.index[-1]), "holdout_start": str(HOLDOUT_START), "sides": {}}
    if cfg.model != "lr":
        raise SystemExit("Only lr models are exported for now; gbt export comes in Phase 5.")
    for side in ("long", "short"):
        m = make_model("lr").fit(df[cols], df[f"{side}_win"].astype(int))
        scaler, lr = m[0], m[1]
        out["sides"][side] = {
            "mean": dict(zip(cols, scaler.mean_.round(10).tolist())),
            "scale": dict(zip(cols, scaler.scale_.round(10).tolist())),
            "coef": dict(zip(cols, lr.coef_[0].round(10).tolist())),
            "intercept": float(lr.intercept_[0]),
        }
    path = ROOT / "models" / f"{symbol}_{cfg.name}.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(out, indent=2))
    return path


# ----------------------------------------------------------------------------
# Report
# ----------------------------------------------------------------------------

def report(results: list[dict]) -> str:
    lines = ["# Phase 4 results: walk-forward, out-of-sample, costs included", "",
             f"Test years {TEST_YEARS[0]}-{TEST_YEARS[-1]}, each predicted by a model trained only on earlier data. "
             f"Holdout from {HOLDOUT_START.date()} not used. One position at a time. "
             f"Best threshold = highest avg net R with at least {MIN_TRADES} trades "
             "(choosing it on these same years flatters the result a little; the holdout will tell).", "",
             "## Summary", "",
             "| Config | AUC long/short | Best threshold | Trades | Per month | Win rate | Avg net R | Total R | Profit factor | Max DD (R) |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for r in sorted(results, key=lambda r: -(r["thresholds"].get(r["best_threshold"], {}).get("avg_r_net", -9))):
        t = r["best_threshold"]
        s = r["thresholds"].get(t, {}) if t is not None else {}
        lines.append(f"| {r['name']} | {r['auc']['long']:.3f} / {r['auc']['short']:.3f} | {t if t is not None else '-'} | "
                     f"{s.get('trades', '-')} | {s.get('per_month', '-')} | {s.get('win_rate', '-')}% | "
                     f"{s.get('avg_r_net', '-')} | {s.get('total_r', '-')} | {s.get('profit_factor', '-')} | {s.get('max_dd_r', '-')} |")
    for r in results:
        lines += ["", f"## {r['name']}", "",
                  f"AUC long {r['auc']['long']}, short {r['auc']['short']} (0.5 = no skill). "
                  f"Base win rate long {r['base_win_rate']['long']}%, short {r['base_win_rate']['short']}%.", "",
                  "| Threshold | Trades | Per month | Win rate | Avg net R | Total R | PF | Max DD |", "|---|---|---|---|---|---|---|---|"]
        for t, s in r["thresholds"].items():
            if s.get("trades", 0) == 0:
                lines.append(f"| {t} | 0 | | | | | | |")
                continue
            lines.append(f"| {t} | {s['trades']} | {s['per_month']} | {s['win_rate']}% | {s['avg_r_net']} | "
                         f"{s['total_r']} | {s['profit_factor']} | {s['max_dd_r']} |")
        if r["yearly_at_best"]:
            lines += ["", f"By year at threshold {r['best_threshold']}:", "",
                      "| Year | Trades | Win rate | Avg net R | Total R |", "|---|---|---|---|---|"]
            for y, s in r["yearly_at_best"].items():
                lines.append(f"| {y} | {s['trades']} | {s['win_rate']}% | {s['avg_r_net']} | {s['total_r']} |")
    return "\n".join(lines) + "\n"


def main() -> None:
    p = argparse.ArgumentParser(description="Walk-forward training and evaluation.")
    p.add_argument("--symbol", default="BTCUSDT")
    p.add_argument("--only", nargs="*", help="config names to run (default: all)")
    p.add_argument("--save", help="config name to fit on all pre-holdout data and export to models/")
    a = p.parse_args()

    configs = [c for c in CONFIGS if not a.only or c.name in a.only]
    results = []
    for cfg in configs:
        r = evaluate(cfg, a.symbol)
        results.append(r)
        t = r["best_threshold"]
        s = r["thresholds"].get(t, {}) if t is not None else {}
        print(f"{cfg.name:20} AUC {r['auc']['long']:.3f}/{r['auc']['short']:.3f}  best thr {t}  "
              f"trades {s.get('trades', 0)}  win {s.get('win_rate', '-')}%  avg net R {s.get('avg_r_net', '-')}  "
              f"PF {s.get('profit_factor', '-')}", flush=True)

    out = ROOT / "reports" / "phase4.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text(report(results))
    (ROOT / "reports" / "phase4.json").write_text(json.dumps(results, indent=2, default=str))
    print(f"report -> {out.relative_to(ROOT)}")

    if a.save:
        cfg = next(c for c in CONFIGS if c.name == a.save)
        thr = next((r["best_threshold"] for r in results if r["name"] == a.save), None)
        print(f"saved -> {fit_final(cfg, thr, a.symbol).relative_to(ROOT)}")


if __name__ == "__main__":
    main()
