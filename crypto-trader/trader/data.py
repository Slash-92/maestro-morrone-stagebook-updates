"""Dati OHLCV: download da API pubblica Coinbase (nessuna chiave), cache CSV, dati sintetici per i test."""
from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
COINBASE = "https://api.exchange.coinbase.com/products/{product}/candles"
GRANULARITY = {"1d": 86400, "6h": 21600, "1h": 3600, "15m": 900, "5m": 300, "1m": 60}


def csv_path(symbol: str, tf: str) -> Path:
    return DATA_DIR / f"{symbol.replace('/', '-')}_{tf}.csv"


def fetch_coinbase(symbol: str, tf: str = "1d", start: str = "2017-01-01") -> pd.DataFrame:
    """Scarica tutte le candele da `start` a oggi (max 300 per richiesta)."""
    import requests

    gran = GRANULARITY[tf]
    product = symbol.replace("/", "-")
    t0 = datetime.fromisoformat(start).replace(tzinfo=timezone.utc)
    now = datetime.now(timezone.utc)
    rows = []
    while t0 < now:
        t1 = min(t0 + timedelta(seconds=gran * 299), now)
        r = requests.get(
            COINBASE.format(product=product),
            params={"granularity": gran, "start": t0.isoformat(), "end": t1.isoformat()},
            headers={"User-Agent": "trend-trader-research"},
            timeout=30,
        )
        r.raise_for_status()
        rows.extend(r.json())
        t0 = t1
        time.sleep(0.35)  # rispetta il rate limit pubblico
    if not rows:
        raise RuntimeError(f"Nessun dato per {symbol}")
    df = pd.DataFrame(rows, columns=["time", "low", "high", "open", "close", "volume"])
    df["date"] = pd.to_datetime(df["time"], unit="s", utc=True)
    df = df.drop(columns="time").drop_duplicates("date").sort_values("date").set_index("date")
    return df[["open", "high", "low", "close", "volume"]].astype(float)


def load(symbol: str, tf: str = "1d", refresh: bool = False, start: str = "2017-01-01") -> pd.DataFrame:
    path = csv_path(symbol, tf)
    if path.exists() and not refresh:
        df = pd.read_csv(path, index_col="date", parse_dates=["date"])
    else:
        df = fetch_coinbase(symbol, tf, start)
        DATA_DIR.mkdir(exist_ok=True)
        df.to_csv(path)
    # scarta la candela in corso, che non è ancora chiusa
    now = pd.Timestamp.now(tz="UTC")
    return df[df.index + pd.Timedelta(seconds=GRANULARITY[tf]) <= now]


def synthetic(n: int = 1500, seed: int = 0, start_price: float = 100.0) -> pd.DataFrame:
    """Serie con regimi di trend rialzista/ribassista/laterale, per testare il motore."""
    rng = np.random.default_rng(seed)
    drift_by_regime = [0.004, -0.003, 0.0]
    regime, rets = 2, []
    for _ in range(n):
        if rng.random() < 0.01:
            regime = rng.integers(0, 3)
        rets.append(drift_by_regime[regime] + rng.normal(0, 0.03))
    close = start_price * np.exp(np.cumsum(rets))
    open_ = np.concatenate([[start_price], close[:-1]]) * np.exp(rng.normal(0, 0.003, n))
    spread = np.abs(rng.normal(0, 0.015, n))
    high = np.maximum(open_, close) * (1 + spread)
    low = np.minimum(open_, close) * (1 - spread)
    idx = pd.date_range("2018-01-01", periods=n, freq="D", tz="UTC", name="date")
    return pd.DataFrame({"open": open_, "high": high, "low": low, "close": close, "volume": 1.0}, index=idx)
