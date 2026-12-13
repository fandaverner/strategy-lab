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

## 2026-12-13 – týdenní revize (research lead)

**Deník testů za týden (běhy 7.–13. 12., 7 nocí × 7 strategií × 3 symboly = 147 řádků):**
nic neprošlo bránou 2, brány 3–4 tedy opět ani jednou neběžely.
- `trend_vol` – jediný, kdo se přiblížil: BTC 10. 12. prošel bránou 1 (PF 1.10 ve středu
  plató, lookback 200, vol_q 0.5) a v bráně 2 dostal **p = 7,1 %** (limit 0,5 %). Hned další
  noci spadl zpět na 1.097 → 1.074 → 1.071, jak se vývojové okno posunulo o pár dní.
  Takové kolísání ukazuje, že výsledek leží na hraně a není robustní. ETH 1.087–1.093,
  SOL 1.058–1.065.
- `trend_uncrowded` (nový minulý týden): BTC 1.084–1.094, ETH 1.046–1.057, SOL 1.049–1.060,
  ani jednou přes 1.10. Funding filtr trend proti čistému `trend_vol` nezlepšil.
- `sweep_absorption` (nový minulý týden): BTC 1.059 (33 obchodů), ETH 0.94–0.95,
  SOL buď jen 8 % ziskové mřížky, nebo 1.05. Pohlcený průraz s objemem na 4h nefunguje.
- `funding_contrarian`: BTC/ETH projdou bránou 1 skoro každou noc, ale p = 0.61–0.68
  (za celou historii nejlépe 0.48). Plató vždy volí `window = 3`, tedy okraj mřížky.
  SOL 7–8 obchodů.
- `liq_reversion`: ETH 10.–12. 12. prošel bránou 1 (PF 1.17), p = 0.64–0.65. Jinak
  BTC/SOL jen 26–36 % ziskové mřížky, ETH pod 30 obchodů.
- `ema_cross` 1.05–1.08, `donchian` 1.04–1.07: beze změny, ani jednou přes bránu 1.

**Vyřazeno (`"active": False`, kód zůstává):** `ema_cross`, `donchian` (11 nocí, brána 1
nikdy), `liq_reversion`, `funding_contrarian` (11 nocí, bránou 1 prošly jen s p > 20 %),
`trend_uncrowded`, `sweep_absorption` (7 nocí, brána 1 nikdy; `trend_uncrowded` byl na BTC
blízko, 1.094, ale pravidlo je pravidlo a dodatečné ladění k by bylo hledání na míru).
**Ponechán:** `trend_vol` – bránou 1 prošel s p = 7,1 % < 20 %, takže pravidlo vyřazení
nesplňuje. Bránou 2 neprošel, nic víc to neznamená.

**Poučení:** po 2 týdnech platí, že (a) trendová rodina na BTC/ETH/SOL 4h končí na PF
~1.05–1.10, tedy v pásmu, kterého dosáhne i šum; (b) funding sám ani jako filtr nepřinesl
nic odlišitelného od šumu; (c) jediný výsledek s p < 20 % je `trend_vol` s hypotézou
„chování trhu závisí na režimu volatility“. Tento týden proto testuji druhou polovinu té
hypotézy a jeden úplně jiný zdroj výhody (kalendář), který žádná dosavadní strategie nepoužívá.

**Nové nápady (přidány 2026-12-13):**
1. `vol_reversion` – doplněk `trend_vol`: jen když je realizovaná volatilita vysoko
   (percentil za rok > `vol_q`), obchod proti odchylce od EMA(`lookback`): nad EMA short,
   pod EMA long; v klidu flat. Mřížka lookback 6–72 × vol_q 0.5–0.95 (8 × 8).
   *Proč:* `trend_vol` stojí na tvrzení, že ve vysoké volatilitě cenu jen přehazují likvidace.
   Pokud je to pravda, mělo by se ve vysoké volatilitě dát vydělat na návratu – a to je
   falzifikovatelný test téže hypotézy. Když neprojde ani tohle, je to další důvod věřit,
   že p = 7 % u `trend_vol` byla náhoda. Liší se od `liq_reversion` tím, že nesází na
   jednotlivou událost (z > k), ale na celý režim. *Protistrana:* likvidovaní a stopovaní,
   kteří v panice prodávají / kupují za každou cenu, a ten, kdo jim likviditu dodá, dostane
   zaplaceno.
