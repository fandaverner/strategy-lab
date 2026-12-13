"""MCP server laboratoře (stdio).

Spuštění:  python -m lab.mcp_server
Model (Claude, AgentOS, …) přes něj plánuje a rozhoduje, ale VŠECHNA čísla
počítá tento deterministický kód. Server nemá žádný přístup k burzovnímu účtu.
"""
from __future__ import annotations

try:  # mcp >= 2
    from mcp.server.mcpserver import MCPServer as _Server
except ImportError:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP as _Server

from . import data as D
from . import runner
from . import strategies as S
from . import validation as V
from .engine import Costs, metrics, funding_of

mcp = _Server("strategy-lab")


def _costs(fee: float | None, slippage: float | None) -> Costs:
    c = Costs()
    if fee is not None:
        c.fee = fee
    if slippage is not None:
        c.slippage = slippage
    return c


@mcp.tool()
def list_strategies() -> list[dict]:
    """Seznam strategií v laboratoři: parametry, mřížka pro sweep a popis výhody."""
    return S.describe()


@mcp.tool()
def update_data(symbol: str = "BTCUSDT", interval: str = "4h", market: str = "futures",
                years: float = 5.0) -> dict:
    """Stáhne nebo doplní svíčky z veřejného API Binance do lokální cache.
    market: 'futures' (USDT-M perpetual) nebo 'spot'."""
    return D.update_data(symbol, interval, market, years)


@mcp.tool()
def update_funding(symbol: str = "BTCUSDT", years: float = 5.0) -> dict:
    """Stáhne historii funding rate pro perpetual (používá se jako náklad i jako signál)."""
    return D.update_funding(symbol, years)


@mcp.tool()
def backtest(strategy: str, params: dict, symbol: str = "BTCUSDT", interval: str = "4h",
             market: str = "futures", years: float = 4.0, fee: float | None = None,
             slippage: float | None = None) -> dict:
    """Jeden deterministický backtest. Vrací výnos, drawdown, PF, Sharpe, obchody, poplatky.
    Poplatek a slippage jsou podíly za stranu (0.00045 = 0.045 %)."""
    df = D.load(symbol, interval, market, years)
    pos = S.get(strategy)["signals"](df, **params)
    return metrics(df["close"].to_numpy(), pos, _costs(fee, slippage), interval, funding_of(df))


def _dev(symbol, interval, market, years, oos_years):
    df = D.load(symbol, interval, market, years + oos_years)
    full, oos_start, _ = runner.split(df, years, oos_years)
    return full.iloc[:oos_start].reset_index(drop=True)


@mcp.tool()
def gate1_sweep(strategy: str, symbol: str = "BTCUSDT", interval: str = "4h",
                market: str = "futures", years: float = 4.0, oos_years: float = 2.0) -> dict:
    """Brána 1 na vývojovém okně (`years` let před chráněným obdobím `oos_years`):
    sweep celé mřížky, kontrola plató a 'podezřelé dokonalosti'."""
    df = _dev(symbol, interval, market, years, oos_years)
    g = V.gate1(df, strategy, Costs(), interval)
    return {"passed": g.passed, "reason": g.reason, **g.details}


@mcp.tool()
def gate2_permutation(strategy: str, symbol: str = "BTCUSDT", interval: str = "4h",
                      market: str = "futures", years: float = 4.0, oos_years: float = 2.0,
                      n_perm: int = 1000, alpha: float = V.GATE2_ALPHA) -> dict:
    """Brána 2 na vývojovém okně: permutační test s re-optimalizací na každé permutaci.
    Trvá desítky sekund až minuty."""
    df = _dev(symbol, interval, market, years, oos_years)
    g = V.gate2(df, strategy, Costs(), n_perm=n_perm, alpha=alpha,
                n_tests=runner.n_tested_pairs("log.jsonl", [{"strategy": strategy, "symbol": symbol, "interval": interval}]))
    d = dict(g.details)
    d.pop("perm_pf", None)
    return {"passed": g.passed, "reason": g.reason, **d}


@mcp.tool()
def run_gates(symbols: list[str], strategies: list[str], interval: str = "4h",
              market: str = "futures", years: float = 4.0, oos_years: float = 2.0,
              n_perm: int = 1000, wf_perms: int = 200) -> dict:
    """Celý běh všech 4 bran pro každou kombinaci symbol × strategie: brány 1–2 na vývojovém
    okně, 3–4 (walk-forward a jeho permutace) na chráněném období. Zápis do results/log.jsonl
    a HTML dashboard. Vrací cestu k dashboardu a souhrn."""
    jobs = [{"symbol": s, "interval": interval, "market": market, "strategy": st}
            for s in symbols for st in strategies]
    return runner.run_batch(jobs, years=years, n_perm=n_perm, oos_years=oos_years,
                            wf_perms=wf_perms)


@mcp.tool()
def read_log(last: int = 50) -> list[dict]:
    """Posledních N záznamů z deníku testů (nápad, verdikt, důvod, p-hodnota)."""
    import json
    p = runner.RESULTS / "log.jsonl"
    if not p.exists():
        return []
    lines = p.read_text(encoding="utf-8").splitlines()[-last:]
    return [json.loads(x) for x in lines]


if __name__ == "__main__":
    mcp.run()
