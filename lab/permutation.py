"""Barové permutace OHLC (postup T. Masterse).

Z cenové řady se udělá náhodná cesta se stejným začátkem, stejným koncem
a stejným rozdělením výnosů, ale s rozbitým pořadím – tedy bez skutečných vzorců.
Mezery (open vůči předchozímu close) a vnitro-barové pohyby (high/low/close
vůči open) se míchají ZVLÁŠŤ, jak doporučuje článek.

start_index > 0: bary před tímto indexem zůstanou nedotčené
(používá se pro walk-forward permutační test).
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def permute_bars(df: pd.DataFrame, rng: np.random.Generator, start_index: int = 0) -> pd.DataFrame:
    lo_ = np.log(df[["open", "high", "low", "close"]].to_numpy())
    o, h, l, c = lo_.T
    n = len(c)
    s = max(start_index, 1)
    gap = o[s:] - c[s - 1:-1]          # open_t - close_{t-1}
    rh, rl, rc = h[s:] - o[s:], l[s:] - o[s:], c[s:] - o[s:]

    p_intra = rng.permutation(n - s)
    p_gap = rng.permutation(n - s)
    rh, rl, rc = rh[p_intra], rl[p_intra], rc[p_intra]
    gap = gap[p_gap]

    no, nh, nl, nc = o.copy(), h.copy(), l.copy(), c.copy()
    nc[s:] = c[s - 1] + np.cumsum(gap + rc)
    no[s:] = nc[s:] - rc
    nh[s:] = no[s:] + rh
    nl[s:] = no[s:] + rl

    out = df.copy()
    out["open"], out["high"], out["low"], out["close"] = np.exp(no), np.exp(nh), np.exp(nl), np.exp(nc)
    return out
