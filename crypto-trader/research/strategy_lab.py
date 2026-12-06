"""Laboratorio: confronto delle strategie classiche dei trader professionisti sullo stesso
paniere di crypto, con le stesse regole (decisione a chiusura, esecuzione il giorno dopo,
costi inclusi) e parametri "da manuale" (non ottimizzati sui dati, per evitare overfitting).

Domanda finale: qualcuna, anche con la leva, porta 50 € a 500 € in 30 giorni con
probabilità ragionevole?

Eseguire da crypto-trader/:  python research/strategy_lab.py
"""
import sys
sys.path.insert(0, ".")
from pathlib import Path

import numpy as np
import pandas as pd

from trader import data as dl

UNIVERSE = ["BTC-USD", "ETH-USD", "SOL-USD", "XRP-USD", "ADA-USD", "DOGE-USD", "AVAX-USD", "LINK-USD",
            "DOT-USD", "LTC-USD", "BCH-USD", "UNI-USD", "AAVE-USD", "ATOM-USD", "XLM-USD", "ETC-USD",
            "FIL-USD", "ALGO-USD", "NEAR-USD", "MATIC-USD", "SHIB-USD", "SUI-USD", "PEPE-USD", "BONK-USD",
            "WIF-USD"]
START = "2019-01-01"
RECENT = "2023-12-01"         # ultimi 3 anni, valutati a parte
COST_BPS = 20                 # commissione DEX + slippage per ogni euro scambiato
OUT = Path("research/results")


def load_panel():
    frames = {s: dl.load(s, start="2017-01-01") for s in UNIVERSE}
    C = pd.DataFrame({s: f.close for s, f in frames.items()})
    O = pd.DataFrame({s: f.open for s, f in frames.items()})
    H = pd.DataFrame({s: f.high for s, f in frames.items()})
    L = pd.DataFrame({s: f.low for s, f in frames.items()})
    V = pd.DataFrame({s: f.volume * f.close for s, f in frames.items()})
    return C, O, H, L, V


def load_fng(index):
    rows = []
    for line in Path("data/fear_greed.csv").read_text().splitlines():
        parts = line.strip().split(",")
        if len(parts) == 3 and parts[0][:2].isdigit() and parts[1].isdigit():
            rows.append((pd.to_datetime(parts[0], format="%d-%m-%Y", utc=True), int(parts[1])))
    s = pd.Series(dict(rows)).sort_index()
    return s.reindex(index).ffill()


# ---------------------------------------------------------------- utilità
def sma(x, n): return x.rolling(n, min_periods=n).mean()


def rsi(x, n):
    d = x.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn)


def equal_weight(mask, C):
    """Peso 1/N sulle coin con segnale attivo, N = coin quotate quel giorno (esposizione ≤ 100%)."""
    listed = C.notna().sum(axis=1).replace(0, np.nan)
    return mask.astype(float).div(listed, axis=0).fillna(0)


def state_machine(entry, exit_):
    """Posizione 1 dopo entry, 0 dopo exit (per ogni colonna)."""
    pos = pd.DataFrame(np.nan, index=entry.index, columns=entry.columns)
    pos[entry] = 1.0
    pos[exit_ & ~entry] = 0.0
    return pos.ffill().fillna(0)


def top_k(score, k, C):
    score = score.where(C.notna())
    rank = score.rank(axis=1, ascending=False)
    return (rank <= k).astype(float) / k


def weekly(W):
    """Ribilanciamento solo il lunedì (riduce i costi)."""
    keep = W.index.dayofweek == 0
    return W.where(pd.Series(keep, index=W.index), np.nan).ffill().fillna(0)


