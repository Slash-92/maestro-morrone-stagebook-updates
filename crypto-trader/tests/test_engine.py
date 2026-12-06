import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from trader import data as dl
from trader.backtest import run, Engine, prepare
from trader.config import Settings
from trader.indicators import add_indicators
from trader.paper import run_paper


def test_no_lookahead_donchian():
    df = dl.synthetic(300, 3)
    f = add_indicators(df, Settings().strategy)
    i = 100
    assert f["don_high"].iloc[i] == df["high"].iloc[i - 20:i].max()


def test_future_data_does_not_change_past_decisions():
    df = dl.synthetic(1200, 9)
    full = run({"A": df}).trades
    cut = run({"A": df.iloc[:900]}).trades
    cutoff = str(df.index[899].date())
    closed_before = full[full.exit_date < cutoff]
    cut_closed = cut[(cut.reason != "fine test") & (cut.exit_date < cutoff)]
    assert len(closed_before) >= 5
    assert len(closed_before) == len(cut_closed)
    assert np.allclose(closed_before.pnl.values, cut_closed.pnl.values)


def test_risk_per_trade_is_bounded():
    s = Settings()
    res = run({"A": dl.synthetic(2000, 5)}, s)
    stops = res.trades[res.trades.reason == "stop"]
    assert len(stops) > 0
    # una perdita da stop non deve superare di molto l'1% (gap e costi a parte)
    assert (stops.pnl.values / 10_000 > -0.03).all()


def test_costs_reduce_returns():
    df = {"A": dl.synthetic(1500, 6)}
    cheap = run(df, Settings()).metrics["rendimento_totale"]
    s = Settings()
    s.costs.fee_bps, s.costs.gas_usd = 100, 20
    assert run(df, s).metrics["rendimento_totale"] < cheap


def test_engine_state_roundtrip():
    s = Settings()
    rows = prepare({"A": dl.synthetic(600, 7)}, s)
    dates = sorted(rows["A"])
    a = Engine(s)
    for d in dates:
        a.step(str(d.date()), {"A": rows["A"][d]})
    b = Engine(s)
    for d in dates[:400]:
        b.step(str(d.date()), {"A": rows["A"][d]})
    b = Engine.from_dict(json.loads(json.dumps(b.to_dict())), s)
    for d in dates[400:]:
        b.step(str(d.date()), {"A": rows["A"][d]})
    assert abs(a.equity() - b.equity()) < 1e-6


def test_paper_incremental(tmp_path):
    df = dl.synthetic(800, 8)
    r1 = run_paper(["A"], frames={"A": df.iloc[:700]}, now=datetime(2020, 1, 1, tzinfo=timezone.utc),
                   state_dir=tmp_path)
    assert r1["candele_processate"] == 1
    r2 = run_paper(["A"], frames={"A": df}, now=datetime(2030, 1, 1, tzinfo=timezone.utc), state_dir=tmp_path)
    assert r2["candele_processate"] == 100
    r3 = run_paper(["A"], frames={"A": df}, now=datetime(2030, 1, 1, tzinfo=timezone.utc), state_dir=tmp_path)
    assert r3["candele_processate"] == 0
