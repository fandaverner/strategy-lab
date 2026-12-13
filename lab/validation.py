"""Brány 1 a 2.

Brána 1 – In-sample excellence: sweep celé mřížky parametrů, kontrola
          "vynikající, ale ne podezřele dokonalé" a kontrola plató.
Brána 2 – In-sample permutační test: na každé z N zamíchaných řad se
          strategie ZNOVU optimalizuje a porovná se nejlepší výsledek.
          p = (1 + počet permutací ≥ skutečnost) / (1 + N)
          (o něco konzervativnější než prosté počet/N).
"""
from __future__ import annotations

import itertools
import os
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field, asdict

import numpy as np
import pandas as pd

from . import strategies as S
from .engine import Costs, bar_returns, profit_factor, metrics, funding_of
from .permutation import permute_bars


@dataclass
class Gate1Rules:
    min_profit_factor: float = 1.10     # pod tím = průměrné, nemá smysl pokračovat
    max_profit_factor: float = 3.00     # nad tím = podezřele dokonalé (únik dat / šum)
    min_plateau: float = 0.80           # medián sousedů / nejlepší PF
    min_share_profitable: float = 0.40  # podíl mřížky s PF > 1
    min_trades: int = 30                # méně obchodů = statisticky bezcenné


@dataclass
class GateResult:
    name: str
    passed: bool
    reason: str
    details: dict = field(default_factory=dict)


def _combos(name: str) -> tuple[list[str], list[dict]]:
    st = S.get(name)
    keys = list(st["grid"])
    combos = [dict(zip(keys, v)) for v in itertools.product(*st["grid"].values())]
    return keys, [p for p in combos if st["constraint"](p)]


def sweep_pf(df: pd.DataFrame, name: str, costs: Costs) -> dict:
    """Vrátí {tuple(params): profit_factor} pro celou mřížku."""
    st = S.get(name)
    keys, combos = _combos(name)
    close = df["close"].to_numpy()
    fund = funding_of(df)
    cache = st["precompute"](df, st["grid"]) if st["precompute"] else None
    out = {}
    for p in combos:
        pos = st["fast_signals"](cache, **p) if cache is not None else st["signals"](df, **p)
        out[tuple(p[k] for k in keys)] = profit_factor(bar_returns(close, pos, costs, fund))
    return out


def _grid_matrix(name: str, pf: dict) -> tuple[list, list, np.ndarray]:
    st = S.get(name)
    k1, k2 = list(st["grid"])
    xs, ys = st["grid"][k1], st["grid"][k2]
    m = np.full((len(ys), len(xs)), np.nan)
    for (a, b), v in pf.items():
        m[ys.index(b), xs.index(a)] = min(v, 10.0)
    return xs, ys, m


def plateau_choice(name: str, pf: dict) -> dict:
    """Najde nejlepší bod, vyhlazený střed plató a stabilitu okolí."""
    st = S.get(name)
    k1, k2 = list(st["grid"])
    xs, ys, m = _grid_matrix(name, pf)
    best_key = max(pf, key=pf.get)
    bi, bj = ys.index(best_key[1]), xs.index(best_key[0])

    def neigh(i, j):
        vals = []
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                if (di or dj) and 0 <= i + di < m.shape[0] and 0 <= j + dj < m.shape[1]:
                    v = m[i + di, j + dj]
                    if not np.isnan(v):
                        vals.append(v)
        return vals

    nb = neigh(bi, bj)
    plateau = float(np.median(nb) / m[bi, bj]) if nb and m[bi, bj] > 0 else 0.0

    # střed plató = maximum 3×3 průměru (robustní volba místo ostrého vrcholu)
    smooth = np.full_like(m, np.nan)
    for i in range(m.shape[0]):
        for j in range(m.shape[1]):
            if np.isnan(m[i, j]):
                continue
            w = [m[i, j]] + neigh(i, j)
            smooth[i, j] = np.mean(w) if len(w) >= 4 else np.nan
    if np.all(np.isnan(smooth)):
        si, sj = bi, bj
    else:
        si, sj = np.unravel_index(np.nanargmax(smooth), smooth.shape)
    vals = np.array(list(pf.values()))
    return {
        "best_params": {k1: best_key[0], k2: best_key[1]},
        "best_pf": round(float(pf[best_key]), 4),
        "chosen_params": {k1: xs[sj], k2: ys[si]},
        "chosen_pf": round(float(m[si, sj]), 4),
        "plateau_ratio": round(plateau, 3),
        "share_profitable": round(float(np.mean(vals > 1.0)), 3),
        "grid": {"x_name": k1, "y_name": k2, "x": xs, "y": ys,
                 "pf": [[None if np.isnan(v) else round(float(v), 4) for v in row] for row in m]},
    }


