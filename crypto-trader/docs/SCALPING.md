# Scalping: test su dati reali da 1 e 5 minuti

Script: `research/scalping_lab.py` · Tabella completa: `research/results/scalping.csv`.
BTC, ETH, SOL su Coinbase: candele da 1 minuto (ott-dic 2026, ~88.000 per coin) e da 5 minuti
(dic 2025-dic 2026, ~105.000 per coin). 11 strategie classiche di scalping, sia solo long sia
long+short, decisione a chiusura candela ed esecuzione su quella dopo.

## Risultato

| | Migliore su 1 minuto | Migliore su 5 minuti |
|---|---|---|
| Strategia | Segui l'ultima candela (717 operazioni/giorno) | RSI 14 30/70 solo long (4 operazioni/giorno) |
| Guadagno medio per operazione, prima dei costi | 0,24 bp (0,0024%) | 0,85 bp (0,0085%) |
| Costo per lato che lo azzera | 0,12 bp | 0,42 bp |

Costi reali per lato: **2 bp** su un exchange al livello VIP con ordini limit, **5-10 bp** per un
utente normale, **30 bp o più** su un DEX con 50 € (commissione pool + slippage + gas).

**Con costi realistici tutte le 44 combinazioni testate perdono, e con 10 bp per lato quasi
tutte azzerano il capitale in pochi mesi.** Nessuna è positiva nemmeno con 2 bp per lato.

## Perché

- Il movimento tipico in 1-5 minuti vale pochi punti base, e la commissione se lo mangia
  più volte. Più operazioni si fanno, più velocemente si perde.
- Lo scalping che guadagna esiste, ma lo fanno market maker e fondi HFT: commissioni nulle o
  negative (rebate), server vicino all'exchange (latenza in microsecondi), lettura del book
  degli ordini. Un bot su un DEX da 50 € gioca contro di loro, e i bot MEV vedono i suoi swap
  prima che vengano eseguiti e ci guadagnano sopra (front-running).
- Gli ordini limit (costi più bassi) vengono eseguiti soprattutto quando il prezzo va contro
  (selezione avversa): il backtest su candele è persino ottimistico.

## Limiti del test

- Periodo ribassista (il mercato ha perso circa il 46-54%): pesa sulle strategie solo long.
- Non sono stati usati i dati del book degli ordini, che servirebbero per il market making.
  Senza accesso a costi da professionista, però, non cambierebbe la conclusione.
