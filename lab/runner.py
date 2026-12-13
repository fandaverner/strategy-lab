"""Pipeline: nápad -> brána 1 -> brána 2 -> log + dashboard."""
from __future__ import annotations

import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from . import data as D
from . import strategies as S
from . import validation as V
from .engine import Costs, equity_curve, funding_of
from .report import render

RESULTS = Path(__file__).resolve().parent.parent / "results"


def split(df: pd.DataFrame, dev_years: float, oos_years: float) -> tuple[pd.DataFrame, int, int]:
    """Rozdělí historii: [vývojové okno | chráněné OOS období].
    Vrací (data od začátku vývojového okna, index začátku OOS, délku vývojového okna v barech)."""
    bpd = pd.Timedelta(days=1) / (df["time"].iloc[1] - df["time"].iloc[0])
    oos_bars = int(round(oos_years * 365.25 * bpd))
    dev_bars = min(int(round(dev_years * 365.25 * bpd)), len(df) - oos_bars)
    if dev_bars < 2 * 365 * bpd:
        raise ValueError(f"Málo dat: vývojové okno by mělo jen {dev_bars / bpd / 365.25:.1f} roku "
                         f"(potřeba aspoň 2 roky + {oos_years:g} roku OOS).")
    full = df.iloc[len(df) - oos_bars - dev_bars:].reset_index(drop=True)
    return full, dev_bars, dev_bars


def evaluate(df: pd.DataFrame, strategy: str, symbol: str, interval: str, costs: Costs,
             n_perm: int = 1000, alpha: float = V.GATE2_ALPHA, workers: int | None = None,
             progress=None, dev_years: float = 4.0, oos_years: float = 2.0,
             wf_perms: int = 200, n_tests: int | None = None) -> dict:
    st = S.get(strategy)
    full, oos_start, train_bars = split(df, dev_years, oos_years)
    dev = full.iloc[:oos_start].reset_index(drop=True)
    df = dev  # brány 1–2 vidí jen vývojové okno
    g1 = V.gate1(df, strategy, costs, interval)
    res = {"strategy": strategy, "symbol": symbol, "interval": interval, "edge": st["edge"],
           "gate1": asdict(g1), "gate2": None, "gate3": None, "gate4": None}
    if g1.passed:
        g2 = V.gate2(df, strategy, costs, n_perm=n_perm, alpha=alpha, workers=workers,
                     real_best=g1.details["best_pf"], progress=progress, n_tests=n_tests)
        res["gate2"] = asdict(g2)
        res["verdict"] = "fail"
        if g2.passed:
            if progress:
                progress(f"  brána 3: walk-forward {strategy} {symbol}")
            g3, wf = V.gate3(full, strategy, costs, interval, oos_start, train_bars)
            res["gate3"] = asdict(g3)
            oos_t = [str(t) for t in full["time"].iloc[oos_start:]]
            eq = equity_curve(wf["metrics_close"], wf["positions"], costs, wf["funding"])
            res["wf_equity"], res["wf_time"] = [float(x) for x in eq], oos_t
            if g3.passed:
                if progress:
                    progress(f"  brána 4: {wf_perms} permutací walk-forwardu {strategy} {symbol}")
                g4 = V.gate4(full, strategy, costs, oos_start, train_bars, wf["pf"],
                             V.WFRules(n_perm=wf_perms), workers=workers)
                res["gate4"] = asdict(g4)
                if g4.passed:
                    res["verdict"] = "pass"
    else:
        res["verdict"] = "fail"
    res["dev_window"] = f"{str(full['time'].iloc[0])[:10]} – {str(full['time'].iloc[oos_start - 1])[:10]}"
    res["oos_window"] = f"{str(full['time'].iloc[oos_start])[:10]} – {str(full['time'].iloc[-1])[:10]}"
    pos = st["signals"](df, **g1.details["chosen_params"])
    eq = equity_curve(df["close"].to_numpy(), pos, costs, funding_of(df))
    res["equity"] = [float(x) for x in eq]
    res["equity_time"] = [str(t) for t in df["time"]]
    return res


