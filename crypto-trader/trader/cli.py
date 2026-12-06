"""Uso:
  python -m trader.cli download --assets BTC-USD ETH-USD
  python -m trader.cli backtest --assets BTC-USD ETH-USD [--fee-bps 30 --gas 5]
  python -m trader.cli walkforward --assets BTC-USD ETH-USD
  python -m trader.cli paper --assets BTC-USD ETH-USD
  python -m trader.cli demo           # tutto su dati sintetici, senza rete
"""
import argparse
import json
from dataclasses import replace

from .config import Settings
from . import data as dl
from .backtest import run, format_metrics
from .walkforward import walk_forward
from .paper import run_paper


def build_settings(a) -> Settings:
    s = Settings()
    strat = {k: getattr(a, k) for k in ("entry_n", "exit_n", "atr_mult", "ema_slow", "risk_per_trade")
             if getattr(a, k, None) is not None}
    costs = {k: v for k, v in (("fee_bps", a.fee_bps), ("slippage_bps", a.slippage_bps), ("gas_usd", a.gas))
             if v is not None}
    return replace(s, strategy=replace(s.strategy, **strat), costs=replace(s.costs, **costs))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="trader")
    ap.add_argument("cmd", choices=["download", "backtest", "walkforward", "paper", "demo"])
    ap.add_argument("--assets", nargs="+", default=["BTC-USD", "ETH-USD"])
    ap.add_argument("--start", default="2017-01-01")
    ap.add_argument("--cash", type=float, default=10_000)
    for name, typ in (("entry_n", int), ("exit_n", int), ("atr_mult", float), ("ema_slow", int),
                      ("risk_per_trade", float), ("fee_bps", float), ("slippage_bps", float), ("gas", float)):
        ap.add_argument("--" + name.replace("_", "-"), dest=name, type=typ)
    a = ap.parse_args(argv)
    s = build_settings(a)

    if a.cmd == "download":
        for sym in a.assets:
            df = dl.load(sym, "1d", refresh=True, start=a.start)
            print(f"{sym}: {len(df)} candele {df.index[0].date()} → {df.index[-1].date()}")
        return

    if a.cmd == "demo":
        data = {"SYN-A": dl.synthetic(2000, 1), "SYN-B": dl.synthetic(2000, 2)}
    elif a.cmd != "paper":
        data = {sym: dl.load(sym, "1d", start=a.start) for sym in a.assets}

    if a.cmd in ("backtest", "demo"):
        res = run(data, s, a.cash)
        print(f"Backtest {list(data)}  {res.equity.index[0].date()} → {res.equity.index[-1].date()}")
        print(format_metrics(res.metrics))
        if len(res.trades):
            print("\nUltimi trade:")
            print(res.trades.tail(10).to_string(index=False, float_format=lambda x: f"{x:,.2f}"))
    if a.cmd in ("walkforward", "demo"):
        win, eq, m = walk_forward(data, s)
        print("\nWalk-forward (solo periodi out-of-sample):")
        print(win.to_string(index=False, formatters={c: "{:.1%}".format for c in
                                                     ("oos_rendimento", "oos_max_dd", "oos_buy_hold")}))
        print(format_metrics(m))
    if a.cmd == "paper":
        print(json.dumps(run_paper(a.assets, s, a.cash), indent=2, ensure_ascii=False, default=float))


if __name__ == "__main__":
    main()
