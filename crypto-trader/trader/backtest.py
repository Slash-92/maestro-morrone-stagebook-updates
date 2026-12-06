"""Motore di trading a barre, long-only, multi-asset, senza look-ahead.

Lo stesso `Engine` è usato dal backtest e dal paper trading.
Sequenza per ogni barra:
 1. all'apertura si eseguono gli ordini decisi alla chiusura precedente;
 2. durante la barra si controllano gli stop (se il minimo tocca lo stop si esce
    allo stop, o all'apertura se il prezzo apre già sotto: gap);
 3. alla chiusura si aggiornano trailing stop e segnali per la barra successiva.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict

import numpy as np
import pandas as pd

from .config import Settings
from .indicators import add_indicators
from . import strategy as st


@dataclass
class Position:
    units: float
    entry_price: float
    entry_date: str
    cost_usd: float
    stop: float
    highest_close: float


def _buy(usd: float, price: float, costs) -> tuple[float, float]:
    """Spende `usd` dollari: ritorna (unità ottenute, prezzo medio effettivo)."""
    net = max(usd - costs.gas_usd, 0.0) * (1 - (costs.fee_bps + costs.slippage_bps) / 1e4)
    units = net / price
    return units, (usd / units if units else price)


def _sell(units: float, price: float, costs) -> float:
    return max(units * price * (1 - (costs.fee_bps + costs.slippage_bps) / 1e4) - costs.gas_usd, 0.0)


class Engine:
    def __init__(self, settings: Settings | None = None, cash: float = 10_000.0):
        self.s = settings or Settings()
        self.cash = cash
        self.peak = cash
        self.pos: dict[str, Position] = {}
        self.pending_entry: dict[str, float] = {}
        self.pending_exit: set[str] = set()
        self.last_close: dict[str, float] = {}
        self.trades: list[dict] = []
        self.events: list[dict] = []   # diario leggibile delle decisioni
        self.last_date: str | None = None

    # ---- stato serializzabile (per il paper trading) ----
    def to_dict(self) -> dict:
        return {
            "cash": self.cash, "peak": self.peak,
            "pos": {k: asdict(v) for k, v in self.pos.items()},
            "pending_entry": self.pending_entry, "pending_exit": sorted(self.pending_exit),
            "last_close": self.last_close, "trades": self.trades, "last_date": self.last_date,
        }

    @classmethod
    def from_dict(cls, d: dict, settings: Settings) -> "Engine":
        e = cls(settings, d["cash"])
        e.peak = d["peak"]
        e.pos = {k: Position(**v) for k, v in d["pos"].items()}
        e.pending_entry = d["pending_entry"]
        e.pending_exit = set(d["pending_exit"])
        e.last_close = d["last_close"]
        e.trades = d["trades"]
        e.last_date = d["last_date"]
        return e

    def equity(self) -> float:
        return self.cash + sum(p.units * self.last_close.get(k, p.entry_price) for k, p in self.pos.items())

    def _log(self, date, sym, action, **kw):
        self.events.append({"date": date, "asset": sym, "azione": action, **kw})

    def _close(self, sym, date, price, reason):
        ps = self.pos.pop(sym)
        proceeds = _sell(ps.units, price, self.s.costs)
        self.cash += proceeds
        t = {"asset": sym, "entry_date": ps.entry_date, "exit_date": date,
             "entry_price": ps.entry_price, "exit_price": price,
             "pnl": proceeds - ps.cost_usd, "return": proceeds / ps.cost_usd - 1, "reason": reason}
        self.trades.append(t)
        self._log(date, sym, "VENDI", prezzo=price, motivo=reason, pnl=round(t["pnl"], 2))

    def step(self, date: str, bars: dict, allow_entries: bool = True) -> float:
        """Processa una barra chiusa. `bars`: asset -> riga con open/high/low/close + indicatori."""
        p, costs, risk = self.s.strategy, self.s.costs, self.s.risk

        # 1) ordini all'apertura
        for sym in list(self.pending_exit):
            if sym in self.pos and sym in bars:
                self._close(sym, date, bars[sym].open, "segnale")
            self.pending_exit.discard(sym)
        for sym, usd in list(self.pending_entry.items()):
            if sym not in bars:
                continue
            del self.pending_entry[sym]
            usd = min(usd, self.cash)
            if usd >= risk.min_trade_usd and sym not in self.pos:
                o = bars[sym].open
                units, eff = _buy(usd, o, costs)
                self.cash -= usd
                stop = st.initial_stop(o, bars[sym].atr, p)
                self.pos[sym] = Position(units, eff, date, usd, stop, o)
                self._log(date, sym, "COMPRA", prezzo=o, usd=round(usd, 2), stop=round(stop, 2))

        # 2) stop intrabar
        for sym in list(self.pos):
            b = bars.get(sym)
            if b is not None and b.low <= self.pos[sym].stop:
                self._close(sym, date, min(b.open, self.pos[sym].stop), "stop")

        # 3) chiusura
        for sym, b in bars.items():
            self.last_close[sym] = float(b.close)
        eq = self.equity()
        self.peak = max(self.peak, eq)
        halted = eq < self.peak * (1 - risk.max_drawdown_halt)

        for sym, b in bars.items():
            if sym in self.pos:
                ps = self.pos[sym]
                ps.highest_close = max(ps.highest_close, float(b.close))
                if not np.isnan(b.atr):
                    ps.stop = float(st.trail_stop(ps.stop, ps.highest_close, b.atr, p))
                if st.exit_signal(b):
                    self.pending_exit.add(sym)
                    self._log(date, sym, "SEGNALE USCITA", chiusura=float(b.close))
            elif allow_entries and not halted and st.entry_signal(b):
                usd = st.position_size_usd(eq, b.close, b.atr, p)
                if usd >= risk.min_trade_usd:
                    self.pending_entry[sym] = float(usd)
                    self._log(date, sym, "SEGNALE ENTRATA", chiusura=float(b.close), usd=round(usd, 2))
            elif halted and st.entry_signal(b):
                self._log(date, sym, "ENTRATA BLOCCATA (drawdown)", equity=round(eq, 2))
        self.last_date = date
        return eq


@dataclass
class Result:
    equity: pd.Series
    trades: pd.DataFrame
    metrics: dict
    benchmark: pd.Series
    events: list


def prepare(data: dict[str, pd.DataFrame], settings: Settings) -> dict[str, dict]:
    """Calcola gli indicatori e indicizza le righe per data (accesso veloce)."""
    out = {}
    for k, df in data.items():
        f = add_indicators(df, settings.strategy)
        out[k] = dict(zip(f.index, f.itertuples()))
    return out


def run(data: dict[str, pd.DataFrame], settings: Settings | None = None, initial_cash: float = 10_000.0,
        start=None, end=None, prepared=None) -> Result:
    """Backtest. Gli indicatori usano tutta la storia disponibile (solo dati passati),
    ma si opera solo tra `start` ed `end`: utile per il walk-forward."""
    s = settings or Settings()
    rows = prepared or prepare(data, s)
    dates = sorted(set().union(*[r.keys() for r in rows.values()]))
    def ts(x):
        x = pd.Timestamp(x)
        return x.tz_localize("UTC") if x.tzinfo is None else x
    if start is not None:
        dates = [d for d in dates if d >= ts(start)]
    if end is not None:
        dates = [d for d in dates if d < ts(end)]
    eng = Engine(s, initial_cash)
    curve = []
    for d in dates:
        bars = {k: r[d] for k, r in rows.items() if d in r}
        curve.append((d, eng.step(str(d.date()), bars)))
    for sym in list(eng.pos):  # chiusura contabile a fine periodo
        eng._close(sym, str(dates[-1].date()), eng.last_close[sym], "fine test")
    eq = pd.Series(dict(curve), name="equity")
    tr = pd.DataFrame(eng.trades)
    closes = pd.DataFrame({k: data[k]["close"] for k in data}).reindex(dates).ffill().bfill()
    bench = (closes / closes.iloc[0]).mean(axis=1).mul(initial_cash).rename("buy_hold")
    return Result(eq, tr, metrics(eq, tr, bench), bench, eng.events)


def max_drawdown(eq: pd.Series) -> float:
    return float((eq / eq.cummax() - 1).min())


def metrics(eq: pd.Series, tr: pd.DataFrame, bench: pd.Series | None = None) -> dict:
    days = max((eq.index[-1] - eq.index[0]).days, 1)
    rets = eq.pct_change().dropna()
    cagr = (eq.iloc[-1] / eq.iloc[0]) ** (365 / days) - 1
    sd = rets.std()
    downside = rets[rets < 0].std()
    mdd = max_drawdown(eq)
    m = {
        "rendimento_totale": eq.iloc[-1] / eq.iloc[0] - 1, "cagr": cagr, "max_drawdown": mdd,
        "sharpe": float(rets.mean() / sd * np.sqrt(365)) if sd > 0 else 0.0,
        "sortino": float(rets.mean() / downside * np.sqrt(365)) if downside and downside > 0 else 0.0,
        "calmar": cagr / abs(mdd) if mdd < 0 else 0.0,
        "n_trade": int(len(tr)),
    }
    if len(tr):
        wins, losses = tr[tr.pnl > 0], tr[tr.pnl <= 0]
        m["win_rate"] = len(wins) / len(tr)
        loss_sum = abs(losses.pnl.sum())
        m["profit_factor"] = wins.pnl.sum() / loss_sum if loss_sum else float("inf")
        m["trade_medio"] = float(tr["return"].mean())
    if bench is not None:
        m["buy_hold_totale"] = bench.iloc[-1] / bench.iloc[0] - 1
        m["buy_hold_max_dd"] = max_drawdown(bench)
    return m


PCT = {"rendimento_totale", "cagr", "max_drawdown", "win_rate", "trade_medio", "buy_hold_totale", "buy_hold_max_dd"}


def format_metrics(m: dict) -> str:
    return "\n".join(f"  {k:<18} {v:>10.1%}" if k in PCT else f"  {k:<18} {v:>10.2f}" for k, v in m.items())
