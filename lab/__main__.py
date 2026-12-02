"""CLI:
  python -m lab update --symbols BTCUSDT ETHUSDT SOLUSDT --interval 4h
  python -m lab run    --symbols BTCUSDT ETHUSDT SOLUSDT --strategies ema_cross donchian
  python -m lab nightly          # update + run se standardním nastavením (pro Plánovač úloh)
  python -m lab demo             # ukázka na syntetických datech, bez internetu
  python -m lab site             # sestaví web pro GitHub Pages do site/
"""
from __future__ import annotations

import argparse
import json
import sys

from . import data as D
from . import runner


def _p(msg, *a):
    print(msg if not a else f"  permutace {msg}/{a[0]}", flush=True)


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):  # Windows konzole / přesměrování do logu
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    ap = argparse.ArgumentParser(prog="lab")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("update", "run", "nightly"):
        p = sub.add_parser(name)
        p.add_argument("--symbols", nargs="+", default=["BTCUSDT", "ETHUSDT", "SOLUSDT"])
        p.add_argument("--interval", default="4h")
        p.add_argument("--market", default="futures", choices=["futures", "spot"])
        p.add_argument("--years", type=float, default=4.0)
        p.add_argument("--strategies", nargs="+", default=["all"])
        p.add_argument("--perms", type=int, default=1000)
        p.add_argument("--wf-perms", type=int, default=200)
        p.add_argument("--oos-years", type=float, default=2.0)
        p.add_argument("--workers", type=int, default=None)
        p.add_argument("--source", default="auto", choices=["auto", "api", "vision"])
    sub.add_parser("site")
    d = sub.add_parser("demo")
    d.add_argument("--perms", type=int, default=1000)
    d.add_argument("--wf-perms", type=int, default=200)
    d.add_argument("--workers", type=int, default=None)
    a = ap.parse_args(argv)

    if a.cmd in ("update", "nightly"):
        for s in a.symbols:
            print("stahuji", s, json.dumps(D.update_data(s, a.interval, a.market, years=a.years + a.oos_years + 0.5, source=a.source)))
            if a.market == "futures":
                print("funding", s, json.dumps(D.update_funding(s, years=a.years + a.oos_years + 0.5, source=a.source)))
    if a.cmd in ("run", "nightly"):
        if a.strategies == ["all"]:
            from .strategies import STRATEGIES
            a.strategies = [k for k, v in STRATEGIES.items() if v.get("active", True)]
        jobs = [{"symbol": s, "interval": a.interval, "market": a.market, "strategy": st}
                for s in a.symbols for st in a.strategies]
        out = runner.run_batch(jobs, years=a.years, n_perm=a.perms, workers=a.workers, progress=_p,
                               oos_years=a.oos_years, wf_perms=a.wf_perms)
        print(json.dumps(out, ensure_ascii=False, indent=1))
    if a.cmd == "site":
        from .site import build
        print("Web:", build())
    if a.cmd == "demo":
        # NÁHODA-B je vybraná řada, na které EMA crossover projde bránou 1 čistě štěstím
        n6 = 13149  # 6 let 4h svíček: 4 roky vývoj + 2 roky chráněné období
        frames = {"NÁHODA-A": D.synthetic(n6, seed=7, momentum=0.0),
                  "NÁHODA-B": D.synthetic(n6, seed=34, momentum=0.0),
                  "UMĚLÝ-TREND": D.synthetic(n6, seed=11, momentum=0.02)}
        jobs = [{"symbol": s, "interval": "4h", "strategy": st}
                for s in frames for st in ("ema_cross", "donchian", "trend_vol", "liq_reversion",
                                           "funding_contrarian")]
        out = runner.run_batch(jobs, n_perm=a.perms, synthetic_frames=frames,
                               out_name="demo.html", workers=a.workers, progress=_p,
                               wf_perms=a.wf_perms)
        print(json.dumps(out["summary"], ensure_ascii=False, indent=1))
        print("Dashboard:", out["dashboard"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
