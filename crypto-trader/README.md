# Crypto trader trend-following

Bot di trading crypto **prudente**, long-only, pensato per operare in futuro da un wallet
on-chain (MetaMask) tramite swap su DEX. Oggi fa **solo backtest e paper trading**:
non tocca fondi reali e non conosce nessuna chiave privata.

Strategia, ricerca, risultati e piano di sviluppo: [docs/STRATEGIA.md](docs/STRATEGIA.md).

## Comandi

Da questa cartella (Python 3.11+, `pip install pandas numpy requests pytest`):

```bash
python -m trader.cli download    --assets BTC-USD ETH-USD     # storico giornaliero (API pubblica Coinbase)
python -m trader.cli backtest    --assets BTC-USD ETH-USD     # test su tutta la storia
python -m trader.cli walkforward --assets BTC-USD ETH-USD     # test out-of-sample (quello che conta)
python -m trader.cli paper       --assets BTC-USD ETH-USD     # paper trading, 1 volta al giorno dopo le 00:05 UTC
python -m trader.cli demo                                     # tutto su dati sintetici, senza rete
python -m pytest -q
```

Parametri modificabili: `--entry-n --exit-n --atr-mult --ema-slow --risk-per-trade`
e i costi `--fee-bps --slippage-bps --gas` (default: pool Uniswap 0,05% su una L2).

## Struttura

| File | Ruolo |
|---|---|
| `trader/strategy.py` | Regole: entrata, uscita, stop, dimensione della posizione |
| `trader/backtest.py` | `Engine` a barre (usato sia dal backtest sia dal paper) e metriche |
| `trader/walkforward.py` | Ottimizzazione su finestre passate, verifica su quelle future |
| `trader/paper.py` | Paper trading incrementale con stato in `paper/state.json` e diario `paper/journal.jsonl` |
| `research/` | Prototipi esplorativi (momentum con target di volatilità, analisi del rischio) |
