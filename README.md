# Strategy Lab – brány 1 a 2

Vlastní deterministická laboratoř pro testování obchodních strategií. Model (Claude, AgentOS, …)
plánuje a rozhoduje, **všechna čísla počítá tento kód**. Laboratoř nemá přístup k žádnému
burzovnímu účtu, jen stahuje veřejná data.

## Co umí (verze 0.1)

| Část | Soubor |
|---|---|
| Stažení a cache svíček z veřejného API Binance (futures/spot) | `lab/data.py` |
| Engine: výnos po barech `pozice × ln(close[t+1]/close[t])`, poplatky + slippage | `lab/engine.py` |
| Strategie: `ema_cross`, `donchian`, `trend_vol`, `liq_reversion`, `funding_contrarian` | `lab/strategies.py` |
| Funding rate perpetuálů: náklad u všech strategií + signál | `lab/data.py`, `lab/engine.py` |
| Barové permutace (mezery a vnitro-barové pohyby míchané zvlášť) | `lab/permutation.py` |
| **Brána 1**: sweep mřížky, plató, „podezřele dokonalé“ | `lab/validation.py` |
| **Brána 2**: permutační test s re-optimalizací, p < 1 % | `lab/validation.py` |
| Deník všech testů `results/log.jsonl` + HTML dashboard | `lab/runner.py`, `lab/report.py` |
| MCP server (7 nástrojů) | `lab/mcp_server.py` |

Brány 3 a 4 (walk-forward a walk-forward permutace) jsou další krok.

## Instalace (Windows)

1. Python 3.11+ z python.org (při instalaci zaškrtni „Add to PATH“).
2. Rozbal složku třeba do `C:\strategy-lab` a v ní spusť:
   ```
   pip install -r requirements.txt
   ```
3. Ověř, že vše běží (bez internetu, syntetická data):
   ```
   python -m lab demo
   ```
   Otevři `results\demo.html`.

## Skutečná data

```
python -m lab update --symbols BTCUSDT ETHUSDT SOLUSDT --interval 4h
python -m lab run    --symbols BTCUSDT ETHUSDT SOLUSDT --strategies ema_cross donchian
```
Dashboard: `results\latest.html`, deník: `results\log.jsonl`.

Rychlejší zkušební běh: `--perms 200`. Výchozí je 1000 permutací (na 4 jádrech zhruba minuta na strategii).

## Noční běh

`nightly.bat` stáhne nová data a spustí brány. V Plánovači úloh (Task Scheduler):
*Vytvořit základní úlohu → Denně 21:00 → Spustit program → `C:\strategy-lab\nightly.bat`*.

## Online: GitHub Actions + GitHub Pages

Workflow `.github/workflows/nightly.yml` běží každý den ve 20:00 UTC (21:00 v zimě v Praze):
stáhne nová data, projede brány 1–2, uloží data a deník zpět do repozitáře a zveřejní
dashboard na `https://<uživatel>.github.io/strategy-lab/` (archiv posledních 30 běhů).

- Ruční spuštění: záložka **Actions → Noční běh laboratoře → Run workflow**.
- Servery GitHubu jsou v USA, kde je API Binance blokované – laboratoř proto automaticky
  přepne na veřejný archiv `data.binance.vision`.
- Když běh selže, GitHub ti pošle e-mail.

## Připojení přes MCP

Server běží přes stdio: `python -m lab.mcp_server` (spouštěj ze složky projektu).

**Claude Code:**
```
claude mcp add strategy-lab -- python -m lab.mcp_server
```
(spusť ve složce `C:\strategy-lab`)

**Claude Desktop** – `claude_desktop_config.json`:
```json
{
  "mcpServers": {
    "strategy-lab": {
      "command": "python",
      "args": ["-m", "lab.mcp_server"],
      "cwd": "C:\\strategy-lab"
    }
  }
}
```
Pokud tvoje verze `cwd` nepodporuje, použij `"command": "C:\\strategy-lab\\mcp.bat"`.

**AgentOS:** přidej v jeho nastavení MCP serverů stdio server s příkazem
`C:\strategy-lab\mcp.bat`. Cron úlohu (`agentos cron`) pak nastav na prompt typu
„spusť run_gates pro BTCUSDT, ETHUSDT, SOLUSDT a pošli mi souhrn“.
AgentOS na Windows nemá sandbox – spouštěj ho ve WSL nebo Dockeru a nedávej mu
burzovní API klíče.

### Nástroje MCP
- `list_strategies` – strategie, mřížky, popis výhody
- `update_data` – stáhne / doplní svíčky
- `backtest` – jeden backtest s danými parametry
- `gate1_sweep` – brána 1
- `gate2_permutation` – brána 2
- `run_gates` – celý běh + dashboard
- `read_log` – posledních N záznamů z deníku

## Přidání nové strategie

V `lab/strategies.py` napiš funkci `signals(df, a, b) -> pole pozic (+1/-1/0)`, pozice
v baru *t* smí vycházet jen z dat do close *t*. Přidej záznam do `STRATEGIES` s mřížkou
dvou parametrů a jednou větou o výhodě (kdo na druhé straně prodělává).
Volitelně `precompute` + `fast_signals` pro rychlejší permutace.

## Pravidla brány 1 (lze upravit v `Gate1Rules`)
- PF ve středu plató ≥ 1.10
- nejlepší PF ≤ 3.0 (jinak podezření na únik dat)
- okolí nejlepšího bodu drží ≥ 80 % jeho PF
- ≥ 40 % mřížky ziskové
- ≥ 30 uzavřených obchodů

## Strategie
| Název | Logika | Výhoda / kdo prodělává |
|---|---|---|
| `ema_cross` | rychlá EMA nad/pod pomalou | trend; protitrendoví obchodníci |
| `donchian` | průraz N-barového max/min | stopy a likvidace zesilují průraz |
| `trend_vol` | cena nad/pod EMA, jen v klidné volatilitě | v klidu trend táhne pomalý kapitál |
| `liq_reversion` | po extrémním denním pohybu (z > k) obchod proti němu na `hold` barů | likvidovaní prodávají za každou cenu |
| `funding_contrarian` | extrémní průměrný funding → obchod proti přeplněné straně | přepákovaná strana platí a bývá squeeznutá |

## Omezení
- Slippage je pevná sazba (2 bps), ne z order booku.
- Archiv data.binance.vision má funding jen po celých měsících – na GitHubu tak může chybět
  aktuální měsíc (náklad se nepočítá, signál bere poslední známou hodnotu).
- Bez páky; výnosy se složeně reinvestují.
- Všechna čísla jsou in-sample. Teprve brány 3–4 a paper trading řeknou víc.
- Není to finanční poradenství a backtest nezaručuje budoucí výsledky.
