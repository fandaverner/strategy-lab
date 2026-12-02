"""Deterministický backtest engine.

Výnos se měří na každém baru:  r_t = pozice_t × ln(close_{t+1} / close_t)
Pozice: +1 long, -1 short, 0 flat. Signál z uzavřené svíčky t se tedy
obchoduje až od close t – žádný pohled do budoucnosti.

Náklady: každá změna pozice stojí |Δpozice| × (poplatek + slippage).
Flip z +1 na -1 = 2 jednotky nákladů (zavřít + otevřít).
Funding rate perpetuálů zatím NENÍ modelován.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict

import numpy as np

BARS_PER_YEAR = {"1m": 525_960, "5m": 105_192, "15m": 35_064, "30m": 17_532,
                 "1h": 8_766, "2h": 4_383, "4h": 2_191.5, "6h": 1_461,
                 "12h": 730.5, "1d": 365.25}


@dataclass
class Costs:
    fee: float = 0.00045       # 0.045 % za stranu (taker, Hyperliquid/Binance futures řádově)
    slippage: float = 0.0002   # 2 bps za stranu

    @property
    def per_unit(self) -> float:
        return self.fee + self.slippage


def bar_returns(close: np.ndarray, position: np.ndarray, costs: Costs) -> np.ndarray:
    """Čisté log-výnosy po barech (délka n; poslední bar = 0)."""
    logret = np.zeros_like(close, dtype=float)
    logret[:-1] = np.diff(np.log(close))
    gross = position * logret
    turnover = np.abs(np.diff(position, prepend=0.0))
    return gross - turnover * costs.per_unit


def profit_factor(r: np.ndarray) -> float:
    gain = r[r > 0].sum()
    loss = -r[r < 0].sum()
    if loss <= 0:
        return float("inf") if gain > 0 else 0.0
    return float(gain / loss)


def _trades(position: np.ndarray, r: np.ndarray) -> list[float]:
    """Výsledky jednotlivých uzavřených obchodů (součet log výnosů segmentu)."""
    out, start = [], None
    for i in range(len(position)):
        if start is None and position[i] != 0:
            start = i
        elif start is not None and position[i] != position[start]:
            out.append(float(r[start:i].sum()))
            start = i if position[i] != 0 else None
    return out


def metrics(close: np.ndarray, position: np.ndarray, costs: Costs, interval: str = "4h") -> dict:
    r = bar_returns(close, position, costs)
    equity = np.exp(np.cumsum(r))
    peak = np.maximum.accumulate(np.r_[1.0, equity])[1:]
    dd = equity / peak - 1
    bpy = BARS_PER_YEAR.get(interval, 2191.5)
    active = r[:-1]
    sd = active.std()
    trades = _trades(position, r)
    turnover = np.abs(np.diff(position, prepend=0.0))
    return {
        "total_return_pct": round(float((equity[-1] - 1) * 100), 2),
        "max_drawdown_pct": round(float(dd.min() * 100), 2),
        "profit_factor": round(profit_factor(r), 4),
        "sharpe": round(float(active.mean() / sd * np.sqrt(bpy)) if sd > 0 else 0.0, 3),
        "closed_trades": len(trades),
        "win_rate_pct": round(float(100 * np.mean([t > 0 for t in trades])), 1) if trades else 0.0,
        "fees_pct_of_capital": round(float(turnover.sum() * costs.per_unit * 100), 2),
        "bars": int(len(close)),
        "costs": asdict(costs),
    }


def equity_curve(close: np.ndarray, position: np.ndarray, costs: Costs) -> np.ndarray:
    return np.exp(np.cumsum(bar_returns(close, position, costs)))