# ---------------------------------------------------------------- strategie
def strategies(C, O, H, L, V, fng):
    btc = C[["BTC-USD"]]
    btc_up = (C["BTC-USD"] > sma(C["BTC-USD"], 100))
    S = {}
    one = lambda col, w: pd.DataFrame({c: (w if c == col else 0.0) for c in C.columns}, index=C.index)

    S["Buy & hold BTC"] = one("BTC-USD", 1.0)
    S["Buy & hold paniere (ribil. mensile)"] = (equal_weight(C.notna(), C)
                                                 .where(pd.Series(C.index.day == 1, index=C.index)).ffill().fillna(0))
    S["Trend: prezzo > SMA200"] = equal_weight(C > sma(C, 200), C)
    S["Golden cross SMA50/200"] = equal_weight(sma(C, 50) > sma(C, 200), C)
    hi20, lo10 = C.rolling(20).max().shift(1), C.rolling(10).min().shift(1)
    S["Turtle / Donchian 20-10"] = equal_weight(state_machine(C > hi20, C < lo10) > 0, C)
    ema12, ema26 = C.ewm(span=12).mean(), C.ewm(span=26).mean()
    macd = ema12 - ema26
    S["MACD 12/26/9"] = equal_weight((macd > macd.ewm(span=9).mean()) & (macd > 0), C)

    r = C.pct_change()
    sig = sum((C / C.shift(l) - 1 > 0).astype(float) for l in (20, 60, 120)) / 3
    vol = r.ewm(span=30).std() * np.sqrt(365)
    w = (sig * 0.4 / vol).where(C.notna()).fillna(0)
    w = w.div(C.notna().sum(axis=1), axis=0) * 3        # budget di rischio condiviso
    tot = w.sum(axis=1)
    S["Time-series momentum (vol-target)"] = w.div(tot.where(tot > 1, 1), axis=0)

    S["Momentum relativo top-3 (30g, settimanale)"] = weekly(top_k(C / C.shift(30), 3, C).mul(btc_up, axis=0))
    S["Momentum relativo top-1 (aggressivo)"] = weekly(top_k(C / C.shift(30), 1, C).mul(btc_up, axis=0))
    S["Reversal: compra le 3 peggiori della settimana"] = weekly(top_k(-(C / C.shift(7)), 3, C))
    rsi2 = rsi(C, 2)
    S["RSI(2) Connors + filtro SMA200"] = equal_weight(state_machine((rsi2 < 10) & (C > sma(C, 200)), rsi2 > 70) > 0, C)
    mid, sd = sma(C, 20), C.rolling(20).std()
    S["Bande di Bollinger (mean reversion)"] = equal_weight(state_machine(C < mid - 2 * sd, C > mid) > 0, C)
    m = (C[["BTC-USD", "ETH-USD"]] / C[["BTC-USD", "ETH-USD"]].shift(60) - 1).fillna(-1)
    pick = m.idxmax(axis=1)
    S["Dual momentum BTC/ETH/cash"] = pd.DataFrame(
        {c: ((pick == c) & (m.max(axis=1) > 0)).astype(float) for c in C.columns}, index=C.index)

    # sentiment (Fear & Greed): proxy delle notizie e dell'umore del mercato
    f = fng.reindex(C.index)
    contr = state_machine(pd.DataFrame({"BTC-USD": f < 25}), pd.DataFrame({"BTC-USD": f > 75}))["BTC-USD"]
    S["Sentiment contrarian (compra paura <25, vendi euforia >75)"] = one("BTC-USD", 1.0).mul(contr, axis=0)
    S["Trend BTC + esci con euforia estrema (>80)"] = one("BTC-USD", 1.0).mul(btc_up & (f <= 80), axis=0)
    dd90 = C["BTC-USD"] / C["BTC-USD"].rolling(90).max() - 1
    crash = (dd90 < -0.30).astype(float).replace(0, np.nan)
    crash = crash.ffill(limit=60).fillna(0)
    S["Compra il crollo (BTC -30% dai massimi, tieni 60g)"] = one("BTC-USD", 1.0).mul(crash, axis=0)

    # "notizie" via prezzo/volume: esplosione di volume e prezzo (pump da news), tieni 5 giorni
    spike = (V > 3 * V.rolling(20).mean().shift(1)) & (r > 0.10)
    held = spike.astype(float).replace(0, np.nan).ffill(limit=4).fillna(0)
    w = (held > 0).astype(float) * 0.25                 # 25% per pump, massimo 100% in totale
    tot = w.sum(axis=1)
    S["Insegui i pump da notizie (volume x3 e +10%, tieni 5g)"] = w.div(tot.where(tot > 1, 1), axis=0)
    return S


def larry_williams(C, O, H, L, k=0.5):
    """Breakout di volatilità intraday su BTC: compra se supera apertura + k·range di ieri, esce in chiusura."""
    c, o, h, l = C["BTC-USD"], O["BTC-USD"], H["BTC-USD"], L["BTC-USD"]
    trig = o + k * (h - l).shift(1)
    ret = np.where(h > trig, c / trig - 1 - 2 * COST_BPS / 1e4, 0.0)
    return pd.Series(ret, index=C.index)


