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
        recent = (end.year * 12 + end.month) - (y * 12 + m) <= 1
        if monthly is not None:
            rows.extend(monthly)
        elif recent:  # aktuální / minulý měsíc (měsíční soubor ještě není) -> denní soubory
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
    want_ms = int((now - timedelta(days=365.25 * years)).timestamp() * 1000)
    used = source

    def fetch(a: int, b: int) -> pd.DataFrame:
        nonlocal used
        if source == "vision":
            return _download_vision(symbol, interval, market, a, b)
        try:
            out = _download(symbol, interval, market, a, b)
            used = "api"
            return out
        except (urllib.error.URLError, OSError) as e:
            if source == "api":
                raise
            print(f"  API Binance nedostupné ({e}); přepínám na data.binance.vision", flush=True)
            used = "vision"
            return _download_vision(symbol, interval, market, a, b)

    old = load_csv(path) if path.exists() else None
    parts = [old] if old is not None else []
    new_n = 0
    if old is None:
        new = fetch(want_ms, end_ms)
        parts, new_n = [new], len(new)
    else:
        first_ms = int(old["time"].iloc[0].timestamp() * 1000)
        meta = _meta_get(path)
        checked = meta.get("checked_from", first_ms)
        if want_ms < checked - INTERVAL_MS[interval]:  # dotáhnout starší historii (jen jednou)
            back = fetch(want_ms, first_ms)
            parts.insert(0, back)
            new_n += len(back)
            _meta_set(path, {"checked_from": want_ms})
        start_ms = int(old["time"].iloc[-1].timestamp() * 1000) + INTERVAL_MS[interval]
        fwd = fetch(start_ms, end_ms)
        parts.append(fwd)
        new_n += len(fwd)
    df = pd.concat([p for p in parts if p is not None and len(p)])
    df = df.drop_duplicates("time").sort_values("time")
    # poslední svíčka může být ještě neuzavřená -> zahodit
    if len(df) and df["time"].iloc[-1] + pd.Timedelta(milliseconds=INTERVAL_MS[interval]) > now:
        df = df.iloc[:-1]
    df.to_csv(path, index=False)
    return {"path": str(path), "bars": len(df),
            "from": str(df["time"].iloc[0]) if len(df) else None,
            "to": str(df["time"].iloc[-1]) if len(df) else None,
            "new_bars": new_n, "source": used}


def _meta_get(path: Path) -> dict:
    m = path.with_suffix(".meta.json")
    return json.loads(m.read_text()) if m.exists() else {}


def _meta_set(path: Path, d: dict) -> None:
    path.with_suffix(".meta.json").write_text(json.dumps({**_meta_get(path), **d}))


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
    fpath = funding_path(symbol)
    if market == "futures" and fpath.exists():
        df = attach_funding(df, pd.read_csv(fpath), interval)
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
    out = pd.DataFrame({"time": t, "open": open_, "high": hi, "low": lo,
                        "close": close, "volume": 1.0})
    # syntetický funding: AR(1) kolem +0.01 % za 8 h, nezávislý na cenách
    step_ms = INTERVAL_MS[interval]
    ft = np.arange(int(t[0].timestamp() * 1000), int(t[-1].timestamp() * 1000) + step_ms, 8 * 3_600_000)
    f = np.zeros(len(ft))
    for i in range(1, len(ft)):
        f[i] = 0.0001 + 0.9 * (f[i - 1] - 0.0001) + rng.normal(0, 0.00008)
    return attach_funding(out, pd.DataFrame({"time": ft, "rate": f}), interval)


# ------------------------------------------------------------------ funding rate (perpetuály)
FUNDING_API = "https://fapi.binance.com/fapi/v1/fundingRate"


def funding_path(symbol: str) -> Path:
    return DATA_DIR / f"funding_{symbol.upper()}.csv"


def _funding_api(symbol: str, start_ms: int, end_ms: int) -> list:
    rows, cur = [], start_ms
    while cur < end_ms:
        batch = _get(f"{FUNDING_API}?symbol={symbol.upper()}&startTime={cur}&endTime={end_ms}&limit=1000")
        if not batch:
            break
        rows.extend([int(b["fundingTime"]), float(b["fundingRate"])] for b in batch)
        cur = int(batch[-1]["fundingTime"]) + 1
        time.sleep(0.15)
    return rows


