# Strategy Lab – 4 validační brány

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
| **Brána 2**: permutační test s re-optimalizací, p < 0,5 % (do 6. 12. 2026 1 %); kandidát se potvrzuje 10 000 permutacemi s p < 1 % / počet testovaných dvojic (od 13. 12. 2026) | `lab/validation.py` |
| **Brána 3**: walk-forward, re-optimalizace každých 30 dní | `lab/validation.py` |
| **Brána 4**: permutace chráněného období, 200× celý walk-forward | `lab/validation.py` |
| Deník všech testů `results/log.jsonl` + HTML dashboard | `lab/runner.py`, `lab/report.py` |
| MCP server (7 nástrojů) | `lab/mcp_server.py` |

## Protokol (kvůli tomu, aby se "neviděná" data neopotřebovala)

```
|<------- vývojové okno 4 roky ------->|<--- chráněné období 2 roky --->|
  brána 1: sweep + plató                 brána 3: walk-forward
  brána 2: 1000 permutací, p < 0,5 %     brána 4: 200 permutací, p < 1 % (2+ roky OOS)
  + potvrzení: 10 000 permutací, p < 1 % / N testovaných dvojic
```
- Brány 1–2 chráněné období nikdy nevidí.
- Walk-forward: každých 30 dní se strategie znovu optimalizuje (střed plató) na posledních
  4 letech a obchoduje dalších 30 dní. Projde, když PF ≥ 1.05 a výnos > 0.
- Brána 4 zamíchá jen data po začátku chráněného období a celý walk-forward zopakuje 200×.
  Limit p: 5 % při OOS < 2 roky, 1 % při 2+ letech.
- Potřeba ~6.5 roku dat (stahuje se automaticky); má-li coin kratší historii, zkrátí se
  vývojové okno (min. 2 roky).
- Pozor: chráněné období se opotřebuje i tím, že na něm opakovaně zkoušíš nové nápady
  a necháš si jen ty, které prošly. Deník `log.jsonl` ukazuje, kolik testů už proběhlo.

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

Rychlejší zkušební běh: `--perms 200 --wf-perms 50` (pak ale brána 4 nemůže projít –
nejnižší možné p je 1/51). Výchozí je 1000 + 200 permutací.

## Noční běh

`nightly.bat` stáhne nová data a spustí brány. V Plánovači úloh (Task Scheduler):
*Vytvořit základní úlohu → Denně 21:00 → Spustit program → `C:\strategy-lab\nightly.bat`*.

## Online: GitHub Actions + GitHub Pages

Workflow `.github/workflows/nightly.yml` běží každý den ve 20:00 UTC (21:00 v zimě v Praze):
stáhne nová data, projede všechny 4 brány, uloží data a deník zpět do repozitáře a zveřejní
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
| `vol_reversion` | ve vysoké volatilitě obchod proti odchylce od EMA | likvidovaní přestřelují cenu |
| `weekend_reversal` | v pondělí 00:00 UTC proti extrémnímu víkendovému pohybu | víkendoví honiči pohybu v tenké knize |
| `month_turn` | long kolem přelomu měsíce (`pre_days` před, `hold_days` celkem) | mechaničtí měsíční nákupčí (výplaty, DCA, rebalancování) platí cenový dopad |
| `volume_attention` | po neobvyklém denním objemu (z > k) long na `hold` barů | pozdní kupci tažení pozorností |
| `funding_settlement` | hned po výplatě fundingu (00/08/16 UTC) při extrémní sazbě (z > k) se stranou, která platí, na `hold` barů | uhýbači fundingu, kteří před výplatou zavřou a po ní se vrátí |
| `volume_reversal` | po dni s neobvyklým objemem (z > k) proti dennímu pohybu na `hold` barů | nucení prodávající/kupující platí za likviditu |

Vyřazené strategie (`"active": False`) zůstávají v kódu, noční běh je přeskakuje – viz `docs/research.md`.

## Omezení
- Slippage je pevná sazba (2 bps), ne z order booku.
- Archiv data.binance.vision má funding jen po celých měsících – na GitHubu tak může chybět
  aktuální měsíc (náklad se nepočítá, signál bere poslední známou hodnotu).
- Bez páky; výnosy se složeně reinvestují.
- I po všech 4 branách je dalším krokem paper trading (2 týdny+), ne skutečné peníze.
- Není to finanční poradenství a backtest nezaručuje budoucí výsledky.
