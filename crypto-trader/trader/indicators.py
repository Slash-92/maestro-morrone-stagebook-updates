import pandas as pd


def ema(s: pd.Series, n: int) -> pd.Series:
    return s.ewm(span=n, adjust=False, min_periods=n).mean()


def atr(df: pd.DataFrame, n: int) -> pd.Series:
    prev_close = df["close"].shift(1)
    tr = pd.concat(
        [df["high"] - df["low"], (df["high"] - prev_close).abs(), (df["low"] - prev_close).abs()],
        axis=1,
    ).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()  # media di Wilder


def add_indicators(df: pd.DataFrame, p) -> pd.DataFrame:
    """Aggiunge gli indicatori. Le soglie Donchian usano solo barre PASSATE (shift 1)."""
    out = df.copy()
    out["ema_fast"] = ema(out["close"], p.ema_fast)
    out["ema_slow"] = ema(out["close"], p.ema_slow)
    out["atr"] = atr(out, p.atr_n)
    out["don_high"] = out["high"].rolling(p.entry_n).max().shift(1)
    out["don_low"] = out["low"].rolling(p.exit_n).min().shift(1)
    return out
