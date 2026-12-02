"""Registr strategií.

Každá strategie má:
  - signals(df, **params) -> pole pozic (+1 / -1 / 0), délka = počet barů
  - grid: mřížka parametrů pro sweep (právě 2 parametry -> heatmapa)
  - edge: jednou větou, v čem je výhoda a kdo na druhé straně prodělává

Rychlá cesta pro optimalizaci: `precompute(df)` + `fast_signals(cache, **params)`,
aby se při 1000 permutacích nepočítalo totéž dokola.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def ema(x: np.ndarray, span: int) -> np.ndarray:
    return pd.Series(x).ewm(span=span, adjust=False).mean().to_numpy()


# ---------------------------------------------------------------- EMA crossover
def ema_cross_signals(df: pd.DataFrame, fast: int, slow: int) -> np.ndarray:
    c = df["close"].to_numpy()
    return _ema_cross_from(ema(c, fast), ema(c, slow), slow)


def _ema_cross_from(f: np.ndarray, s: np.ndarray, warmup: int) -> np.ndarray:
    pos = np.where(f > s, 1.0, -1.0)
    pos[:warmup] = 0.0
    return pos


def ema_cross_precompute(df: pd.DataFrame, grid: dict) -> dict:
    c = df["close"].to_numpy()
    lengths = sorted(set(grid["fast"]) | set(grid["slow"]))
    return {L: ema(c, L) for L in lengths}


def ema_cross_fast(cache: dict, fast: int, slow: int) -> np.ndarray:
    return _ema_cross_from(cache[fast], cache[slow], slow)


# ---------------------------------------------------------------- Donchian breakout
def _donchian_from(c: np.ndarray, hi: np.ndarray, lo: np.ndarray, warmup: int) -> np.ndarray:
    sig = np.where(c > hi, 1.0, np.where(c < lo, -1.0, np.nan))
    pos = pd.Series(sig).ffill().fillna(0.0).to_numpy().copy()
    pos[:warmup] = 0.0
    return pos


def donchian_signals(df: pd.DataFrame, upper: int, lower: int) -> np.ndarray:
    """Long při průrazu `upper`-barového maxima, short při průrazu `lower`-barového minima.
    Pozice drží, dokud nepřijde opačný průraz."""
    c = df["close"].to_numpy()
    hi = pd.Series(df["high"].to_numpy()).rolling(upper).max().shift(1).to_numpy()
    lo = pd.Series(df["low"].to_numpy()).rolling(lower).min().shift(1).to_numpy()
    return _donchian_from(c, hi, lo, max(upper, lower))


def donchian_precompute(df: pd.DataFrame, grid: dict) -> dict:
    h = pd.Series(df["high"].to_numpy())
    l = pd.Series(df["low"].to_numpy())
    return {"c": df["close"].to_numpy(),
            "hi": {L: h.rolling(L).max().shift(1).to_numpy() for L in grid["upper"]},
            "lo": {L: l.rolling(L).min().shift(1).to_numpy() for L in grid["lower"]}}


def donchian_fast(cache: dict, upper: int, lower: int) -> np.ndarray:
    return _donchian_from(cache["c"], cache["hi"][upper], cache["lo"][lower], max(upper, lower))


STRATEGIES = {
    "ema_cross": {
        "signals": ema_cross_signals,
        "precompute": ema_cross_precompute,
        "fast_signals": ema_cross_fast,
        "grid": {"fast": list(range(5, 55, 5)), "slow": list(range(30, 210, 10))},
        "constraint": lambda p: p["fast"] < p["slow"],
        "edge": "Trend-following: pomalé přelévání kapitálu vytváří trendy; prodělávají ti, "
                "kdo chytají vrcholy a dna proti trendu.",
    },
    "donchian": {
        "signals": donchian_signals,
        "precompute": donchian_precompute,
        "fast_signals": donchian_fast,
        "grid": {"upper": list(range(10, 130, 10)), "lower": list(range(10, 130, 10))},
        "constraint": lambda p: True,
        "edge": "Průraz rozsahu: stop-lossy a likvidace nad/pod rozsahem zesilují pohyb; "
                "prodělávají shortaři/longaři s příliš těsnými stopy.",
    },
}


def get(name: str) -> dict:
    if name not in STRATEGIES:
        raise KeyError(f"Neznámá strategie '{name}'. Dostupné: {list(STRATEGIES)}")
    return STRATEGIES[name]


def describe() -> list[dict]:
    return [{"name": k, "params": list(v["grid"]), "grid": v["grid"], "edge": v["edge"]}
            for k, v in STRATEGIES.items()]
