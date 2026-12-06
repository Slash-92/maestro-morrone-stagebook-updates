"""Paper trading: prezzi reali, soldi finti. Va eseguito una volta al giorno dopo le 00:05 UTC
(chiusura della candela giornaliera). Ogni esecuzione processa le candele chiuse nuove,
salva lo stato e scrive un diario delle decisioni."""
from __future__ import annotations

import json
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from .config import Settings, StrategyParams, CostModel, RiskLimits
from .backtest import Engine, prepare
from . import data as dl

PAPER_DIR = Path(__file__).resolve().parent.parent / "paper"


def _load_settings(d: dict) -> Settings:
    return Settings(StrategyParams(**d["strategy"]), CostModel(**d["costs"]), RiskLimits(**d["risk"]))


def run_paper(assets: list[str], settings: Settings | None = None, cash: float = 10_000.0,
              frames: dict[str, pd.DataFrame] | None = None, now: datetime | None = None,
              state_dir: Path = PAPER_DIR) -> dict:
    state_dir.mkdir(parents=True, exist_ok=True)
    state_file, journal = state_dir / "state.json", state_dir / "journal.jsonl"

    if state_file.exists():
        saved = json.loads(state_file.read_text())
        settings = _load_settings(saved["settings"])   # i parametri restano fissi durante il test
        eng = Engine.from_dict(saved["engine"], settings)
        assets = saved["assets"]
    else:
        settings = settings or Settings()
        eng = Engine(settings, cash)

    frames = frames or {a: dl.load(a, "1d", refresh=True) for a in assets}
    today = pd.Timestamp(now or datetime.now(timezone.utc)).normalize()
    if today.tzinfo is None:
        today = today.tz_localize("UTC")
    frames = {a: f[f.index < today] for a, f in frames.items()}   # solo candele chiuse
    rows = prepare(frames, settings)
    dates = sorted(set().union(*[r.keys() for r in rows.values()]))
    if eng.last_date is None:
        dates = dates[-1:]   # primo avvio: si parte dall'ultima candela, niente storia
    else:
        dates = [d for d in dates if str(d.date()) > eng.last_date]

    n_events = len(eng.events)
    for d in dates:
        eng.step(str(d.date()), {k: r[d] for k, r in rows.items() if d in r})

    with journal.open("a") as fh:
        for ev in eng.events[n_events:]:
            fh.write(json.dumps(ev, default=float) + "\n")
    state_file.write_text(json.dumps({
        "assets": assets,
        "settings": {"strategy": settings.strategy.to_dict(), "costs": settings.costs.to_dict(),
                     "risk": settings.risk.to_dict()},
        "engine": eng.to_dict(),
    }, indent=2, default=float))

    return {
        "candele_processate": len(dates), "ultima_data": eng.last_date,
        "equity": round(eng.equity(), 2), "cash": round(eng.cash, 2),
        "posizioni": {k: {"unita": round(v.units, 6), "entrata": round(v.entry_price, 2), "stop": round(v.stop, 2)}
                      for k, v in eng.pos.items()},
        "ordini_per_domani": {"compra": eng.pending_entry, "vendi": sorted(eng.pending_exit)},
        "nuovi_eventi": eng.events[n_events:],
        "trade_chiusi": len(eng.trades),
    }