def _funding_vision(symbol: str, start_ms: int, end_ms: int) -> list:
    sym = symbol.upper()
    base = VISION_BASE["futures"]
    start = datetime.fromtimestamp(start_ms / 1000, timezone.utc)
    end = datetime.fromtimestamp(end_ms / 1000, timezone.utc)
    rows, (y, m) = [], (start.year, start.month)
    while (y, m) <= (end.year, end.month):
        url = f"{base}/monthly/fundingRate/{sym}/{sym}-fundingRate-{y}-{m:02d}.zip"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "strategy-lab/0.1"})
            with urllib.request.urlopen(req, timeout=60) as r:
                blob = r.read()
            with zipfile.ZipFile(io.BytesIO(blob)) as z:
                text = z.read(z.namelist()[0]).decode()
            for line in text.splitlines():
                p = line.split(",")
                if p and p[0].strip().isdigit():
                    rows.append([int(p[0]), float(p[-1])])  # calc_time, ..., last_funding_rate
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return [r for r in rows if start_ms <= r[0] < end_ms]


def update_funding(symbol: str = "BTCUSDT", years: float = 5.0, source: str = "auto") -> dict:
    """Stáhne historii funding rate (USDT-M perpetual). Archiv vision má jen celé měsíce,
    takže na GitHubu může chybět aktuální měsíc – signál pak použije poslední známou hodnotu."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    path = funding_path(symbol)
    now = datetime.now(timezone.utc)
    end_ms = int(now.timestamp() * 1000)
    old = pd.read_csv(path) if path.exists() else None
    want_ms = int((now - timedelta(days=365.25 * years)).timestamp() * 1000)
    used = source

    def fetch(a: int, b: int) -> list:
        nonlocal used
        if source == "vision":
            return _funding_vision(symbol, a, b)
        try:
            out = _funding_api(symbol, a, b)
            used = "api"
            return out
        except (urllib.error.URLError, OSError):
            if source == "api":
                raise
            used = "vision"
            return _funding_vision(symbol, a, b)

    if old is None or not len(old):
        rows = fetch(want_ms, end_ms)
    else:
        rows = []
        first_ms = int(old["time"].iloc[0])
        if want_ms < _meta_get(path).get("checked_from", first_ms) - 8 * 3_600_000:
            rows += fetch(want_ms, first_ms)
            _meta_set(path, {"checked_from": want_ms})
        rows += fetch(int(old["time"].iloc[-1]) + 1, end_ms)
    new = pd.DataFrame(rows, columns=["time", "rate"])
    df = pd.concat([old, new]) if old is not None else new
    df = df.drop_duplicates("time").sort_values("time")
    df.to_csv(path, index=False)
    return {"path": str(path), "events": len(df), "new_events": len(new), "source": used}


def attach_funding(df: pd.DataFrame, funding: pd.DataFrame, interval: str) -> pd.DataFrame:
    """Přidá k svíčkám dva sloupce:
    funding_paid – součet funding sazeb vyplacených během držení pozice přes bar t
                   (události v intervalu (close_t, close_{t+1}]); long platí kladnou sazbu
    funding_last – poslední funding sazba známá při close baru t (pro signály, bez pohledu dopředu)
    """
    out = df.copy()
    step = pd.Timedelta(milliseconds=INTERVAL_MS[interval])
    close_t = out["time"] + step
    ft = funding["time"].to_numpy(dtype=np.int64)
    fr = funding["rate"].to_numpy(dtype=float)
    ct = close_t.dt.tz_convert(None).to_numpy().astype("datetime64[ms]").astype(np.int64)
    # funding_last: poslední událost <= close_t
    idx = np.searchsorted(ft, ct, side="right") - 1
    last = np.where(idx >= 0, fr[np.clip(idx, 0, None)], np.nan)
    out["funding_last"] = last
    # funding_paid: události v (close_t, close_t + step]
    cum = np.r_[0.0, np.cumsum(fr)]
    a = np.searchsorted(ft, ct, side="right")
    b = np.searchsorted(ft, ct + INTERVAL_MS[interval], side="right")
    out["funding_paid"] = cum[b] - cum[a]
    return out