2. `weekend_reversal` – při close posledního nedělního baru (Po 00:00 UTC) změří víkendový
   pohyb So 00:00 → Po 00:00 v násobcích obvyklé 2denní volatility (90 dní); je-li |z| > `k`,
   obchoduje proti němu na `hold` barů. Mřížka k 0–1.4 × hold 1–18 barů (8 × 8).
   *Proč:* o víkendu chybí institucionální likvidita (CME futures a ETF stojí), kniha je
   tenká a pohyb dělá hlavně pákový retail; v pondělí se vrací velcí hráči a přestřelení
   se mohou opravit. První strategie, která používá sloupec `time`. *Protistrana:* víkendoví
   honiči pohybu, kteří kupují / prodávají v tenké knize. *Slabiny:* nanejvýš ~1 obchod
   týdně (~200 za vývojové okno, při vyšším k desítky), takže statistická síla je malá.
   *Metodická poznámka:* permutace míchají ceny, čas zůstává – brána 2 tedy testuje přesně
   to, zda záleží na tom, že pohyb proběhl o víkendu.

Ověření (jen syntetická data, na skutečných datech nespouštěno): shoda `signals` vs
`fast_signals` na celé mřížce (2 seedy), pozice jen ±1/0, test pohledu do budoucnosti –
zkrácení dat (i o jediný bar) ani náhodné přepsání budoucích barů nemění minulé pozice;
vstupy `weekend_reversal` padají na bar 20:00 v neděli (close Po 00:00). `python -m lab demo
--perms 50 --wf-perms 20` doběhl bez chyb; nové strategie prošly bránami i v samostatném
syntetickém běhu bez chyb. Kalibrace na čistém šumu: obě nové strategie na jedné ze dvou
náhodných řad prošly bránou 1 (PF 1.21–1.22) a zastavila je až brána 2 (p 0.18 a 0.45) –
další připomínka, že brána 1 sama nic nedokazuje. Na základě syntetiky jsem jen zúžil
mřížku k u `weekend_reversal` (původně do 2.0, při vysokém k padalo pod 30 obchodů).

**Počet testů:** 213 řádků v `log.jsonl` (strategie × symbol × noc), 21 unikátních dvojic
strategie × symbol, **9 různých strategií** v registru za celou dobu (7 testovaných + 2 nové).
Aktivní od dnešní noci 3 strategie → 9 řádků za noc, celkem 27 dvojic.
**Varování:** jsme dávno za hranicí ~100 testů. Brána 2 už je od 6. 12. na p < 0,5 %, ale při
27 dvojicích čekáme i tak zhruba 27 × 0,005 ≈ 0,13 falešné výhry v bráně 2 na jedno „kolo“
nezávislých nápadů – a opakované noční testy téhož nápadu dávají šanci navíc, protože
stačí jedna šťastná noc (viz `trend_vol` 10. 12.). Doporučení pro Fandu: rozhodnout, zda
strategie musí projít bránou 2 **ve dvou po sobě jdoucích nocích**, nebo zda se kandidát,
který bránou 2 projde, přepočítá s 5000 permutacemi a hranicí podle počtu dvojic
(Bonferroni 1 % / 27 ≈ 0,04 %).

### 2026-12-13 – rozhodnutí: potvrzení brány 2 s korekcí na počet testů

Fanda rozhodnutí nechal na research leadovi. Od dnešní noci platí pro bránu 2 dva kroky:
1. Beze změny: 1000 permutací, p < 0,5 %.
2. **Nově, jen pro kandidáty z kroku 1:** přepočet s **10 000 permutacemi** (jiný seed) a hranice
   **p < 1 % / N**, kde N je počet unikátních dvojic strategie × symbol, které laboratoř kdy
   testovala, včetně aktuální dávky (Bonferroni). Dnes N = 27 → hranice ≈ 0,037 %, tedy nejvýš
   2 z 10 000 zamíchaných řad smí dosáhnout stejného nebo lepšího PF. Teprve pak se otevře
   chráněné období (brány 3–4).

- Proč ne „dvě noci po sobě“: data dvou sousedních nocí se překrývají z ~99,9 %, takže by
  druhá noc byla skoro stejný test. Proti mnoha testům by to nechránilo.
- Proč počítat dvojice, ne řádky: opakované noční testy téhož nápadu nejsou nezávislé pokusy.
  Šťastnou noc zachytí přepočet s novým seedem a 10× víc permutacemi. Volba stupně volnosti
  (mřížka parametrů) se už teď započítává tím, že permutační test optimalizuje celou mřížku.
- N roste s každým novým nápadem (dnes 27, ~6 za týden), hranice se tím postupně zpřísňuje.
  To je záměr: každý další pokus snižuje důvěru v jednotlivou výhru. Při N > 50 bude
  hranice pod 0,02 % a 10 000 permutací může začít být málo (nejnižší možné p je ≈ 0,01 %).
- Proč teď: nikdo zatím bránou 2 neprošel (nejlépe p = 7,1 %), změna tedy žádný výsledek
  nepřepisuje.
- Implementace: `gate2(..., n_tests=...)` ve `lab/validation.py`, N počítá
  `runner.n_tested_pairs()` z `results/log.jsonl`. Do deníku přibylo pole `p_value_confirm`.
  Ověřeno na syntetickém umělém trendu: při N = 1 potvrzení projde, při N = 27 a pouhých
  500 permutacích správně neprojde. Demo doběhlo.
