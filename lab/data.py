"""Stahování a cache OHLCV svíček.

Zdroje (bez klíče):
  api     – veřejné REST API Binance (rychlé, ale z některých zemí/serverů blokované, např. USA)
  vision  – data.binance.vision, veřejný archiv denních/měsíčních ZIPů (funguje i z GitHub Actions)
  auto    – zkusí api, při chybě přepne na vision
Data se ukládají do data/*.csv a při dalším běhu se jen doplní chybějící konec.
"""
from __future__ import annotations

import io
import json
import time
import urllib.error
import urllib.request
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

ENDPOINTS = {
    # USDT-M perpetual futures
    "futures": ("https://fapi.binance.com/fapi/v1/klines", 1500),
    "spot": ("https://api.binance.com/api/v3/klines", 1000),
}

INTERVAL_MS = {
    "1m": 60_000, "5m": 300_000, "15m": 900_000, "30m": 1_800_000,
    "1h": 3_600_000, "2h": 7_200_000, "4h": 14_400_000, "6h": 21_600_000,
    "12h": 43_200_000, "1d": 86_400_000,
}

COLUMNS = ["time", "open", "high", "low", "close", "volume"]


def cache_path(symbol: str, interval: str, market: str) -> Path:
    return DATA_DIR / f"{market}_{symbol.upper()}_{interval}.csv"


def _get(url: str) -> list:
    req = urllib.request.Request(url, headers={"User-Agent": "strategy-lab/0.1"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())


def _download(symbol: str, interval: str, market: str, start_ms: int, end_ms: int) -> pd.DataFrame:
    base, limit = ENDPOINTS[market]
    step = INTERVAL_MS[interval]
    rows: list = []
    cur = start_ms
    while cur < end_ms:
        url = (f"{base}?symbol={symbol.upper()}&interval={interval}"
               f"&startTime={cur}&endTime={end_ms}&limit={limit}")
        batch = _get(url)
        if not batch:
            break
        rows.extend(batch)
        cur = batch[-1][0] + step
        time.sleep(0.15)  # šetrně k rate limitu
    if not rows:
        return pd.DataFrame(columns=COLUMNS)
    df = pd.DataFrame([r[:6] for r in rows], columns=COLUMNS)
    df["time"] = pd.to_datetime(df["time"], unit="ms", utc=True)
    for c in COLUMNS[1:]:
        df[c] = df[c].astype(float)
    return df


VISION_BASE = {"futures": "https://data.binance.vision/data/futures/um",
               "spot": "https://data.binance.vision/data/spot"}


def _get_zip_rows(url: str) -> list | None:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "strategy-lab/0.1"})
        with urllib.request.urlopen(req, timeout=60) as r:
            blob = r.read()
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        text = z.read(z.namelist()[0]).decode()
    rows = []
    for line in text.splitlines():
        parts = line.split(",")
        if not parts or not parts[0].strip().isdigit():
            continue  # hlavička
        t = int(parts[0])
        if t > 10**14:  # novější spot soubory mají mikrosekundy
            t //= 1000
        rows.append([t, *map(float, parts[1:6])])
    return rows


def _download_vision(symbol: str, interval: str, market: str, start_ms: int, end_ms: int) -> pd.DataFrame:
    base = VISION_BASE[market]
    sym = symbol.upper()
    start = datetime.fromtimestamp(start_ms / 1000, timezone.utc)
    end = datetime.fromtimestamp(end_ms / 1000, timezone.utc)
    rows: list = []
    y, m = start.year, start.month
    while (y, m) <= (end.year, end.month):
        monthly = None
        if (y, m) != (end.year, end.month):
            monthly = _get_zip_rows(f"{base}/monthly/klines/{sym}/{interval}/{sym}-{interval}-{y}-{m:02d}.zip")
        if monthly is not None:
            rows.extend(monthly)
        else:  # aktuální měsíc (nebo měsíční soubor ještě není) -> denní soubory
            d = datetime(y, m, 1, tzinfo=timezone.utc)
            while d.month == m and d < end:
                if d + timedelta(days=1) > start:
                    day = _get_zip_rows(f"{base}/daily/klines/{sym}/{interval}/{sym}-{interval}-{d:%Y-%m-%d}.zip")
                    if day:
                        rows.extend(day)
                d += timedelta(days=1)
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    if not rows:
        return pd.DataFrame(columns=COLUMNS)
    df = pd.DataFrame(rows, columns=COLUMNS)
    df = df[(df["time"] >= start_ms) & (df["time"] < end_ms)]
    df["time"] = pd.to_datetime(df["time"], unit="ms", utc=True)
    return df


