"""Parametri della strategia e dei costi. Tutti modificabili da riga di comando."""
from dataclasses import dataclass, asdict, field


@dataclass
class StrategyParams:
    entry_n: int = 20          # breakout: chiusura sopra il massimo degli ultimi N giorni
    exit_n: int = 10           # uscita: chiusura sotto il minimo degli ultimi N giorni
    ema_fast: int = 50         # filtro di regime: EMA veloce...
    ema_slow: int = 200        # ...sopra EMA lenta e prezzo sopra EMA lenta
    atr_n: int = 14
    atr_mult: float = 3.0      # stop iniziale e trailing = N x ATR
    risk_per_trade: float = 0.01   # rischio max 1% del capitale per operazione
    max_alloc: float = 0.5     # max 50% del capitale su un singolo asset

    def to_dict(self):
        return asdict(self)


@dataclass
class CostModel:
    """Costi realistici di uno swap su DEX (es. Uniswap su una L2)."""
    fee_bps: float = 5.0       # pool 0.05% WETH/USDC; usare 30 per pool 0.3%
    slippage_bps: float = 10.0
    gas_usd: float = 0.5       # costo gas per swap su L2 (su Ethereum L1 anche 5-30 $)

    def to_dict(self):
        return asdict(self)


@dataclass
class RiskLimits:
    max_drawdown_halt: float = 0.25   # sopra -25% dal picco: stop a nuove entrate
    min_trade_usd: float = 20.0       # sotto questa cifra il gas mangia il trade

    def to_dict(self):
        return asdict(self)


@dataclass
class Settings:
    strategy: StrategyParams = field(default_factory=StrategyParams)
    costs: CostModel = field(default_factory=CostModel)
    risk: RiskLimits = field(default_factory=RiskLimits)