def gate1(df: pd.DataFrame, name: str, costs: Costs, interval: str,
          rules: Gate1Rules = Gate1Rules()) -> GateResult:
    pf = sweep_pf(df, name, costs)
    pc = plateau_choice(name, pf)
    st = S.get(name)
    pos = st["signals"](df, **pc["chosen_params"])
    met = metrics(df["close"].to_numpy(), pos, costs, interval, funding_of(df))
    det = {**pc, "metrics": met}
    if met["closed_trades"] < rules.min_trades:
        return GateResult("gate1", False, f"Málo obchodů ({met['closed_trades']} < {rules.min_trades}) "
                          f"– výsledek nemá statistickou váhu.", det)
    if pc["best_pf"] > rules.max_profit_factor:
        return GateResult("gate1", False, f"Podezřele dokonalé (PF {pc['best_pf']:.2f} > "
                          f"{rules.max_profit_factor}). Zkontroluj únik budoucích dat.", det)
    if pc["chosen_pf"] < rules.min_profit_factor:
        return GateResult("gate1", False, f"Průměrné: PF ve středu plató {pc['chosen_pf']:.3f} < "
                          f"{rules.min_profit_factor}.", det)
    if pc["plateau_ratio"] < rules.min_plateau:
        return GateResult("gate1", False, f"Ostrý vrchol, ne plató (okolí drží jen "
                          f"{pc['plateau_ratio']:.0%} nejlepšího PF).", det)
    if pc["share_profitable"] < rules.min_share_profitable:
        return GateResult("gate1", False, f"Zisková je jen {pc['share_profitable']:.0%} mřížky.", det)
    msg = (f"PF {pc['chosen_pf']:.2f} ve středu plató, okolí drží {pc['plateau_ratio']:.0%}, "
           f"ziskových {pc['share_profitable']:.0%} nastavení.")
    g = pc["grid"]
    cp = pc["chosen_params"]
    if cp[g["x_name"]] in (g["x"][0], g["x"][-1]) or cp[g["y_name"]] in (g["y"][0], g["y"][-1]):
        msg += " Pozor: zvolený bod leží na okraji mřížky – zvaž rozšíření rozsahu."
    return GateResult("gate1", True, msg, det)


# ------------------------------------------------------------------ Brána 2
def _perm_worker(args) -> float:
    df, name, costs, seed, start_index = args
    rng = np.random.default_rng(seed)
    pdf = permute_bars(df, rng, start_index)
    return max(sweep_pf(pdf, name, costs).values())


def permutation_test(df: pd.DataFrame, name: str, costs: Costs, n_perm: int = 1000,
                     seed: int = 12345, workers: int | None = None,
                     real_best: float | None = None, progress=None) -> dict:
    if real_best is None:
        real_best = max(sweep_pf(df, name, costs).values())
    workers = workers or max(1, (os.cpu_count() or 2) - 1)
    seeds = np.random.SeedSequence(seed).generate_state(n_perm)
    jobs = [(df, name, costs, int(s), 0) for s in seeds]
    perm = []
    if workers == 1:
        for i, j in enumerate(jobs):
            perm.append(_perm_worker(j))
            if progress and i % 50 == 0:
                progress(i, n_perm)
    else:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            for i, v in enumerate(ex.map(_perm_worker, jobs, chunksize=8)):
                perm.append(v)
                if progress and i % 50 == 0:
                    progress(i, n_perm)
    perm = np.array(perm)
    beats = int(np.sum(perm >= real_best))
    return {"real_best_pf": round(float(real_best), 4), "n_perm": n_perm, "beats": beats,
            "p_value": round((beats + 1) / (n_perm + 1), 5),
            "perm_pf": [round(float(v), 4) for v in perm]}