def update_data(symbol: str = "BTCUSDT", interval: str = "4h", market: str = "futures",
                years: float = 5.0, source: str = "auto") -> dict:
    """Stáhne / doplní data do cache. Vrací souhrn."""
    if interval not in INTERVAL_MS:
        raise ValueError(f"Neznámý interval {interval}. Povolené: {list(INTERVAL_MS)}")
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    path = cache_path(symbol, interval, market)
    now = datetime.now(timezone.utc)
    end_ms = int(now.timestamp() * 1000)
    old = None
    if path.exists():
        old = load_csv(path)
        start_ms = int(old["time"].iloc[-1].timestamp() * 1000) + INTERVAL_MS[interval]
    else:
        start_ms = int((now - timedelta(days=365.25 * years)).timestamp() * 1000)
    used = source
    if source == "vision":
        new = _download_vision(symbol, interval, market, start_ms, end_ms)
    else:
        try:
            new = _download(symbol, interval, market, start_ms, end_ms)
            used = "api"
        except (urllib.error.URLError, OSError) as e:
            if source == "api":
                raise
            print(f"  API Binance nedostupné ({e}); přepínám na data.binance.vision", flush=True)
            new = _download_vision(symbol, interval, market, start_ms, end_ms)
            used = "vision"
    df = pd.concat([old, new]) if old is not None else new
    df = df.drop_duplicates("time").sort_values("time")
    # poslední svíčka může být ještě neuzavřená -> zahodit
    if len(df) and df["time"].iloc[-1] + pd.Timedelta(milliseconds=INTERVAL_MS[interval]) > now:
        df = df.iloc[:-1]
    df.to_csv(path, index=False)
    return {"path": str(path), "bars": len(df),
            "from": str(df["time"].iloc[0]) if len(df) else None,
            "to": str(df["time"].iloc[-1]) if len(df) else None,
            "new_bars": len(new), "source": used}


def load_csv(path: str | Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    df["time"] = pd.to_datetime(df["time"], utc=True)
    return df.reset_index(drop=True)


def load(symbol: str = "BTCUSDT", interval: str = "4h", market: str = "futures",
         years: float | None = None) -> pd.DataFrame:
    """Načte data z cache; volitelně jen posledních `years` let."""
    path = cache_path(symbol, interval, market)
    if not path.exists():
        raise FileNotFoundError(
            f"Data {path.name} nejsou stažená. Spusť nejdřív update_data('{symbol}', '{interval}', '{market}').")
    df = load_csv(path)
    if years:
        cutoff = df["time"].iloc[-1] - pd.Timedelta(days=365.25 * years)
        df = df[df["time"] >= cutoff].reset_index(drop=True)
    return df


def synthetic(n_bars: int = 8766, seed: int = 7, momentum: float = 0.0,
              interval: str = "4h") -> pd.DataFrame:
    """Syntetické OHLC pro testy laboratoře.

    momentum=0  -> čistá náhoda (žádná strategie by neměla projít bránou 2)
    momentum>0  -> uměle vložený trend (autokorelace výnosů), na kterém
                   by trendová strategie projít měla.
    """
    rng = np.random.default_rng(seed)
    vol = 0.012
    eps = rng.standard_t(4, n_bars) * vol / np.sqrt(2)
    r = np.zeros(n_bars)
    drift = 0.0
    for i in range(n_bars):
        drift = 0.97 * drift + 0.03 * eps[i]  # pomalu se měnící "trend"
        r[i] = eps[i] + momentum * 30 * drift
    close = 30000 * np.exp(np.cumsum(r))
    open_ = np.r_[30000, close[:-1]] * np.exp(rng.normal(0, vol * 0.05, n_bars))
    hi = np.maximum(open_, close) * np.exp(np.abs(rng.normal(0, vol * 0.4, n_bars)))
    lo = np.minimum(open_, close) * np.exp(-np.abs(rng.normal(0, vol * 0.4, n_bars)))
    t = pd.date_range(end=pd.Timestamp("2026-12-01", tz="UTC"), periods=n_bars,
                      freq=pd.Timedelta(milliseconds=INTERVAL_MS[interval]))
    return pd.DataFrame({"time": t, "open": open_, "high": hi, "low": lo,
                         "close": close, "volume": 1.0})
