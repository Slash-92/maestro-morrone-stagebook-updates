"""Regole della strategia, separate dal motore così backtest e paper usano lo stesso codice."""
import math


def regime_ok(row) -> bool:
    return row.close > row.ema_slow and row.ema_fast > row.ema_slow


def entry_signal(row) -> bool:
    if any(math.isnan(x) for x in (row.ema_fast, row.ema_slow, row.atr, row.don_high)):
        return False
    return regime_ok(row) and row.close > row.don_high


def exit_signal(row) -> bool:
    """Uscita a chiusura: rottura del minimo Donchian o perdita del trend di fondo."""
    if math.isnan(row.don_low):
        return False
    return row.close < row.don_low or row.close < row.ema_slow


def initial_stop(price: float, atr_value: float, p) -> float:
    return price - p.atr_mult * atr_value


def trail_stop(current_stop: float, highest_close: float, atr_value: float, p) -> float:
    return max(current_stop, highest_close - p.atr_mult * atr_value)


def position_size_usd(equity: float, price: float, atr_value: float, p) -> float:
    """Dimensiona in modo che, se scatta lo stop, la perdita sia ~risk_per_trade del capitale."""
    stop_dist = p.atr_mult * atr_value
    if stop_dist <= 0:
        return 0.0
    units = equity * p.risk_per_trade / stop_dist
    return min(units * price, equity * p.max_alloc)
