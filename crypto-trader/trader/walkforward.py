"""Ottimizzazione walk-forward: si scelgono i parametri su una finestra passata (in-sample)
e si verificano sul periodo successivo mai visto (out-of-sample). Solo il risultato
out-of-sample conta: è la stima più onesta di come andrebbe dal vivo."""
from __future__ import annotations

import itertools
from dataclasses import replace

import pandas as pd

from .config import Settings
from .backtest import run, prepare, metrics

GRID = {
    "entry_n": [20, 40, 55],
    "exit_n": [10, 20],
    "atr_mult": [2.5, 3.0, 4.0],
    "ema_slow": [100, 200],
}


def candidates(base: Settings):
    keys = list(GRID)
    for combo in itertools.product(*GRID.values()):
        params = replace(base.strategy, **dict(zip(keys, combo)))
        if params.exit_n >= params.entry_n or params.ema_fast >= params.ema_slow:
            continue
        yield replace(base, strategy=params)


def score(m: dict) -> float:
    """Obiettivo: rendimento corretto per il drawdown, con un minimo di operazioni."""
    if m["n_trade"] < 4:
        return float("-inf")
    return m["calmar"]


def walk_forward(data: dict[str, pd.DataFrame], base: Settings | None = None,
                 train_years: float = 3, test_months: int = 6, warmup_days: int = 250):
    base = base or Settings()
    all_dates = sorted(set().union(*[df.index for df in data.values()]))
    first, last = all_dates[0] + pd.Timedelta(days=warmup_days), all_dates[-1]
    train = pd.DateOffset(days=int(train_years * 365))
    test = pd.DateOffset(months=test_months)

    cache = {}
    def prep(s):
        key = tuple(sorted(s.strategy.to_dict().items()))
        if key not in cache:
            cache[key] = prepare(data, s)
        return cache[key]

    windows, oos_curves, oos_trades = [], [], []
    t0 = first
    while t0 + train + test <= last + pd.Timedelta(days=1):
        tr_s, tr_e, te_e = t0, t0 + train, t0 + train + test
        best, best_score = None, float("-inf")
        for cand in candidates(base):
            res = run(data, cand, start=tr_s, end=tr_e, prepared=prep(cand))
            sc = score(res.metrics)
            if sc > best_score:
                best, best_score = cand, sc
        best = best or base
        oos = run(data, best, start=tr_e, end=te_e, prepared=prep(best))
        oos_curves.append(oos.equity.pct_change().fillna(0))
        if len(oos.trades):
            oos_trades.append(oos.trades)
        windows.append({
            "train": f"{tr_s.date()} → {tr_e.date()}", "test": f"{tr_e.date()} → {te_e.date()}",
            "params": {k: getattr(best.strategy, k) for k in GRID},
            "train_calmar": round(best_score, 2),
            "oos_rendimento": oos.metrics["rendimento_totale"],
            "oos_max_dd": oos.metrics["max_drawdown"],
            "oos_buy_hold": oos.metrics["buy_hold_totale"],
        })
        t0 = t0 + test

    rets = pd.concat(oos_curves)
    rets = rets[~rets.index.duplicated()]
    eq = (1 + rets).cumprod() * 10_000
    trades = pd.concat(oos_trades, ignore_index=True) if oos_trades else pd.DataFrame(columns=["pnl", "return"])
    closes = pd.DataFrame({k: v["close"] for k, v in data.items()}).reindex(eq.index).ffill().bfill()
    bench = (closes / closes.iloc[0]).mean(axis=1) * 10_000
    return pd.DataFrame(windows), eq, metrics(eq, trades, bench)
