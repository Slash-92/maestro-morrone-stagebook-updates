"""Prototipo di ricerca. Eseguire da crypto-trader/: python research/<file>.py"""
import sys; sys.path.insert(0, ".")
import numpy as np, pandas as pd
from trader import data as dl
from trader.backtest import metrics
data={s:dl.load(s) for s in ["BTC-USD","ETH-USD"]}
C=pd.DataFrame({k:v.close for k,v in data.items()}).dropna()
O=pd.DataFrame({k:v.open for k,v in data.items()}).reindex(C.index)
def bt(lbs=(20,60,120), tvol=0.5, cap=0.5, band=0.1, cost_bps=15, start="2018-01-01", ma=None):
    r=C.pct_change()
    sig=sum((C/C.shift(l)-1>0).astype(float) for l in lbs)/len(lbs)
    if ma: sig = sig*(C>C.rolling(ma).mean())
    vol=r.ewm(span=30).std()*np.sqrt(365)
    w=(sig*tvol/vol).clip(upper=cap)
    s=w.sum(axis=1); w=w.div(s.where(s>1,1),axis=0)   # niente leva
    w=w.shift(1)  # decisione a chiusura, eseguita al giorno dopo
    w=w[w.index>=pd.Timestamp(start,tz="UTC")]
    held=pd.DataFrame(0.0,index=w.index,columns=w.columns); cur=pd.Series(0.0,index=w.columns); turn=[]
    for d,row in w.fillna(0).iterrows():
        diff=row-cur; ch=diff.abs()>band
        if ((row==0)&(cur>0)).any(): ch|=(row==0)&(cur>0)
        cur=cur.where(~ch,row); held.loc[d]=cur; turn.append(diff[ch].abs().sum())
    rr=r.reindex(held.index)
    pr=(held*rr).sum(axis=1)-np.array(turn)*cost_bps/1e4
    eq=(1+pr).cumprod()*10000
    tr=pd.DataFrame({"pnl":[1],"return":[0]})
    m=metrics(eq,tr,(C.reindex(eq.index)/C.reindex(eq.index).iloc[0]).mean(axis=1))
    m["esposizione_media"]=held.sum(axis=1).mean(); m["turnover_annuo"]=sum(turn)/len(turn)*365
    return m
print("config                          start   | CAGR   maxDD  Sharpe Calmar expo  turn")
for start in ["2018-01-01","2021-11-01","2024-01-01"]:
  for name,kw in [("tsmom 20/60/120 tv50",{}),("tsmom tv35",dict(tvol=0.35)),("tsmom tv80 cap1",dict(tvol=0.8,cap=1.0)),
                  ("tsmom 30/90/180",dict(lbs=(30,90,180))),("tsmom +MA100",dict(ma=100))]:
    m=bt(start=start,**kw)
    print(f"{name:30s} {start[:7]} | {m['cagr']:6.1%} {m['max_drawdown']:6.1%} {m['sharpe']:5.2f} {m['calmar']:5.2f} {m['esposizione_media']:4.0%} {m['turnover_annuo']:5.1f}")
