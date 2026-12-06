"""Simulazione realistica: 200 € iniziali sul wallet, strategia combinata Turtle + pump da notizie.

- Segnali a chiusura giornaliera, esecuzione all'apertura del giorno dopo.
- Massimo 3 posizioni, ognuna ~1/3 del capitale (priorità ai pump, poi al momentum a 30 giorni).
- Turtle: entra se chiude sopra il massimo a 20 giorni, esce se chiude sotto il minimo a 10.
- Pump: entra se volume > 3x la media a 20 giorni e rialzo > 10%, esce dopo 5 giorni
  (o prima se scatta l'uscita Turtle).
- Costi per swap: commissione pool (0,05% BTC/ETH, 0,3% altre) + slippage 0,1% + gas 0,10 $.

Eseguire da crypto-trader/:  python research/sim_200.py
"""
import sys
sys.path.insert(0, ".")
import numpy as np
import pandas as pd

from trader import data as dl

FULL = ["BTC-USD", "ETH-USD", "SOL-USD", "XRP-USD", "ADA-USD", "DOGE-USD", "AVAX-USD", "LINK-USD",
        "DOT-USD", "LTC-USD", "BCH-USD", "UNI-USD", "AAVE-USD", "ATOM-USD", "XLM-USD", "ETC-USD",
        "FIL-USD", "ALGO-USD", "NEAR-USD", "MATIC-USD", "SHIB-USD", "SUI-USD", "PEPE-USD", "BONK-USD", "WIF-USD"]
# acquistabili da MetaMask su Arbitrum/Base con pool Uniswap liquidi
L2 = ["BTC-USD", "ETH-USD", "LINK-USD", "UNI-USD", "AAVE-USD"]
MAJORS = {"BTC-USD", "ETH-USD"}
SLIP, GAS = 0.001, 0.10


def simulate(universe, start="2019-01-01", end=None, cash0=200.0, slots=3, btc_filter=False):
    fr = {s: dl.load(s, start="2017-01-01") for s in universe}
    C = pd.DataFrame({s: f.close for s, f in fr.items()})
    O = pd.DataFrame({s: f.open for s, f in fr.items()}).reindex(C.index)
    V = pd.DataFrame({s: f.volume * f.close for s, f in fr.items()}).reindex(C.index)
    hi20 = C.rolling(20).max().shift(1)
    lo10 = C.rolling(10).min().shift(1)
    r = C.pct_change()
    pump = (V > 3 * V.rolling(20).mean().shift(1)) & (r > 0.10)
    turtle = C > hi20
    mom = C / C.shift(30)
    btc_ok = C["BTC-USD"] > C["BTC-USD"].rolling(100).mean() if "BTC-USD" in C else pd.Series(True, C.index)
    dates = C.index[(C.index >= pd.Timestamp(start, tz="UTC"))]
    if end:
        dates = dates[dates < pd.Timestamp(end, tz="UTC")]

    cash, pos, trades, curve, costs_paid = cash0, {}, [], [], 0.0
    pending_buy, pending_sell = [], []
    for d in dates:
        # esecuzione all'apertura
        for s in pending_sell:
            if s in pos and not np.isnan(O.at[d, s]):
                p = pos.pop(s)
                fee = 0.0005 if s in MAJORS else 0.003
                gross = p["units"] * O.at[d, s]
                proceeds = gross * (1 - fee - SLIP) - GAS
                costs_paid += gross - proceeds
                cash += proceeds
                trades.append({"asset": s, "tipo": p["tipo"], "entrata": p["date"], "uscita": d.date(),
                               "pnl": proceeds - p["cost"]})
        pending_sell = []
        for s, tipo in pending_buy:
            if s in pos or len(pos) >= slots or np.isnan(O.at[d, s]):
                continue
            equity = cash + sum(p["units"] * C.at[d, k] for k, p in pos.items() if not np.isnan(C.at[d, k]))
            usd = min(cash, equity / slots)
            if usd < 20:
                continue
            fee = 0.0005 if s in MAJORS else 0.003
            units = (usd - GAS) * (1 - fee - SLIP) / O.at[d, s]
            costs_paid += usd - units * O.at[d, s]
            cash -= usd
            pos[s] = {"units": units, "cost": usd, "date": d.date(), "tipo": tipo, "days": 0}
        pending_buy = []

        # chiusura: valutazione e nuovi segnali
        equity = cash + sum(p["units"] * C.at[d, k] for k, p in pos.items() if not np.isnan(C.at[d, k]))
        curve.append((d, equity))
        for s, p in pos.items():
            p["days"] += 1
            c = C.at[d, s]
            if (c < lo10.at[d, s]) or (p["tipo"] == "pump" and p["days"] >= 5 and not turtle.at[d, s]):
                pending_sell.append(s)
        free = slots - len(pos) + len(pending_sell)
        if free > 0 and (not btc_filter or btc_ok.at[d]):
            cands = []
            for s in C.columns:
                if s in pos or np.isnan(C.at[d, s]):
                    continue
                if pump.at[d, s]:
                    cands.append((2, mom.at[d, s], s, "pump"))
                elif turtle.at[d, s]:
                    cands.append((1, mom.at[d, s], s, "turtle"))
            cands.sort(reverse=True)
            pending_buy = [(s, t) for _, _, s, t in cands[:free]]

    eq = pd.Series(dict(curve))
    return eq, pd.DataFrame(trades), costs_paid


def report(name, universe, **kw):
    eq, tr, costs = simulate(universe, **kw)
    yrs = (eq.index[-1] - eq.index[0]).days / 365
    dd = (eq / eq.cummax() - 1).min()
    print(f"\n=== {name} — 200 € dal {eq.index[0].date()} al {eq.index[-1].date()} ===")
    print(f"Valore finale {eq.iloc[-1]:,.0f} €  (annuo {(eq.iloc[-1] / 200) ** (1 / yrs) - 1:.1%}), "
          f"minimo toccato {eq.min():.0f} €, calo max {dd:.1%}")
    print(f"Operazioni {len(tr)} ({len(tr) / yrs:.0f}/anno), vincenti {np.mean(tr.pnl > 0):.0%}, "
          f"costi totali pagati {costs:,.0f} €")

    # ogni anno solare ripartendo da 200 €
    rows = []
    for y in range(2019, 2027):
        e, t, c = simulate(universe, start=f"{y}-01-01", end=f"{y + 1}-01-01", **kw)
        rows.append(f"{y}: {e.iloc[-1]:4.0f} € (min {e.min():3.0f} €, {len(t)} op.)")
    print("Partendo da 200 € a inizio di ogni anno:\n  " + "\n  ".join(rows))
    return eq


if __name__ == "__main__":
    report("Paniere completo (25 crypto, serve un exchange)", FULL)
    report("Paniere acquistabile da MetaMask su L2 (BTC, ETH, LINK, UNI, AAVE)", L2)
    report("Paniere L2 + filtro: compra solo se BTC sopra la media a 100 giorni", L2, btc_filter=True)
