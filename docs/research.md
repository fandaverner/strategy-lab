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

## 2026-12-06 – týdenní revize (research lead)

**Deník testů za týden (běhy 2. 12. ×2, 3. 12., 5. 12., 6. 12.; 4. 12. běh v deníku chybí):**
nic neprošlo bránou 2, brány 3–4 tedy ani jednou neběžely. Všech 5 strategií × 3 symboly.
- `ema_cross`, `donchian`: stabilně PF ve středu plató 1.04–1.08 → „průměrné“ v bráně 1.
- `trend_vol`: nejblíž hranici – BTC 1.093 → 1.097 → 1.097, ETH 1.088–1.090 (limit 1.10).
  Pozor: i kdyby hranici přelezl, je to stejná trendová rodina, jejíž permutační test
  zatím nikdy neběžel; malé zlepšení přičítám přibývajícím datům, ne výhodě.
- `liq_reversion`: BTC/SOL zisková jen 25–35 % mřížky, ETH málo obchodů (24 < 30).
- `funding_contrarian`: BTC a ETH každou noc projdou bránou 1 (PF 1.11–1.24), ale
  permutace p = 0.58–0.68 → šum, potvrzuje poučení z 2. 12. SOL jen 7 obchodů.
- Kalibrace na syntetické náhodě (bez skutečných dat): nová trendová strategie dosáhla na
  čistém šumu PF 1.08 ve středu plató – tedy přesně pásma, kde leží skutečné trendové
  výsledky. Skutečná trendová čísla se od šumu zatím neodlišují.

**Vyřazeno:** nic. Žádná strategie zatím nemá 7 nocí v registru (přidány 2. 12., zatím
4 noční data). Kandidáti na vyřazení příští týden, pokud se nic nezmění: `ema_cross`,
`donchian`, `liq_reversion`. `funding_contrarian` prošel bránou 1, ale s p > 20 % – také
kandidát. `trend_vol` posoudit podle toho, zda překročí 1.10.

**Nové nápady (přidány 2026-12-06):**
1. `trend_uncrowded` – momentum (znaménko výnosu za `lookback` barů), ale long jen když
   z-skóre 3denního průměru fundingu < `k`, short jen když > −`k`, jinak flat.
   *Proč:* navazuje na obě poučení – čisté trendy mají PF ~1.07 a platí 8–22 % kapitálu na
   fundingu, čistý funding je šum. Kombinace by měla vystupovat z trendu právě ve fázi,
   kdy je přeplněný a drahý. *Protistrana:* pozdní přepákovaní následovníci, kteří platí
   funding a končí v likvidaci. Mřížka 10 × 10 (k = 3 ≈ čisté momentum jako kontrola).
2. `sweep_absorption` – bar prorazí 30barové minimum (maximum), ale zavře zpět uvnitř
   rozsahu, a objem baru má z-skóre (vůči 30 dnům) > `k` → long (short) na `hold` barů.
   *Proč:* první strategie s objemem; opak `donchian` (ten sází na průraz, tohle na
   falešný průraz s pohlcením). *Protistrana:* vystopovaní a likvidovaní za viditelnou
   úrovní a ti, kdo naskočili na průraz. Mřížka 9 × 8.
   *Metodická poznámka:* permutace míchají jen ceny, objem (a funding) zůstává na místě.
   Brána 2 tedy testuje, zda záleží na vztahu objem ↔ cena – to je pro tento nápad správná
   nulová hypotéza, ale stojí za vědomí.

Ověření: `python -m lab demo --perms 50 --wf-perms 20` doběhl; shoda `signals` vs
`fast_signals` na celé mřížce a test pohledu do budoucnosti (zkrácení dat o bar nemění
minulé pozice) na syntetických datech prošly. Na skutečných datech nové strategie
nespouštěny – poprvé je uvidí noční běh.

**Počet testů:** 66 řádků v `log.jsonl` (strategie × symbol × běh), 5 různých strategií
v registru doposud, nově 7. Pozn.: opakované noční testy stejné strategie nejsou nezávislé
pokusy (data se liší o jeden den), skutečný počet „nápadů“ je 5 × 3 = 15 dvojic. Při
7 aktivních strategiích přibude ~21 řádků za noc, takže hranice ~100 testů padne během
dvou nocí. Doporučení pro Fandu: rozhodnout, jak počítat testy (řádky vs. unikátní
strategie × symbol) a zvážit přísnější p v bráně 2 (např. 0.5 % nebo Bonferroni podle
počtu unikátních dvojic), než některá strategie bránou 2 projde.

**Provozní poznámka:** `python -m lab demo` zapisuje syntetické výsledky do
`results/log.jsonl` a `results/latest.html` – při ověřování jsem je musel vrátit.
Stálo by za to, aby demo psalo do vlastního deníku.

### 2026-12-06 – rozhodnutí: brána 2 zpřísněna na p < 0,5 %

Fanda rozhodnutí nechal na research leadovi. Hranice brány 2 je od teď **p < 0,5 %**
(`GATE2_ALPHA` ve `lab/validation.py`). Strategie tedy projde, jen když z 1000 permutací
dosáhnou stejného nebo lepšího PF nejvýš 4 náhodné řady (dřív 9).
- Proč ne Bonferroni: 1 % / 15 dvojic ≈ 0,07 % je pod rozlišením 1000 permutací (nejnižší
  možné p je 1/1001 ≈ 0,1 %). Bonferroni by vyžadoval víc permutací a delší noční běh.
- Proč teď: nic se hranici nepřiblížilo (nejlepší p v bráně 2 je zatím 48 %), takže změna
  žádný výsledek nepřepisuje a není ušitá na míru konkrétní strategii.
- Brána 4 zůstává na 1 % (při 200 permutacích je nejnižší možné p 0,5 %, přísnější hranice
  by byla nesplnitelná). Hlavní ochranou proti opotřebení chráněného období zůstává to, že
  se na něj dostane jen to, co projde bránou 2.
- Zpětně: starší záznamy v `log.jsonl` mají p v textu porovnané s 1 %, na verdiktech to nic
  nemění (žádný neprošel).

Současně: `python -m lab demo` (syntetická data) teď zapisuje do `results/log_demo.jsonl`
(není v gitu) a nepřepisuje `results/latest.html`.
