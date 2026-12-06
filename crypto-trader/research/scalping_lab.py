"""Laboratorio di scalping: le strategie intraday più diffuse su candele da 1 e 5 minuti.

Per ogni strategia si misura il guadagno medio per operazione PRIMA dei costi (edge lordo,
in punti base: 1 bp = 0,01%) e il risultato netto con diversi livelli di costo:
   0 bp  = mondo ideale
   2 bp  = exchange centralizzato, ordini limit, livello VIP (maker)
  10 bp  = exchange centralizzato, utente normale (taker ~0,05-0,1%)
  30 bp  = DEX su L2 (fee pool 0,05% + slippage + gas su 50 €)
I costi sono per lato: un'operazione completa (apri + chiudi) li paga due volte.
Decisione a chiusura della candela, esecuzione su quella successiva (nessun look-ahead).

Eseguire da crypto-trader/:  python research/scalping_lab.py
"""
import sys
sys.path.insert(0, ".")
from pathlib import Path

import numpy as np
import pandas as pd

from trader import data as dl

COSTS = [0, 2, 10, 30]
ASSETS = ["BTC-USD", "ETH-USD", "SOL-USD"]
OUT = Path("research/results")


def rsi(x, n):
    d = x.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn)


def hold(entry_long, entry_short, exit_long, exit_short):
    """Macchina a stati: +1 / -1 / 0."""
    pos = pd.Series(np.nan, index=entry_long.index)
    pos[exit_long | exit_short] = 0.0
    pos[entry_long] = 1.0
    pos[entry_short] = -1.0
    return pos.ffill().fillna(0)


def timed(signal, bars):
    """Posizione mantenuta per `bars` candele dopo il segnale (+1/-1)."""
    s = signal.replace(0, np.nan)
    return s.ffill(limit=bars - 1).fillna(0)


def strategies(df):
    c, h, l, v = df.close, df.high, df.low, df.volume
    r = c.pct_change()
    S = {}
    e9, e21 = c.ewm(span=9).mean(), c.ewm(span=21).mean()
    S["Incrocio EMA 9/21"] = np.sign(e9 - e21)
    rs = rsi(c, 14)
    S["RSI 14 ipervenduto/ipercomprato (30/70)"] = hold(rs < 30, rs > 70, rs > 50, rs < 50)
    rs2 = rsi(c, 2)
    S["RSI 2 estremo (5/95)"] = hold(rs2 < 5, rs2 > 95, rs2 > 60, rs2 < 40)
    mid, sd = c.rolling(20).mean(), c.rolling(20).std()
    S["Bollinger 20/2 ritorno alla media"] = hold(c < mid - 2 * sd, c > mid + 2 * sd, c >= mid, c <= mid)
    vwap = (c * v).rolling(60).sum() / v.rolling(60).sum()
    dev = c / vwap - 1
    z = dev / dev.rolling(240).std()
    S["Ritorno al VWAP (z > 2)"] = hold(z < -2, z > 2, z >= 0, z <= 0)
    hi, lo = h.rolling(20).max().shift(1), l.rolling(20).min().shift(1)
    S["Breakout 20 candele (tieni 10)"] = timed(pd.Series(np.where(c > hi, 1, np.where(c < lo, -1, 0)), c.index), 10)
    S["Segui l'ultima candela"] = np.sign(r).fillna(0)
    S["Contro l'ultima candela"] = -np.sign(r).fillna(0)
    spike = v > 4 * v.rolling(60).mean().shift(1)
    S["Picco di volume: segui (tieni 5)"] = timed(pd.Series(np.where(spike, np.sign(r), 0), c.index), 5)
    S["Picco di volume: contro (tieni 5)"] = timed(pd.Series(np.where(spike, -np.sign(r), 0), c.index), 5)
    m = c.ewm(span=12).mean() - c.ewm(span=26).mean()
    S["MACD 12/26/9"] = np.sign(m - m.ewm(span=9).mean())
    return {k: pd.Series(v, index=c.index).fillna(0) for k, v in S.items()}


def evaluate(pos, ret, long_only):
    if long_only:
        pos = pos.clip(lower=0)
    held = pos.shift(1).fillna(0)
    gross = held * ret.fillna(0)
    turnover = held.diff().abs().fillna(0)
    round_trips = turnover.sum() / 2
    days = (ret.index[-1] - ret.index[0]).total_seconds() / 86400
    out = {"operazioni_giorno": round_trips / days,
           "edge_lordo_bp": gross.sum() / round_trips * 1e4 if round_trips else 0.0,
           "in_posizione": (held != 0).mean()}
    for cst in COSTS:
        net = gross - turnover * cst / 1e4
        out[f"netto_{cst}bp"] = float(np.expm1(np.log1p(net).sum()))   # rendimento composto del periodo
    out["costo_pareggio_bp"] = out["edge_lordo_bp"] / 2                 # costo per lato che azzera l'edge
    return out


def main():
    rows = []
    for tf, start in (("1m", "2026-10-07"), ("5m", "2025-12-06")):
        for a in ASSETS:
            df = dl.load(a, tf, start=start)
            ret = df.close.pct_change()
            for name, pos in strategies(df).items():
                for lo in (False, True):
                    rows.append({"tf": tf, "asset": a, "strategia": name,
                                 "lato": "solo long" if lo else "long+short",
                                 "giorni": round((df.index[-1] - df.index[0]).days),
                                 **evaluate(pos, ret, lo)})
            bh = df.close.iloc[-1] / df.close.iloc[0] - 1
            rows.append({"tf": tf, "asset": a, "strategia": "Buy & hold", "lato": "-", "netto_0bp": bh})
    T = pd.DataFrame(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    T.to_csv(OUT / "scalping.csv", index=False)

    agg = (T[T.strategia != "Buy & hold"]
           .groupby(["tf", "strategia", "lato"])
           [["operazioni_giorno", "edge_lordo_bp", "costo_pareggio_bp"] + [f"netto_{c}bp" for c in COSTS]]
           .mean().reset_index().sort_values(["tf", "edge_lordo_bp"], ascending=[True, False]))
    pd.set_option("display.width", 250)
    fmt = {c: "{:.0%}".format for c in agg.columns if c.startswith("netto")}
    fmt.update({"operazioni_giorno": "{:.0f}".format, "edge_lordo_bp": "{:.2f}".format,
                "costo_pareggio_bp": "{:.2f}".format})
    print("Media su BTC, ETH, SOL. 1m = ultimi 60 giorni, 5m = ultimo anno.\n")
    print(agg.to_string(index=False, formatters=fmt))
    print("\nBuy & hold nello stesso periodo:")
    print(T[T.strategia == "Buy & hold"][["tf", "asset", "netto_0bp"]].to_string(
        index=False, formatters={"netto_0bp": "{:.1%}".format}))
    best = agg.sort_values("netto_10bp", ascending=False).head(3)
    print("\nMigliori con costi da utente normale (10 bp):")
    print(best[["tf", "strategia", "lato", "edge_lordo_bp", "netto_10bp", "netto_30bp"]].to_string(index=False, formatters=fmt))


if __name__ == "__main__":
    main()
