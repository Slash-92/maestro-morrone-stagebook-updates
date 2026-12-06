"""Prototipo di ricerca. Eseguire da crypto-trader/: python research/<file>.py"""
import sys; sys.path.insert(0, ".")
import pandas as pd
from dataclasses import replace
from trader.config import Settings
from trader import data as dl
from trader.backtest import run
data={s:dl.load(s) for s in ["BTC-USD","ETH-USD"]}
end=data["BTC-USD"].index[-1]
print("start   risk alloc |  CAGR   maxDD  Sharpe  PF  trades | B&H CAGR  B&H DD")
for start in ["2018-01-01","2021-11-01"]:
  for r,a in [(0.01,0.5),(0.02,0.5),(0.03,0.5),(0.02,1.0),(0.04,1.0)]:
    s=Settings(); s=replace(s,strategy=replace(s.strategy,risk_per_trade=r,max_alloc=a))
    m=run(data,s,start=start).metrics
    days=(end-pd.Timestamp(start,tz='UTC')).days
    bh=(1+m['buy_hold_totale'])**(365/days)-1
    print(f"{start[:7]} {r:4.0%} {a:4.0%}  | {m['cagr']:6.1%} {m['max_drawdown']:6.1%}  {m['sharpe']:.2f}  {m['profit_factor']:.2f}  {m['n_trade']:3d}  | {bh:6.1%}  {m['buy_hold_max_dd']:6.1%}")