# ---------------------------------------------------------------- motore e metriche
def returns_from_weights(W, C):
    r = C.pct_change().fillna(0)
    held = W.shift(1).fillna(0)           # decisione a chiusura, eseguita il giorno dopo
    turnover = held.diff().abs().sum(axis=1).fillna(0)
    return (held * r).sum(axis=1) - turnover * COST_BPS / 1e4


def leveraged_30d(rets, lev, window=30):
    """Per ogni finestra di 30 giorni: multiplo finale con leva, 0 se liquidato.
    Ottimistico: ignora i minimi intraday, i costi di finanziamento e le liquidazioni anticipate."""
    x = rets.values
    out = []
    for i in range(len(x) - window):
        eq = 1.0
        for v in x[i:i + window]:
            eq *= 1 + lev * v
            if eq <= 0.05:
                eq = 0.0
                break
        out.append(eq)
    return np.array(out)


def summarize(rets):
    eq = (1 + rets).cumprod()
    yrs = len(rets) / 365
    dd = (eq / eq.cummax() - 1).min()
    sh = rets.mean() / rets.std() * np.sqrt(365) if rets.std() > 0 else 0
    return eq.iloc[-1] ** (1 / yrs) - 1, dd, sh


def main():
    C, O, H, L, V = load_panel()
    C = C[C.index >= pd.Timestamp(START, tz="UTC") - pd.Timedelta(days=250)]
    O, H, L, V = (x.reindex(C.index) for x in (O, H, L, V))
    fng = load_fng(C.index)
    S = strategies(C, O, H, L, V, fng)
    R = {name: returns_from_weights(W.reindex(columns=C.columns).fillna(0), C) for name, W in S.items()}
    R["Breakout volatilità Larry Williams (BTC)"] = larry_williams(C, O, H, L)
    R = {k: v[v.index >= pd.Timestamp(START, tz="UTC")] for k, v in R.items()}

    rows = []
    for name, ret in R.items():
        cagr, dd, sh = summarize(ret)
        rc, rdd, rsh = summarize(ret[ret.index >= pd.Timestamp(RECENT, tz="UTC")])
        m30 = leveraged_30d(ret, 1)
        rows.append({"strategia": name, "annuo": cagr, "calo_max": dd, "sharpe": sh,
                     "annuo_3a": rc, "calo_max_3a": rdd, "sharpe_3a": rsh,
                     "30g_mediana": np.median(m30), "30g_x2": np.mean(m30 >= 2),
                     "30g_x10": np.mean(m30 >= 10), "30g_meno50": np.mean(m30 <= 0.5)})
    T = pd.DataFrame(rows).sort_values("sharpe", ascending=False)
    OUT.mkdir(parents=True, exist_ok=True)
    T.to_csv(OUT / "strategie.csv", index=False)
    pct = lambda c: (lambda v: f"{v:.1%}")
    fmt = {c: pct(c) for c in T.columns if c not in ("strategia", "sharpe", "sharpe_3a", "30g_mediana")}
    fmt.update({c: "{:.2f}".format for c in ("sharpe", "sharpe_3a", "30g_mediana")})
    pd.set_option("display.width", 250)
    print(f"Periodo {START} → {C.index[-1].date()}, {len(UNIVERSE)} crypto, costi {COST_BPS} bps per scambio\n")
    print(T.to_string(index=False, formatters=fmt))

    # leva sulle 5 migliori per Sharpe + buy&hold
    print("\nCon la leva (finestre di 30 giorni): probabilità di x10 e di perdere tutto")
    lev_rows = []
    for name in list(T.strategia[:5]) + ["Buy & hold BTC", "Momentum relativo top-1 (aggressivo)"]:
        for lev in (1, 3, 5, 10, 20):
            m = leveraged_30d(R[name], lev)
            lev_rows.append({"strategia": name, "leva": lev, "P(x10)": np.mean(m >= 10),
                             "P(x2)": np.mean(m >= 2), "P(azzerato)": np.mean(m == 0),
                             "mediana": np.median(m)})
    LT = pd.DataFrame(lev_rows).drop_duplicates(["strategia", "leva"])
    LT.to_csv(OUT / "leva_30g.csv", index=False)
    print(LT.to_string(index=False, formatters={"P(x10)": "{:.1%}".format, "P(x2)": "{:.1%}".format,
                                                 "P(azzerato)": "{:.1%}".format, "mediana": "{:.2f}".format}))

    best = max(np.max(leveraged_30d(R[n], 1)) for n in R)
    print(f"\nMiglior 30 giorni mai ottenuto da una qualsiasi strategia senza leva: x{best:.2f}")


if __name__ == "__main__":
    main()
