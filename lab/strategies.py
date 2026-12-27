"""Registr strategií.

Každá strategie má:
  - signals(df, **params) -> pole pozic (+1 / -1 / 0), délka = počet barů
  - grid: mřížka parametrů pro sweep (právě 2 parametry -> heatmapa)
  - edge: jednou větou, v čem je výhoda a kdo na druhé straně prodělává
  - active (volitelné, výchozí True): False = vyřazená, noční běh ji přeskočí
  - added: datum přidání (kvůli deníku výzkumu)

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



# ---------------------------------------------------------------- Trend s filtrem volatility
VOL_WINDOW = 30         # barů pro realizovanou volatilitu (~5 dní na 4h)
VOL_RANK_WINDOW = 2190  # barů pro percentil (~1 rok na 4h)


def _vol_rank(c: np.ndarray) -> np.ndarray:
    lr = pd.Series(np.diff(np.log(c), prepend=np.nan))
    vol = lr.rolling(VOL_WINDOW).std()
    return vol.rolling(VOL_RANK_WINDOW, min_periods=500).rank(pct=True).to_numpy()


def _trend_vol_from(c, e, rank, q, warmup):
    pos = np.where(c > e, 1.0, -1.0)
    pos = np.where(rank <= q, pos, 0.0)
    pos[np.isnan(rank)] = 0.0
    pos[:warmup] = 0.0
    return pos


def trend_vol_signals(df: pd.DataFrame, lookback: int, vol_q: float) -> np.ndarray:
    """Long nad EMA(lookback), short pod ní – ale jen když je volatilita v klidném
    pásmu (percentil za poslední rok <= vol_q). Jinak flat."""
    c = df["close"].to_numpy()
    return _trend_vol_from(c, ema(c, lookback), _vol_rank(c), vol_q, lookback)


def trend_vol_precompute(df, grid):
    c = df["close"].to_numpy()
    return {"c": c, "rank": _vol_rank(c), "ema": {L: ema(c, L) for L in grid["lookback"]}}


def trend_vol_fast(cache, lookback, vol_q):
    return _trend_vol_from(cache["c"], cache["ema"][lookback], cache["rank"], vol_q, lookback)


# ---------------------------------------------------------------- Návrat po likvidační kaskádě
MOVE_BARS = 6       # pohyb za 6 barů (= 1 den na 4h)
Z_WINDOW = 500      # normalizace pohybu směrodatnou odchylkou za ~3 měsíce


def _move_z(c: np.ndarray) -> np.ndarray:
    lc = pd.Series(np.log(c))
    move = lc - lc.shift(MOVE_BARS)
    return (move / move.rolling(Z_WINDOW, min_periods=200).std()).to_numpy()


def _reversion_from(z, k, hold):
    long_e = pd.Series((z < -k).astype(float))
    short_e = pd.Series((z > k).astype(float))
    lg = long_e.rolling(hold, min_periods=1).max().to_numpy()
    sh = short_e.rolling(hold, min_periods=1).max().to_numpy()
    return lg - sh  # při současném signálu oběma směry = 0


def liq_reversion_signals(df: pd.DataFrame, k: float, hold: int) -> np.ndarray:
    """Po extrémním denním propadu (z-skóre < -k) long na `hold` barů,
    po extrémním vzestupu (z > k) short na `hold` barů."""
    return _reversion_from(_move_z(df["close"].to_numpy()), k, hold)


def liq_reversion_precompute(df, grid):
    return {"z": _move_z(df["close"].to_numpy())}


def liq_reversion_fast(cache, k, hold):
    return _reversion_from(cache["z"], k, hold)


# ---------------------------------------------------------------- Contrarian na funding
FUND_Z_WINDOW = 1095  # ~6 měsíců na 4h


def _need_funding(df):
    if "funding_last" not in df.columns:
        raise ValueError("Strategie funding_contrarian potřebuje funding data "
                         "(market='futures' a stažené update_funding).")
    return df["funding_last"].to_numpy()


def _funding_z(f: np.ndarray, window: int) -> np.ndarray:
    s = pd.Series(f).rolling(window, min_periods=1).mean()
    mu = s.rolling(FUND_Z_WINDOW, min_periods=300).mean()
    sd = s.rolling(FUND_Z_WINDOW, min_periods=300).std()
    return ((s - mu) / sd).to_numpy()


def _fund_from(z, k):
    pos = np.where(z > k, -1.0, np.where(z < -k, 1.0, 0.0))
    pos[np.isnan(z)] = 0.0
    return pos


def funding_contrarian_signals(df: pd.DataFrame, window: int, k: float) -> np.ndarray:
    """Průměrný funding za `window` barů je extrémně vysoko (z > k) -> short,
    extrémně nízko (z < -k) -> long, jinak flat."""
    return _fund_from(_funding_z(_need_funding(df), window), k)


def funding_contrarian_precompute(df, grid):
    f = _need_funding(df)
    return {L: _funding_z(f, L) for L in grid["window"]}


def funding_contrarian_fast(cache, window, k):
    return _fund_from(cache[window], k)


# ---------------------------------------------------------------- Trend jen když není přeplněný
UNCROWDED_FUND_WIN = 18  # průměr fundingu za 3 dny (18 barů na 4h)


def _momentum_sign(c: np.ndarray, lookback: int) -> np.ndarray:
    lc = pd.Series(np.log(c))
    return np.sign((lc - lc.shift(lookback)).to_numpy())


def _uncrowded_from(m, z, k, warmup):
    pos = np.where((m > 0) & (z < k), 1.0, np.where((m < 0) & (z > -k), -1.0, 0.0))
    pos[np.isnan(m) | np.isnan(z)] = 0.0
    pos[:warmup] = 0.0
    return pos


def trend_uncrowded_signals(df: pd.DataFrame, lookback: int, k: float) -> np.ndarray:
    """Momentum za `lookback` barů, ale long jen když z-skóre 3denního fundingu < k
    (longy nejsou přeplněné) a short jen když z > -k. Jinak flat."""
    c = df["close"].to_numpy()
    z = _funding_z(_need_funding(df), UNCROWDED_FUND_WIN)
    return _uncrowded_from(_momentum_sign(c, lookback), z, k, lookback)


def trend_uncrowded_precompute(df, grid):
    c = df["close"].to_numpy()
    return {"z": _funding_z(_need_funding(df), UNCROWDED_FUND_WIN),
            "m": {L: _momentum_sign(c, L) for L in grid["lookback"]}}


def trend_uncrowded_fast(cache, lookback, k):
    return _uncrowded_from(cache["m"][lookback], cache["z"], k, lookback)


# ---------------------------------------------------------------- Pohlcený průraz (sweep + návrat)
SWEEP_LOOKBACK = 30   # viditelné minimum/maximum za 5 dní
VOLZ_WINDOW = 180     # normalizace objemu za ~30 dní


def _sweep_features(df: pd.DataFrame) -> dict:
    c = df["close"].to_numpy()
    lo_prev = pd.Series(df["low"].to_numpy()).rolling(SWEEP_LOOKBACK).min().shift(1).to_numpy()
    hi_prev = pd.Series(df["high"].to_numpy()).rolling(SWEEP_LOOKBACK).max().shift(1).to_numpy()
    lv = pd.Series(np.log1p(df["volume"].to_numpy().astype(float)))
    mu = lv.rolling(VOLZ_WINDOW, min_periods=VOLZ_WINDOW).mean()
    sd = lv.rolling(VOLZ_WINDOW, min_periods=VOLZ_WINDOW).std()
    vz = ((lv - mu) / sd.replace(0.0, np.nan)).to_numpy()
    with np.errstate(invalid="ignore"):
        bull = (df["low"].to_numpy() < lo_prev) & (c > lo_prev)   # pod minimum a zpět nad
        bear = (df["high"].to_numpy() > hi_prev) & (c < hi_prev)  # nad maximum a zpět pod
    return {"bull": bull, "bear": bear, "vz": vz}


def _sweep_from(f, k, hold):
    with np.errstate(invalid="ignore"):
        loud = f["vz"] > k   # NaN -> False
    long_e = pd.Series((f["bull"] & loud).astype(float))
    short_e = pd.Series((f["bear"] & loud).astype(float))
    lg = long_e.rolling(hold, min_periods=1).max().to_numpy()
    sh = short_e.rolling(hold, min_periods=1).max().to_numpy()
    return lg - sh


def sweep_absorption_signals(df: pd.DataFrame, k: float, hold: int) -> np.ndarray:
    """Bar prorazí 30barové minimum, ale zavře zpět nad ním při objemu se z-skóre > k
    -> long na `hold` barů (zrcadlově short nad maximem)."""
    return _sweep_from(_sweep_features(df), k, hold)


def sweep_absorption_precompute(df, grid):
    return _sweep_features(df)


def sweep_absorption_fast(cache, k, hold):
    return _sweep_from(cache, k, hold)


# ---------------------------------------------------------------- Návrat ve vysoké volatilitě
def _vol_reversion_from(c, e, rank, q, warmup):
    with np.errstate(invalid="ignore"):
        pos = np.where(c > e, -1.0, np.where(c < e, 1.0, 0.0))
        pos = np.where(rank > q, pos, 0.0)   # NaN -> False -> flat
    pos[:warmup] = 0.0
    return pos


def vol_reversion_signals(df: pd.DataFrame, lookback: int, vol_q: float) -> np.ndarray:
    """Doplněk trend_vol: jen když je volatilita vysoko (percentil za rok > vol_q),
    obchod PROTI odchylce od EMA(lookback) – nad EMA short, pod EMA long. Jinak flat."""
    c = df["close"].to_numpy()
    return _vol_reversion_from(c, ema(c, lookback), _vol_rank(c), vol_q, lookback)


def vol_reversion_precompute(df, grid):
    c = df["close"].to_numpy()
    return {"c": c, "rank": _vol_rank(c), "ema": {L: ema(c, L) for L in grid["lookback"]}}


def vol_reversion_fast(cache, lookback, vol_q):
    return _vol_reversion_from(cache["c"], cache["ema"][lookback], cache["rank"], vol_q, lookback)


# ---------------------------------------------------------------- Pondělní oprava víkendového pohybu
WEEKEND_HOURS = 48        # So 00:00 -> Po 00:00 UTC
WEEKEND_Z_WINDOW = 540    # normalizace 2denních pohybů za ~90 dní (na 4h)


def _weekend_features(df: pd.DataFrame) -> dict:
    t = pd.to_datetime(df["time"], utc=True)
    bar = (t.diff().median() if len(t) > 1 else pd.Timedelta(hours=4))
    n = max(int(round(pd.Timedelta(hours=WEEKEND_HOURS) / bar)), 1)
    close_time = t + bar                                  # bar t se zavírá v čase time_t + délka baru
    monday_open = ((close_time.dt.dayofweek == 0) & (close_time.dt.hour == 0)
                   & (close_time.dt.minute == 0)).to_numpy()
    lc = pd.Series(np.log(df["close"].to_numpy()))
    move = lc - lc.shift(n)                               # pohyb za posledních 48 h do close t
    sd = move.rolling(WEEKEND_Z_WINDOW, min_periods=WEEKEND_Z_WINDOW // 2).std()
    z = (move / sd.replace(0.0, np.nan)).to_numpy()
    return {"z": np.where(monday_open, z, np.nan)}


def _weekend_from(f, k, hold):
    with np.errstate(invalid="ignore"):
        long_e = pd.Series((f["z"] < -k).astype(float))   # víkendový propad -> long
        short_e = pd.Series((f["z"] > k).astype(float))   # víkendový růst -> short
    lg = long_e.rolling(hold, min_periods=1).max().to_numpy()
    sh = short_e.rolling(hold, min_periods=1).max().to_numpy()
    return lg - sh


def weekend_reversal_signals(df: pd.DataFrame, k: float, hold: int) -> np.ndarray:
    """Při close posledního nedělního baru (Po 00:00 UTC) změř víkendový pohyb
    (So 00:00 -> Po 00:00) v násobcích obvyklé 2denní volatility. Je-li |z| > k,
    obchoduj proti němu na `hold` barů."""
    return _weekend_from(_weekend_features(df), k, hold)


def weekend_reversal_precompute(df, grid):
    return _weekend_features(df)


def weekend_reversal_fast(cache, k, hold):
    return _weekend_from(cache, k, hold)


# ---------------------------------------------------------------- Přelom měsíce (pravidelné přítoky)
def _bar_length(t: pd.Series) -> pd.Timedelta:
    return t.diff().median() if len(t) > 1 else pd.Timedelta(hours=4)


def _month_turn_features(df: pd.DataFrame) -> dict:
    """Pro každý bar: kolik hodin od close baru do začátku příštího měsíce (until)
    a kolik hodin uplynulo od začátku aktuálního měsíce (since). Jen z kalendáře."""
    t = pd.to_datetime(df["time"], utc=True)
    ct = t + _bar_length(t)                     # pozice z baru t se drží od close t
    y, m = ct.dt.year.to_numpy(), ct.dt.month.to_numpy()
    m_prev = pd.to_datetime(pd.DataFrame({"year": y, "month": m, "day": 1}), utc=True)
    ny, nm = np.where(m == 12, y + 1, y), np.where(m == 12, 1, m + 1)
    m_next = pd.to_datetime(pd.DataFrame({"year": ny, "month": nm, "day": 1}), utc=True)
    hour = pd.Timedelta(hours=1)
    since = ((ct.reset_index(drop=True) - m_prev) / hour).to_numpy(dtype=float)
    until = ((m_next - ct.reset_index(drop=True)) / hour).to_numpy(dtype=float)
    return {"since": since, "until": until}


def _month_turn_from(f, pre_days, hold_days):
    pre, hold = 24.0 * pre_days, 24.0 * hold_days
    # okno [M - pre, M - pre + hold) kolem začátku měsíce M (předchozího i příštího)
    rel_next = pre - f["until"]
    rel_prev = pre + f["since"]
    inside = ((rel_next >= 0) & (rel_next < hold)) | ((rel_prev >= 0) & (rel_prev < hold))
    return np.where(inside, 1.0, 0.0)


def month_turn_signals(df: pd.DataFrame, pre_days: float, hold_days: float) -> np.ndarray:
    """Long od `pre_days` dní před začátkem měsíce (UTC) na `hold_days` dní, jinak flat."""
    return _month_turn_from(_month_turn_features(df), pre_days, hold_days)


def month_turn_precompute(df, grid):
    return _month_turn_features(df)


def month_turn_fast(cache, pre_days, hold_days):
    return _month_turn_from(cache, pre_days, hold_days)


# ---------------------------------------------------------------- Pozornost po objemovém šoku
ATTN_DAY_BARS = 6        # objem sečtený za 1 den (6 barů na 4h)
ATTN_Z_WINDOW = 540      # normalizace za ~90 dní


def _attention_z(df: pd.DataFrame) -> np.ndarray:
    v = pd.Series(df["volume"].to_numpy().astype(float))
    lv = np.log1p(v.rolling(ATTN_DAY_BARS).sum())
    mu = lv.rolling(ATTN_Z_WINDOW, min_periods=ATTN_Z_WINDOW).mean()
    sd = lv.rolling(ATTN_Z_WINDOW, min_periods=ATTN_Z_WINDOW).std()
    return ((lv - mu) / sd.replace(0.0, np.nan)).to_numpy()


def _attention_from(z, k, hold):
    with np.errstate(invalid="ignore"):
        entry = pd.Series((z > k).astype(float))   # NaN -> False
    return entry.rolling(hold, min_periods=1).max().to_numpy()


def volume_attention_signals(df: pd.DataFrame, k: float, hold: int) -> np.ndarray:
    """Denní objem (posledních 6 barů) má z-skóre vůči 90 dnům > k -> long na `hold` barů,
    bez ohledu na směr pohybu (high-volume return premium). Jinak flat."""
    return _attention_from(_attention_z(df), k, hold)


def volume_attention_precompute(df, grid):
    return {"z": _attention_z(df)}


def volume_attention_fast(cache, k, hold):
    return _attention_from(cache["z"], k, hold)


# ---------------------------------------------------------------- Návrat po výplatě fundingu
SETTLE_Z_WINDOW = 1095   # normalizace funding sazby za ~6 měsíců (na 4h)
SETTLE_EVERY_H = 8       # výplaty fundingu v 00, 08, 16 UTC


def _settlement_features(df: pd.DataFrame) -> dict:
    """settle[t]: close baru t padne na výplatu fundingu Binance USDT-M (00, 08, 16 UTC).
    Podle kalendáře, ne podle funding_paid: časy událostí v archivu mají často ms posun
    (00:00:00.001), takže funding_paid by výplatu přiřadil o bar později.
    z[t]: z-skóre poslední známé sazby (funding_last) vůči ~6 měsícům."""
    f = _need_funding(df)
    t = pd.to_datetime(df["time"], utc=True)
    ct = t + _bar_length(t)
    settle = ((ct.dt.hour % SETTLE_EVERY_H == 0) & (ct.dt.minute == 0)).to_numpy()
    s = pd.Series(f)
    mu = s.rolling(SETTLE_Z_WINDOW, min_periods=300).mean()
    sd = s.rolling(SETTLE_Z_WINDOW, min_periods=300).std()
    z = ((s - mu) / sd.replace(0.0, np.nan)).to_numpy()
    return {"settle": settle, "z": z}


def _settlement_from(f, k, hold):
    with np.errstate(invalid="ignore"):
        long_e = pd.Series((f["settle"] & (f["z"] > k)).astype(float))    # přeplnění longové se vracejí
        short_e = pd.Series((f["settle"] & (f["z"] < -k)).astype(float))  # přeplnění shortaři se vracejí
    lg = long_e.rolling(hold, min_periods=1).max().to_numpy()
    sh = short_e.rolling(hold, min_periods=1).max().to_numpy()
    return lg - sh


def funding_settlement_signals(df: pd.DataFrame, k: float, hold: int) -> np.ndarray:
    """Hned po výplatě fundingu (close baru, ve kterém proběhla): je-li sazba extrémně kladná
    (z > k), long na `hold` barů – placení longové, kteří před výplatou zavřeli, se vracejí;
    při z < -k zrcadlově short. Jinak flat. Vstup přesně při výplatě = tuto výplatu neplatíme."""
    return _settlement_from(_settlement_features(df), k, hold)


def funding_settlement_precompute(df, grid):
    return _settlement_features(df)


def funding_settlement_fast(cache, k, hold):
    return _settlement_from(cache, k, hold)


# ---------------------------------------------------------------- Návrat po objemovém pohybu (CGW)
def _volume_reversal_features(df: pd.DataFrame) -> dict:
    lc = pd.Series(np.log(df["close"].to_numpy()))
    move = (lc - lc.shift(ATTN_DAY_BARS)).to_numpy()     # denní pohyb do close t
    return {"vz": _attention_z(df), "move": move}       # denní objem, z-skóre vůči 90 dnům


def _volume_reversal_from(f, k, hold):
    with np.errstate(invalid="ignore"):
        loud = f["vz"] > k                               # NaN -> False
        long_e = pd.Series((loud & (f["move"] < 0)).astype(float))
        short_e = pd.Series((loud & (f["move"] > 0)).astype(float))
    lg = long_e.rolling(hold, min_periods=1).max().to_numpy()
    sh = short_e.rolling(hold, min_periods=1).max().to_numpy()
    return lg - sh


def volume_reversal_signals(df: pd.DataFrame, k: float, hold: int) -> np.ndarray:
    """Denní objem (6 barů) má z-skóre vůči 90 dnům > k -> obchod PROTI dennímu pohybu
    na `hold` barů (Campbell–Grossman–Wang: objemem nesený pohyb z neinformované poptávky
    po likviditě se vrací). Jinak flat."""
    return _volume_reversal_from(_volume_reversal_features(df), k, hold)


def volume_reversal_precompute(df, grid):
    return _volume_reversal_features(df)


def volume_reversal_fast(cache, k, hold):
    return _volume_reversal_from(cache, k, hold)


STRATEGIES = {
    "ema_cross": {
        "active": False,  # vyřazeno 2026-12-13 (viz docs/research.md)
        "retired": "2026-12-13",
        "added": "2026-12-02",
        "signals": ema_cross_signals,
        "precompute": ema_cross_precompute,
        "fast_signals": ema_cross_fast,
        "grid": {"fast": list(range(5, 55, 5)), "slow": list(range(30, 210, 10))},
        "constraint": lambda p: p["fast"] < p["slow"],
        "edge": "Trend-following: pomalé přelévání kapitálu vytváří trendy; prodělávají ti, "
                "kdo chytají vrcholy a dna proti trendu.",
    },
    "donchian": {
        "active": False,  # vyřazeno 2026-12-13 (viz docs/research.md)
        "retired": "2026-12-13",
        "added": "2026-12-02",
        "signals": donchian_signals,
        "precompute": donchian_precompute,
        "fast_signals": donchian_fast,
        "grid": {"upper": list(range(10, 130, 10)), "lower": list(range(10, 130, 10))},
        "constraint": lambda p: True,
        "edge": "Průraz rozsahu: stop-lossy a likvidace nad/pod rozsahem zesilují pohyb; "
                "prodělávají shortaři/longaři s příliš těsnými stopy.",
    },
    "trend_vol": {
        "added": "2026-12-02",
        "signals": trend_vol_signals,
        "precompute": trend_vol_precompute,
        "fast_signals": trend_vol_fast,
        "grid": {"lookback": list(range(20, 220, 20)),
                 "vol_q": [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]},
        "constraint": lambda p: True,
        "edge": "V klidném trhu trendy táhne pomalý kapitál, ve vysoké volatilitě je cena "
                "jen přehazovaná likvidacemi; prodělávají ti, kdo v klidu sázejí na otočku.",
    },
    "liq_reversion": {
        "active": False,  # vyřazeno 2026-12-13 (viz docs/research.md)
        "retired": "2026-12-13",
        "added": "2026-12-02",
        "signals": liq_reversion_signals,
        "precompute": liq_reversion_precompute,
        "fast_signals": liq_reversion_fast,
        "grid": {"k": [1.5, 1.75, 2.0, 2.25, 2.5, 2.75, 3.0, 3.25, 3.5],
                 "hold": [1, 2, 3, 4, 6, 8, 10, 12]},
        "constraint": lambda p: True,
        "edge": "Při kaskádě likvidací musí páková pozice prodat za jakoukoli cenu; kdo dodá "
                "likviditu, dostane zaplaceno návratem ceny. Prodělávají likvidovaní.",
    },
    "funding_contrarian": {
        "active": False,  # vyřazeno 2026-12-13 (viz docs/research.md)
        "retired": "2026-12-13",
        "added": "2026-12-02",
        "signals": funding_contrarian_signals,
        "precompute": funding_contrarian_precompute,
        "fast_signals": funding_contrarian_fast,
        "grid": {"window": [3, 6, 9, 12, 18, 24, 36, 48, 72, 96],
                 "k": [1.0, 1.25, 1.5, 1.75, 2.0, 2.25, 2.5, 3.0]},
        "constraint": lambda p: True,
        "edge": "Extrémní funding znamená přeplněnou pákovou stranu, která platí a je náchylná "
                "na squeeze; prodělávají přepákovaní, kteří se přidali na konci pohybu.",
    },
    "trend_uncrowded": {
        "active": False,  # vyřazeno 2026-12-13 (viz docs/research.md)
        "retired": "2026-12-13",
        "added": "2026-12-06",
        "signals": trend_uncrowded_signals,
        "precompute": trend_uncrowded_precompute,
        "fast_signals": trend_uncrowded_fast,
        "grid": {"lookback": [12, 18, 24, 36, 48, 72, 96, 120, 180, 240],
                 "k": [0.0, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 2.5, 3.0]},
        "constraint": lambda p: True,
        "edge": "Trend vydělává, dokud se do něj nenahrnula páka; když funding ukáže přeplněnou "
                "stranu, vystoupíme – prodělávají pozdní přepákovaní následovníci, kteří platí "
                "funding a končí v likvidaci.",
    },
    "sweep_absorption": {
        "active": False,  # vyřazeno 2026-12-13 (viz docs/research.md)
        "retired": "2026-12-13",
        "added": "2026-12-06",
        "signals": sweep_absorption_signals,
        "precompute": sweep_absorption_precompute,
        "fast_signals": sweep_absorption_fast,
        "grid": {"k": [0.0, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 2.5],
                 "hold": [1, 2, 3, 4, 6, 8, 10, 12]},
        "constraint": lambda p: True,
        "edge": "Stopy a likvidace za viditelným minimem/maximem pohltí velký limitní hráč a cena "
                "se vrátí do rozsahu; prodělávají vystopovaní a ti, kdo naskočili na falešný průraz.",
    },
    "vol_reversion": {
        "added": "2026-12-13",
        "signals": vol_reversion_signals,
        "precompute": vol_reversion_precompute,
        "fast_signals": vol_reversion_fast,
        "grid": {"lookback": [6, 9, 12, 18, 24, 36, 48, 72],
                 "vol_q": [0.5, 0.6, 0.7, 0.75, 0.8, 0.85, 0.9, 0.95]},
        "constraint": lambda p: True,
        "edge": "Ve vysoké volatilitě cenu přehazují nucené likvidace a stopy, které přestřelí; kdo "
                "dodá protisměrnou likviditu, dostane zaplaceno – prodělávají likvidovaní a panikáři.",
    },
    "weekend_reversal": {
        "active": False,  # vyřazeno 2026-12-20 (viz docs/research.md)
        "retired": "2026-12-20",
        "added": "2026-12-13",
        "signals": weekend_reversal_signals,
        "precompute": weekend_reversal_precompute,
        "fast_signals": weekend_reversal_fast,
        "grid": {"k": [0.0, 0.2, 0.4, 0.6, 0.8, 1.0, 1.2, 1.4],
                 "hold": [1, 2, 3, 4, 6, 9, 12, 18]},
        "constraint": lambda p: True,
        "edge": "Víkendový pohyb vzniká v tenké knize bez institucí (CME zavřené), tlačí ho páka "
                "retailu; v pondělí se vrátí likvidita a přestřelení se opraví – prodělávají "
                "víkendoví honiči pohybu.",
    },
    "month_turn": {
        "active": False,  # vyřazeno 2026-12-27 (viz docs/research.md)
        "retired": "2026-12-27",
        "added": "2026-12-20",
        "signals": month_turn_signals,
        "precompute": month_turn_precompute,
        "fast_signals": month_turn_fast,
        "grid": {"pre_days": [0, 0.5, 1, 1.5, 2, 3, 4, 5],
                 "hold_days": [1, 2, 3, 4, 5, 6, 8, 10]},
        "constraint": lambda p: True,
        "edge": "Na přelomu měsíce přitékají cenově necitlivé pravidelné nákupy (výplaty, DCA plány, "
                "měsíční rebalancování fondů a ETF) a předvídatelně tlačí cenu; prodělávají tito "
                "mechaničtí nákupčí, kteří platí cenový dopad, a kdo jim prodá těsně před ním.",
    },
    "volume_attention": {
        "active": False,  # vyřazeno 2026-12-27 (viz docs/research.md)
        "retired": "2026-12-27",
        "added": "2026-12-20",
        "signals": volume_attention_signals,
        "precompute": volume_attention_precompute,
        "fast_signals": volume_attention_fast,
        "grid": {"k": [0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0, 2.5],
                 "hold": [6, 12, 18, 24, 36, 48, 72, 96]},
        "constraint": lambda p: True,
        "edge": "Neobvyklý objem přitáhne pozornost a v dalších dnech přivede nové kupce, zatímco "
                "shortovat je drahé (high-volume return premium); prodělávají pozdní kupci tažení "
                "pozorností, kteří kupují až po šoku za vyšší cenu.",
    },
    "funding_settlement": {
        "added": "2026-12-27",
        "signals": funding_settlement_signals,
        "precompute": funding_settlement_precompute,
        "fast_signals": funding_settlement_fast,
        "grid": {"k": [0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 2.5, 3.0],
                 "hold": [1, 2, 3, 4, 5, 6]},
        "constraint": lambda p: True,
        "edge": "Při extrémním fundingu placená strana před výplatou zavírá (aby neplatila) a po ní "
                "se vrací, takže cena kolem výplaty předvídatelně klesne a odrazí se; prodělávají tito "
                "uhýbači fundingu, kteří dvakrát platí spread a cenový dopad.",
    },
    "volume_reversal": {
        "added": "2026-12-27",
        "signals": volume_reversal_signals,
        "precompute": volume_reversal_precompute,
        "fast_signals": volume_reversal_fast,
        "grid": {"k": [0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0],
                 "hold": [1, 2, 3, 4, 6, 8, 10, 12]},
        "constraint": lambda p: True,
        "edge": "Pohyb s neobvyklým objemem bez nové informace je nucená poptávka po likviditě "
                "(likvidace, rebalancování), za kterou se platí návratem ceny; prodělávají nucení "
                "prodávající/kupující, vydělává ten, kdo jim likviditu dodá.",
    },
}


def get(name: str) -> dict:
    if name not in STRATEGIES:
        raise KeyError(f"Neznámá strategie '{name}'. Dostupné: {list(STRATEGIES)}")
    return STRATEGIES[name]


def describe() -> list[dict]:
    return [{"name": k, "params": list(v["grid"]), "grid": v["grid"], "edge": v["edge"],
             "active": v.get("active", True), "added": v.get("added")}
            for k, v in STRATEGIES.items()]