def run_batch(jobs: list[dict], years: float = 4.0, n_perm: int = 1000, costs: Costs | None = None,
              synthetic_frames: dict | None = None, out_name: str | None = None,
              workers: int | None = None, progress=None, oos_years: float = 2.0,
              wf_perms: int = 200) -> dict:
    """jobs: [{"symbol":..., "interval":..., "strategy":..., "market":"futures"}]"""
    costs = costs or Costs()
    RESULTS.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc).astimezone()
    results, errors = [], []
    log_name = "log_demo.jsonl" if synthetic_frames is not None else "log.jsonl"
    n_tests = n_tested_pairs(log_name, jobs)
    for j in jobs:
        try:
            if synthetic_frames is not None:
                df = synthetic_frames[j["symbol"]]
            else:
                df = D.load(j["symbol"], j["interval"], j.get("market", "futures"),
                            years=years + oos_years)
            if progress:
                progress(f"{j['strategy']} {j['symbol']} {j['interval']}: {len(df)} barů")
            r = evaluate(df, j["strategy"], j["symbol"], j["interval"], costs, n_perm=n_perm,
                         workers=workers, progress=progress, dev_years=years,
                         oos_years=oos_years, wf_perms=wf_perms, n_tests=n_tests)
        except Exception as e:  # jedna chyba nesmí shodit celý noční běh
            errors.append(f"{j['strategy']} {j['symbol']}: {e}")
            if progress:
                progress(f"CHYBA {errors[-1]}")
            continue
        results.append(r)
        # syntetické běhy (demo) nesmí míchat čísla do skutečného deníku testů
        _log(r, now, log_name)
    run = {"date": now.strftime("%Y-%m-%d %H:%M"), "window": f"vývoj {years:g} roky + chráněné OOS {oos_years:g} roky",
           "costs": asdict(costs), "n_perm": n_perm, "synthetic": synthetic_frames is not None,
           "results": results, "errors": errors}
    name = out_name or f"dashboard_{now.strftime('%Y%m%d_%H%M')}.html"
    path = RESULTS / name
    path.write_text(render(run), encoding="utf-8")
    if synthetic_frames is None:
        (RESULTS / "latest.html").write_text(render(run), encoding="utf-8")
    return {"dashboard": str(path), "summary": summarize(results), "errors": errors}


def summarize(results: list[dict]) -> list[dict]:
    out = []
    for r in results:
        g1, g2 = r["gate1"], r.get("gate2")
        out.append({
            "strategy": r["strategy"], "symbol": r["symbol"], "interval": r["interval"],
            "verdict": r["verdict"],
            "chosen_params": g1["details"]["chosen_params"],
            "gate1": g1["reason"],
            "gate2": g2["reason"] if g2 else "neběželo",
            "p_value": g2["details"]["p_value"] if g2 else None,
            "p_value_confirm": (g2["details"].get("confirm") or {}).get("p_value") if g2 else None,
            "gate3": r["gate3"]["reason"] if r.get("gate3") else "neběželo",
            "gate4": r["gate4"]["reason"] if r.get("gate4") else "neběželo",
            "wf_p_value": r["gate4"]["details"]["p_value"] if r.get("gate4") else None,
            "metrics": g1["details"]["metrics"],
        })
    return out


def n_tested_pairs(fname: str = "log.jsonl", jobs: list[dict] | None = None) -> int:
    """Počet unikátních dvojic strategie × symbol × interval v deníku + v aktuální dávce
    (pro Bonferroniho korekci potvrzení brány 2)."""
    pairs = set()
    path = RESULTS / fname
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                d = json.loads(line)
                pairs.add((d["strategy"], d["symbol"], d.get("interval")))
    for j in jobs or []:
        pairs.add((j["strategy"], j["symbol"], j.get("interval")))
    return max(len(pairs), 1)


def _log(r: dict, now: datetime, fname: str = "log.jsonl") -> None:
    """Každý nápad, výsledek a důvod vyřazení do results/log.jsonl."""
    s = summarize([r])[0]
    s["time"] = now.isoformat(timespec="seconds")
    with open(RESULTS / fname, "a", encoding="utf-8") as f:
        f.write(json.dumps(s, ensure_ascii=False) + "\n")