# Hranice brány 2. Zpřísněno 2026-12-06 z 1 % na 0,5 % kvůli počtu testů (viz docs/research.md).
# S 1000 permutacemi projde jen p = (beats+1)/1001, tj. nejvýš 4 permutace lepší než skutečnost.
GATE2_ALPHA = 0.005


# Potvrzení brány 2 (od 2026-12-13, viz docs/research.md): kdo projde 1000 permutacemi,
# přepočítá se s 10 000 permutacemi (jiný seed) a musí mít p < 1 % / N, kde N je počet
# unikátních dvojic strategie × symbol, které laboratoř kdy testovala (Bonferroni).
GATE2_CONFIRM_PERMS = 10_000
GATE2_CONFIRM_SEED = 67890
GATE2_FAMILY_ALPHA = 0.01


def gate2(df: pd.DataFrame, name: str, costs: Costs, n_perm: int = 1000,
          alpha: float = GATE2_ALPHA, n_tests: int | None = None,
          confirm_perms: int = GATE2_CONFIRM_PERMS, **kw) -> GateResult:
    """n_tests=None -> jen první krok (1000 permutací) bez potvrzení."""
    res = permutation_test(df, name, costs, n_perm=n_perm, **kw)
    ok = res["p_value"] < alpha
    msg = (f"{res['beats']} z {n_perm} náhodných řad dosáhlo stejného nebo lepšího PF "
           f"→ p = {res['p_value']:.3%} ({'<' if ok else '≥'} {alpha:.1%}).")
    if not ok:
        msg += " Stejnou 'výhodu' najde i v šumu."
    elif n_tests is not None:
        a2 = GATE2_FAMILY_ALPHA / max(int(n_tests), 1)
        kw2 = {k: v for k, v in kw.items() if k != "seed"}
        c = permutation_test(df, name, costs, n_perm=confirm_perms, seed=GATE2_CONFIRM_SEED, **kw2)
        ok = c["p_value"] < a2
        res["confirm"] = {"n_perm": confirm_perms, "beats": c["beats"], "p_value": c["p_value"],
                          "alpha": a2, "n_tests": int(n_tests), "passed": ok}
        msg += (f" Potvrzení: {c['beats']} z {confirm_perms} → p = {c['p_value']:.3%} "
                f"({'<' if ok else '≥'} 1 % / {int(n_tests)} testů = {a2:.3%}).")
        if not ok:
            msg += " Po korekci na počet testů neprošla."
    return GateResult("gate2", ok, msg, res)


# ------------------------------------------------------------------ Brána 3 – walk-forward
@dataclass
class WFRules:
    step_days: float = 30.0       # re-optimalizace každých 30 dní
    min_oos_pf: float = 1.05      # pořád stojí za obchodování?
    alpha_short: float = 0.05     # brána 4, OOS < 2 roky
    alpha_long: float = 0.01      # brána 4, OOS >= 2 roky
    n_perm: int = 200


def walk_forward(df: pd.DataFrame, name: str, costs: Costs, oos_start: int, train_bars: int,
                 test_bars: int) -> dict:
    """Pro každý krok: optimalizace (střed plató) na `train_bars` barech před krokem,
    obchodování dalších `test_bars` barů se zvolenými parametry. Vrací OOS pozice a výsledky."""
    st = S.get(name)
    n = len(df)
    pos_oos = np.zeros(n - oos_start)
    steps = []
    s = oos_start
    while s < n:
        e = min(s + test_bars, n)
        train = df.iloc[s - train_bars:s].reset_index(drop=True)
        pc = plateau_choice(name, sweep_pf(train, name, costs))
        params = pc["chosen_params"]
        window = df.iloc[s - train_bars:e].reset_index(drop=True)  # historie kvůli warmupu
        pos = st["signals"](window, **params)
        pos_oos[s - oos_start:e - oos_start] = pos[train_bars:]
        steps.append({"from": str(df["time"].iloc[s])[:10], "params": params,
                      "train_pf": pc["chosen_pf"]})
        s = e
    oos = df.iloc[oos_start:].reset_index(drop=True)
    close = oos["close"].to_numpy()
    fund = funding_of(oos)
    r = bar_returns(close, pos_oos, costs, fund)
    return {"pf": profit_factor(r), "positions": pos_oos, "steps": steps,
            "metrics_close": close, "funding": fund}


