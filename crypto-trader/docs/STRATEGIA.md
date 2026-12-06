# Strategia, ricerca e piano

> Nessuna strategia garantisce guadagni. I risultati passati, specialmente in un backtest,
> sono un limite superiore ottimistico di quelli reali. Investi solo ciò che puoi perdere.

## 1. Cosa dice la ricerca (sintesi)

- **Il trend esiste anche nelle crypto.** Il *time-series momentum* (comprare ciò che sale,
  uscire da ciò che scende) è uno degli effetti più documentati su tutte le classi di attivi
  (Moskowitz, Ooi, Pedersen 2012; Hurst, Ooi, Pedersen "A Century of Evidence on Trend-Following").
  Sulle crypto il momentum è forte (Liu, Tsyvinski 2021, "Risks and Returns of Cryptocurrency").
- **Il valore del trend-following è soprattutto difensivo**: evita gran parte dei crolli
  (BTC -77%/-85%, ETH -94% nei bear market), in cambio di molti piccoli falsi segnali
  e dell'ingresso in ritardo nei rally.
- **I costi decidono tutto.** Su timeframe brevi commissioni, slippage e gas annullano il
  vantaggio: per questo il bot usa candele giornaliere e pochi trade l'anno.
- **L'overfitting è il nemico n°1.** Una strategia ottimizzata sul passato sembra sempre ottima.
  L'unico numero credibile è quello *out-of-sample* (walk-forward), poi il paper trading.
- **La gestione del rischio conta più dei segnali**: dimensione della posizione legata alla
  volatilità (ATR), stop sempre attivo, limite di drawdown complessivo.

## 2. Regole della strategia (default)

Mercati: BTC, ETH (ed eventualmente SOL) contro stablecoin. Solo acquisti (niente short, niente leva).

| Fase | Regola |
|---|---|
| Filtro di regime | prezzo > EMA lenta e EMA 50 > EMA lenta (in un bear market non si compra) |
| Entrata | chiusura sopra il massimo degli ultimi N giorni (breakout Donchian), esecuzione all'apertura successiva |
| Stop | iniziale e trailing a k × ATR(14) sotto il massimo raggiunto; non si abbassa mai |
| Uscita | stop toccato, oppure chiusura sotto il minimo degli ultimi M giorni o sotto l'EMA lenta |
| Dimensione | rischio per trade = 1–2% del capitale se scatta lo stop; max 50% del capitale su un asset |
| Freno d'emergenza | se il capitale scende del 25% dal massimo, niente nuove entrate |

## 3. Risultati su dati reali (Coinbase, giornaliero, costi DEX L2 inclusi)

**Walk-forward BTC+ETH, set 2020 → set 2026, rischio 2% per trade** (parametri scelti ogni
6 mesi sui 3 anni precedenti, misurati solo sui 6 mesi successivi):

| | Bot | Comprare e tenere |
|---|---|---|
| Rendimento totale | +46% | +643% |
| Rendimento annuo | +6,5% | ~+40% |
| Calo massimo | **-12%** | **-77%** |
| Trade / profit factor / % vincenti | 41 / 2,79 / 51% | — |

Backtest completo con diversi punti di partenza (rischio 2%):

| Inizio | Bot annuo | Bot calo max | Mercato annuo | Mercato calo max |
|---|---|---|---|---|
| gen 2018 (dopo la bolla) | +4,0% | -13,6% | +10,7% | -88% |
| nov 2021 (massimo di mercato) | 0,0% | -13,6% | -12,5% | -77% |

**Lettura onesta:** il bot fa ciò per cui è progettato (proteggere il capitale nei crolli),
ma rende molto meno del mercato nei periodi rialzisti, e dal 2021 il vantaggio dei breakout
si è ridotto. Non è ancora una strategia "vincente": è una base solida e sicura da migliorare.

### Candidato in studio: momentum con target di volatilità (`research/tsmom_prototype.py`)

Investe in proporzione a quanti orizzonti (20/60/120 giorni) sono positivi, scalando per
la volatilità. Più rendimento (+8,6% annuo da nov 2021 nella variante migliore, +36% da 2018)
ma cali fino al -47%: **troppo rischioso per lo stile prudente** e non ancora validato in
walk-forward (alcune varianti sono state scelte guardando i risultati: rischio overfitting).

## 4. Piano verso il wallet reale

1. **Backtest e walk-forward** — fatto (questa versione).
2. **Paper trading per almeno 3 mesi** (o almeno 10 segnali): `python -m trader.cli paper`
   ogni giorno dopo le 00:05 UTC, su una macchina che conserva la cartella `paper/`
   (il tuo PC o un piccolo server; questo container cloud viene cancellato).
   Si confrontano i trade reali simulati con quelli attesi dal backtest.
3. **Miglioramenti da testare** (sempre in walk-forward): combinare breakout e momentum,
   aggiungere SOL, ribilanciare il rischio per asset, filtro sui finanziamenti/volatilità.
4. **Wallet reale, solo dopo un paper trading coerente**, con capitale piccolo:
   - un **wallet dedicato** nuovo (mai la seed del MetaMask principale), con dentro solo il
     capitale del bot; la chiave in un file di ambiente fuori dal repository, mai su GitHub;
   - una **L2** (Arbitrum o Base): gas di centesimi invece di 5–30 $ su Ethereum;
   - swap Uniswap su pool liquidi (WETH/USDC 0,05%, cbBTC/USDC) con `amountOutMinimum`
     (protezione slippage) e RPC privato contro il front-running (MEV);
   - approvazioni token limitate all'importo, non illimitate;
   - modalità "solo proposta" all'inizio: il bot prepara lo swap e lo confermi tu;
   - limiti rigidi: importo massimo per swap, freno a -25%, stop di tutto in caso di errore.
5. **Fisco (Italia)**: le plusvalenze crypto sono tassate (dal 2026 al 33%) e ogni vendita
   verso stablecoin può essere un evento rilevante; il diario `journal.jsonl` aiuta la
   dichiarazione. Da verificare con un commercialista.
