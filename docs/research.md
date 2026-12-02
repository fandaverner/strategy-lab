# Deník výzkumu

Sem research lead každý týden zapíše: co přečetl v deníku testů, jaké nápady přidal a proč,
co vyřadil, a kolik testů celkem už proběhlo (počet řádků v `results/log.jsonl` je počet
všech testů strategie × symbol; čím víc testů, tím víc falešných "výher" je čistou náhodou
k čekání).

## 2026-12-02 – výchozí stav (Fanda + Claude)

**Přidáno:** `ema_cross`, `donchian`, `trend_vol`, `liq_reversion`, `funding_contrarian`.

**Výsledky (BTC, ETH, SOL · 4h · s fundingem):** nic neprošlo bránou 2.
- Trendové strategie: PF ve vývojovém okně 1.04–1.08, funding stojí 8–22 % kapitálu za 4 roky.
- `funding_contrarian` prošel bránou 1 na BTC i ETH, permutace p > 70 % → šum.
- `liq_reversion` vypadal na posledních 4 letech slibně (PF 1.16–1.43), na starším
  vývojovém okně PF 0.88–0.94 → typický příklad, proč chráněné období.

**Poučení:** jednoduchá cenová pravidla na BTC/ETH/SOL 4h nestačí. Hledat výhody s jasnou
protistranou, ideálně kombinace ceny a fundingu.