def _bpd(df: pd.DataFrame) -> float:
    return pd.Timedelta(days=1) / (df["time"].iloc[1] - df["time"].iloc[0])


def gate3(df: pd.DataFrame, name: str, costs: Costs, interval: str, oos_start: int,
          train_bars: int, rules: WFRules = WFRules()) -> tuple[GateResult, dict]:
    test_bars = max(1, int(round(rules.step_days * _bpd(df))))
    wf = walk_forward(df, name, costs, oos_start, train_bars, test_bars)
    met = metrics(wf["metrics_close"], wf["positions"], costs, interval, wf["funding"])
    oos_days = (df["time"].iloc[-1] - df["time"].iloc[oos_start]).days
    det = {"oos_pf": round(wf["pf"], 4), "oos_days": oos_days, "steps": wf["steps"],
           "metrics": met, "oos_from": str(df["time"].iloc[oos_start])[:10]}
    ok = wf["pf"] >= rules.min_oos_pf and met["total_return_pct"] > 0
    msg = (f"Walk-forward za {oos_days} dní ({len(wf['steps'])} re-optimalizací): PF {wf['pf']:.3f}, "
           f"výnos {met['total_return_pct']:.1f} %, DD {met['max_drawdown_pct']:.1f} %.")
    msg += " Pořád stojí za obchodování." if ok else f" Pod hranicí (PF ≥ {rules.min_oos_pf} a kladný výnos)."
    return GateResult("gate3", ok, msg, det), wf


# ------------------------------------------------------------------ Brána 4 – WF permutace
def _wf_perm_worker(args) -> float:
    df, name, costs, seed, oos_start, train_bars, test_bars = args
    pdf = permute_bars(df, np.random.default_rng(seed), start_index=oos_start)
    return walk_forward(pdf, name, costs, oos_start, train_bars, test_bars)["pf"]


def gate4(df: pd.DataFrame, name: str, costs: Costs, oos_start: int, train_bars: int,
          real_pf: float, rules: WFRules = WFRules(), seed: int = 777,
          workers: int | None = None) -> GateResult:
    test_bars = max(1, int(round(rules.step_days * _bpd(df))))
    oos_days = (df["time"].iloc[-1] - df["time"].iloc[oos_start]).days
    alpha = rules.alpha_long if oos_days >= 730 else rules.alpha_short
    seeds = np.random.SeedSequence(seed).generate_state(rules.n_perm)
    jobs = [(df, name, costs, int(s), oos_start, train_bars, test_bars) for s in seeds]
    workers = workers or max(1, (os.cpu_count() or 2) - 1)
    if workers == 1:
        perm = [_wf_perm_worker(j) for j in jobs]
    else:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            perm = list(ex.map(_wf_perm_worker, jobs, chunksize=4))
    perm = np.array(perm)
    beats = int(np.sum(perm >= real_pf))
    p = (beats + 1) / (rules.n_perm + 1)
    ok = p < alpha
    msg = (f"{beats} z {rules.n_perm} permutací chráněného období dalo stejný nebo lepší walk-forward "
           f"→ p = {p:.3%} ({'<' if ok else '≥'} {alpha:.0%} pro {oos_days / 365.25:.1f} roku OOS).")
    if not ok:
        msg += " Výsledek walk-forwardu se nedá odlišit od štěstí."
    return GateResult("gate4", ok, msg, {"real_best_pf": round(real_pf, 4), "n_perm": rules.n_perm,
                                         "beats": beats, "p_value": round(p, 5), "alpha": alpha,
                                         "perm_pf": [round(float(v), 4) for v in perm]})
