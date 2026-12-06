# Laboratorio: 18 strategie professionali a confronto, e il limite dei "x10 in 30 giorni"

Script: `research/strategy_lab.py` · Tabelle complete: `research/results/`.
Dati reali Coinbase, giornaliero, **gen 2019 → dic 2026**, 25 crypto (BTC, ETH, SOL, XRP, ADA,
DOGE, AVAX, LINK, DOT, LTC, BCH, UNI, AAVE, ATOM, XLM, ETC, FIL, ALGO, NEAR, MATIC, SHIB, SUI,
PEPE, BONK, WIF) + indice Fear & Greed (alternative.me). Decisione alla chiusura, esecuzione
il giorno dopo, costi 20 bps per scambio, parametri "da manuale" (non ottimizzati).

## Risultati (ordinati per rendimento corretto per il rischio)

| Strategia | Annuo 2019-26 | Calo max | Annuo ultimi 3 anni | P(x2 in 30g) | P(x10 in 30g) |
|---|---|---|---|---|---|
| MACD 12/26/9 sul paniere | +44% | -44% | +17% | 0% | 0% |
| Momentum relativo top-3 (settimanale) | +75% | -68% | +15% | 2,0% | 0% |
| Turtle / Donchian 20-10 sul paniere | +43% | -41% | +20% | 0% | 0% |
| **Insegui i pump da notizie** (volume x3 e +10%, tieni 5g) | +45% | -47% | **+39%** | 0,5% | 0% |
| Momentum relativo top-1 (aggressivo) | +76% | **-92%** | +31% | 5,5% | 0% |
| Dual momentum BTC/ETH/cash | +44% | -66% | +12% | 0,2% | 0% |
| Trend BTC + uscita con euforia estrema | +29% | -38% | +18% | 0% | 0% |
| Time-series momentum (target volatilità) | +34% | -62% | +8% | 0,3% | 0% |
| *Buy & hold BTC (riferimento)* | +36% | -77% | +4% | 0,2% | 0% |
| *Buy & hold paniere* | +23% | -81% | -13% | 0,5% | 0% |
| Prezzo > SMA200 | +11% | -65% | +1% | 0% | 0% |
| Sentiment contrarian (Fear & Greed) | +7% | -73% | 0% | 0% | 0% |
| Golden cross 50/200 | +6% | -70% | -13% | 0% | 0% |
| RSI(2) Connors | +4% | -25% | +5% | 0% | 0% |
| Compra il crollo | +3% | -69% | -19% | 0% | 0% |
| Bande di Bollinger | -4% | -51% | -4% | 0% | 0% |
| Reversal settimanale | -30% | -98% | -28% | 0,7% | 0% |
| Breakout di volatilità Larry Williams | -14% | -92% | -26% | 0% | 0% |

**Miglior periodo di 30 giorni mai ottenuto da una qualsiasi strategia senza leva: x3,8.**

### Con la leva (sulle migliori strategie, finestre di 30 giorni)

| Leva | P(x10) | P(perdere tutto) |
|---|---|---|
| 3x | 0–0,7% | 0–1% |
| 5x | 0,4–3,4% | 0–12% |
| 10x | 1,6–3,7% | 7–53% |
| 20x | 0,4–4,5% | 34–74% |

Stime **ottimistiche**: ignorano le liquidazioni sui minimi intraday e i costi di finanziamento.

## Conclusioni

1. **x10 in 30 giorni non è raggiungibile in modo affidabile.** Nessuna delle 18 strategie l'ha
   mai fatto senza leva in 8 anni. Con la leva capita nel 2–4% dei casi, mentre si perde tutto
   molto più spesso. È una lotteria con il segno meno.
2. **Cosa funziona davvero:** seguire il trend e il momentum (MACD, Turtle, momentum relativo,
   pump da notizie) batte il buy & hold, con il 30–45% annuo storico. I cali restano però del 40–50%.
3. **Le notizie aiutano, nel modo giusto:** comprare *dopo* un'esplosione di volume e prezzo
   (la traccia che una notizia lascia sul mercato) è la strategia più forte degli ultimi 3 anni
   (+39% annuo) e regge su 27 varianti delle regole su 27, anche con costi tripli. Il sentiment
   usato al contrario (compra la paura) invece non ha funzionato.
4. **Cosa non funziona:** mean reversion (Bollinger, reversal), golden cross, comprare i crolli,
   breakout intraday.

## Limiti di questo test (da non dimenticare)

- **Bias di sopravvivenza:** le coin scelte sono quelle che esistono ancora oggi su Coinbase.
  Le centinaia di coin fallite non ci sono, quindi i risultati reali sarebbero peggiori.
- Il guadagno è concentrato: senza XLM la strategia dei pump scende da +45% a circa +33% annuo.
- Il passato non garantisce il futuro: dal 2021 quasi tutte le strategie rendono la metà di prima.
- Con 50 € il gas e le soglie minime pesano. Al massimo 1–2 posizioni alla volta su una L2.
- Un bot legge le notizie dopo i professionisti: può solo seguire la reazione del prezzo, non anticiparla.
