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


def evaluate(df: pd.DataFrame, strategy: str, symbol: str, interval: str, costs: Costs,
             n_perm: int = 1000, alpha: float = 0.01, workers: int | None = None,
             progress=None) -> dict:
    st = S.get(strategy)
    g1 = V.gate1(df, strategy, costs, interval)
    res = {"strategy": strategy, "symbol": symbol, "interval": interval, "edge": st["edge"],
           "gate1": asdict(g1), "gate2": None, "gate3": None, "gate4": None}
    if g1.passed:
        g2 = V.gate2(df, strategy, costs, n_perm=n_perm, alpha=alpha, workers=workers,
                     real_best=g1.details["best_pf"], progress=progress)
        res["gate2"] = asdict(g2)
        res["verdict"] = "pass" if g2.passed else "fail"
    else:
        res["verdict"] = "fail"
    pos = st["signals"](df, **g1.details["chosen_params"])
    eq = equity_curve(df["close"].to_numpy(), pos, costs, funding_of(df))
    res["equity"] = [float(x) for x in eq]
    res["equity_time"] = [str(t) for t in df["time"]]
    return res


def run_batch(jobs: list[dict], years: float = 4.0, n_perm: int = 1000, costs: Costs | None = None,
              synthetic_frames: dict | None = None, out_name: str | None = None,
              workers: int | None = None, progress=None) -> dict:
    """jobs: [{"symbol":..., "interval":..., "strategy":..., "market":"futures"}]"""
    costs = costs or Costs()
    RESULTS.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc).astimezone()
    results, errors = [], []
    for j in jobs:
        try:
            if synthetic_frames is not None:
                df = synthetic_frames[j["symbol"]]
            else:
                df = D.load(j["symbol"], j["interval"], j.get("market", "futures"), years=years)
            if progress:
                progress(f"{j['strategy']} {j['symbol']} {j['interval']}: {len(df)} barů")
            r = evaluate(df, j["strategy"], j["symbol"], j["interval"], costs, n_perm=n_perm,
                         workers=workers)
        except Exception as e:  # jedna chyba nesmí shodit celý noční běh
            errors.append(f"{j['strategy']} {j['symbol']}: {e}")
            if progress:
                progress(f"CHYBA {errors[-1]}")
            continue
        results.append(r)
        _log(r, now)
    run = {"date": now.strftime("%Y-%m-%d %H:%M"), "window": f"posledních {years:g} let (in-sample)",
           "costs": asdict(costs), "n_perm": n_perm, "synthetic": synthetic_frames is not None,
           "results": results, "errors": errors}
    name = out_name or f"dashboard_{now.strftime('%Y%m%d_%H%M')}.html"
    path = RESULTS / name
    path.write_text(render(run), encoding="utf-8")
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
            "metrics": g1["details"]["metrics"],
        })
    return out


def _log(r: dict, now: datetime) -> None:
    """Každý nápad, výsledek a důvod vyřazení do results/log.jsonl."""
    s = summarize([r])[0]
    s["time"] = now.isoformat(timespec="seconds")
    with open(RESULTS / "log.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(s, ensure_ascii=False) + "\n")
