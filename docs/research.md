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

## 2026-12-20 – týdenní revize (research lead)

**Deník testů za týden (7 nočních běhů zapsaných 14.–19. 12., 3 strategie × 3 symboly = 63 řádků):**
nic neprošlo bránou 2, brány 3–4 opět ani jednou neběžely. Nejlepší p za celou historii
zůstává 7,1 % (`trend_vol` BTC, 10. 12.).
- `vol_reversion` (nový minulý týden) – jediný, kdo bránou 1 prošel, a to každou noc na dvou
  symbolech:
  - SOL: PF 1.13–1.23 ve středu plató, p = **7,7–10,1 %** (limit 0,5 %). Pozor: zvolený bod
    leží na okraji mřížky (vol_q = 0.95), jen 40–54 obchodů, max. drawdown −52 % a přibližně
    polovinu výnosu (31 % kapitálu ze 61 %) tvoří **přijatý funding** – strategie shortuje po
    růstu, kdy je funding na SOL vysoký. Cenová část výhody je tedy menší, než ukazuje PF.
  - BTC: PF 1.13–1.15, p = 22,8–26,1 %. ETH: PF 1.059 (brána 1 nikdy).
  - Rozšiřovat mřížku za 0.95 kvůli okraji nebudu: bylo by to ladění podle výsledků na
    vývojovém okně a brána 2 by pak měřila něco, co jsme si vybrali.
- `trend_vol`: BTC 1.069–1.093, ETH 1.058–1.092, SOL 1.056–1.059 – ani jednou přes 1.10.
  Od jediné průchozí noci (10. 12.) se k hranici nevrátil.
- `weekend_reversal` (nový minulý týden): BTC 0.94–0.95, ETH 0.96–0.98, SOL 19 obchodů
  (< 30). Plató vždy volí `k = 0` (obchod každé pondělí) a `hold = 18` (okraj mřížky) – tedy
  žádný signál z velikosti víkendového pohybu, jen držení. Pondělní oprava se nepotvrdila.

**Vyřazeno (`"active": False`, kód zůstává):** `weekend_reversal` (7 nocí, brána 1 nikdy).
**Ponechány podle pravidla:** `vol_reversion` (brána 1 s p < 20 % na SOL) a `trend_vol`
(brána 1 s p = 7,1 % 10. 12.). `trend_vol` je v registru už 18 nocí a poslední týden bránou 1
neprošel ani jednou; pravidlo vyřazení se ho netýká jen kvůli jedné noci. Viz otázka pro Fandu.

**Poučení:** (a) „režim volatility“ je zatím jediná hypotéza, která dvakrát dala p < 20 %
(`trend_vol` 7 %, `vol_reversion` 8 %), ale ani jednou se nepřiblížila 0,5 % – a při 27 dvojicích by i čistý šum dal p ≤ 10 %
zhruba u 2–3 z nich, kdyby všechny došly do brány 2. (b) Kalendář podle dne
v týdnu nefunguje. (c) Pozor na podíl fundingu ve výsledku – zatím jsme ho brali jen jako
náklad, u shortujících strategií na SOL je to významný příjem. Další varianty volatilitních
strategií záměrně nepřidávám: hledání kolem slibného výsledku je přesně to, co z p = 8 %
udělá falešnou výhru. Tento týden testuji dva nezávislé zdroje toku peněz, které laboratoř
ještě nezkoušela.

**Nové nápady (přidány 2026-12-20):**
1. `month_turn` – long od `pre_days` dní před začátkem měsíce (UTC) na `hold_days` dní,
   jinak flat. Mřížka pre 0–5 dní × hold 1–10 dní (8 × 8), ~1 obchod měsíčně (~48 za
   vývojové okno). *Proč:* na akciích dobře zdokumentovaný efekt přelomu měsíce vzniká
   z pravidelných, cenově necitlivých přítoků (výplaty, spořicí a DCA plány, měsíční
   rebalancování fondů; u kryptoměn navíc přítoky do spotových ETF). Na rozdíl od
   `weekend_reversal` nesází na opravu přestřelení, ale na předvídatelný tok kupců.
   *Protistrana:* mechaničtí nákupčí, kteří platí cenový dopad, a ti, kdo jim prodají
   těsně před ním. *Slabiny:* jen long, málo obchodů → velký rozptyl PF; na syntetickém
   šumu prošla bránou 1 jedna ze dvou náhodných řad (PF 1.22) a zastavila ji až brána 2
   (p ≈ 10 % při 50 permutacích). *Metodicky:* permutace míchají ceny, čas zůstává – brána 2
   testuje přesně, zda záleží na tom, že pohyb přišel na přelomu měsíce; růstový drift
   zachovávají, takže čistý long-only drift ji neprojde.
2. `volume_attention` – denní objem (součet 6 barů) má z-skóre vůči 90 dnům > `k` → long
   na `hold` barů bez ohledu na směr pohybu; jinak flat. Mřížka k 0.5–2.5 × hold 6–96 barů
   (1–16 dní, 8 × 8). *Proč:* „high-volume return premium“ (Gervais, Kaniel, Mingelgrin
   2001): neobvyklý objem zviditelní aktivum, v následujících dnech přivede nové kupce,
   zatímco shortovat je pro retail drahé a nepohodlné. Objem zatím použila jen
   `sweep_absorption`, a to jako potvrzení falešného průrazu, ne jako samostatný signál.
   *Protistrana:* pozdní kupci tažení pozorností, kteří kupují až dny po šoku za vyšší cenu.
   *Riziko:* v kryptu objem často vyskočí při výprodejích a likvidacích – pak může
   převládnout pokračování poklesu; přesně to má brána 2 rozlišit. *Metodicky:* objem
   v permutacích zůstává na místě, testuje se tedy vztah časování objemu a následných výnosů.

Ověření (jen syntetická data, na skutečných datech nespouštěno): shoda `signals` vs
`fast_signals` na celé mřížce (2 seedy, syntetika s náhodným objemem a objemovými šoky),
pozice jen 0/+1, test pohledu do budoucnosti – zkrácení dat o 1, 7 a ~2000 barů i náhodné
přepsání budoucích cen a objemů nemění minulé pozice. Vstupy `month_turn` sedí na kalendář
(pre = 1 den → vstup při close 00:00 UTC posledního dne měsíce, 3 dny = 18 barů).
`python -m lab demo --perms 50 --wf-perms 20` doběhl bez chyb; samostatný syntetický běh bran
s novými strategiemi bez chyb. Mřížky jsem na syntetice neměnil.

**Počet testů:** **276 řádků** v `log.jsonl` (strategie × symbol × noc), 27 unikátních dvojic,
**9 různých strategií** v registru za celou dobu, s dnešními **11**. Aktivní od dnešní noci
4 strategie (`trend_vol`, `vol_reversion`, `month_turn`, `volume_attention`) → 12 řádků za noc,
celkem **33 dvojic**. Hranice potvrzení brány 2 tím klesne na 1 % / 33 ≈ 0,030 % (z 10 000
permutací smí být lepší nejvýš 2).
**Varování:** jsme na téměř trojnásobku hranice ~100 testů. Brána 2 je už zpřísněná (0,5 % +
Bonferroni potvrzení), takže další zpřísnění p teď nedoporučuji; místo toho hlídat tempo:
při ~6 nových dvojicích týdně překročí N hodnotu 50 kolem 10. ledna a 10 000 permutací
pak bude na hraně rozlišení (hranice 0,02 % = nejvýš 1 lepší permutace).

**Otázka pro Fandu:** má pravidlo vyřazení brát v úvahu jen posledních 7 nocí místo celé
historie? Teď drží `trend_vol` v registru jediná noc s p = 7,1 % před 10 dny a každou noc
přidává 3 řádky do deníku. Pravidlo „posledních 7 nocí“ by ho dnes vyřadilo a v registru
by zůstávalo jen to, co se drží nad hranicí průběžně.

## 2026-12-27 – týdenní revize (research lead)

**Deník testů za týden (7 nočních běhů 21.–27. 12., 4 strategie × 3 symboly = 84 řádků):**
nic neprošlo bránou 2, brány 3–4 opět ani jednou neběžely. Nejlepší p za celou historii zůstává
7,1 % (`trend_vol` BTC, 10. 12.); nejlepší p tohoto týdne 7,4 % (`vol_reversion` SOL, 26. 12.).
Otázka z minulého týdne (pravidlo vyřazení jen za posledních 7 nocí) zůstala bez odpovědi,
postupuji tedy podle dosavadního pravidla.
- `month_turn` (nový minulý týden) – bránou 1 prošel **každou noc na všech třech symbolech**
  (PF ve středu plató BTC 1.17, ETH 1.24, SOL 1.40; ziskových 78–97 % mřížky), ale permutace
  p = 36,7–41,7 % (BTC), 27,4–29,1 % (ETH), 28,7–31,3 % (SOL). Zvolené body na okraji mřížky.
  Výklad: long-only strategie na rostoucích coinech vydělává hlavně na driftu a ten permutace
  zachovávají – zamíchaná řada „přelom měsíce“ vydělá skoro stejně. Učebnicový případ, kdy
  brána 1 vypadá skvěle a nic to neznamená (předpověď z 20. 12. se potvrdila).
- `volume_attention` (nový minulý týden): BTC PF 1.057 (brána 1 nikdy), ETH/SOL jen 18–19
  obchodů (< 30) – plató volí nejvyšší k = 2.5 (okraj mřížky). Objemový šok sám long signál nedává.
- `vol_reversion`: SOL bránou 1 každou noc (PF 1.13), p = **7,4–9,3 %**; BTC PF 1.13–1.15,
  p = 20,6–23,8 %; ETH 1.059–1.100 (27. 12. těsně pod hranicí, 25.–26. 12. jen 27 % ziskové
  mřížky). Na SOL dál platí: okraj mřížky (vol_q = 0.95), 51–53 obchodů, drawdown −52 %,
  přijatý funding 30,6 % kapitálu. Stabilní, ale daleko od 0,5 %.
- `trend_vol`: BTC 1.077–1.091, ETH 1.054–1.059, SOL 1.060–1.063 – bránou 1 neprošel už 17 nocí
  po sobě (od 10. 12.).

**Vyřazeno (`"active": False`, kód zůstává):** `month_turn` (7 nocí, bránou 1 jen s p > 20 % –
nejnižší 27,4 %) a `volume_attention` (7 nocí, brána 1 nikdy).
**Ponechány podle pravidla:** `vol_reversion` (p < 20 % na SOL) a `trend_vol` (jediná noc
s p = 7,1 % 10. 12.). Dál navrhuji pro `trend_vol` pravidlo „posledních 7 nocí“ – viz otázka níže.

**Poučení:** (a) Long-only nápady mají v bráně 1 velkou výhodu z driftu a brána 2 ji správně
odečte; u dalších long-only nápadů počítat s tím, že brána 1 nic neříká. (b) Objem jako
samostatný signál pro směr (long po šoku) nefunguje, zbývá otestovat opačné čtení objemu
(objem jako znak nucené, neinformované poptávky → návrat). (c) Funding jako *úroveň*
(contrarian, filtr) je šum; dosud jsme ale nikdy nezkoušeli *časování* kolem výplaty, což je
mikrostrukturní mechanismus s jasným chováním protistrany.

**Nové nápady (přidány 2026-12-27):**
1. `funding_settlement` – při close baru, který končí výplatou fundingu (00/08/16 UTC), a při
   extrémní sazbě (z-skóre `funding_last` vůči 6 měsícům > `k`) long na `hold` barů; při z < −k
   short. Mřížka k 0.5–3.0 × hold 1–6 barů (8 × 6).
   *Proč:* při vysokém kladném fundingu longové platí; část z nich (a krátkodobé pákové účty)
   před výplatou zavírá, aby neplatila, a po ní se vrací. Arbitražéři basis naopak před výplatou
   přidávají short perpetuálu, aby inkasovali. Obojí tlačí cenu perpetuálu dolů *před* výplatou
   a uvolní ji *po* ní. Vstup přesně v čase výplaty tuto výplatu neplatí. *Protistrana:*
   uhýbači fundingu, kteří kvůli jedné výplatě dvakrát platí spread a cenový dopad.
   *Slabiny:* 4h bary jsou na takový efekt hrubé; při nízkém k se obchoduje až 3× denně a
   poplatky (0,13 % za kolo) většinu mřížky utopí – projít může jen vzácný extrémní funding.
   *Metodicky:* permutace míchají ceny, funding a čas zůstávají – brána 2 testuje přesně, zda
   na časování vůči výplatě záleží. Na čistém šumu (syntetika) bránou 1 neprošla.
   *Technická poznámka (pro Fandu):* ~47 % událostí fundingu v archivu má časovou značku
   s ms posunem (např. 00:00:00.001). `attach_funding` je pak přiřadí baru *po* close 00:00, takže
   engine nechá platit i pozici otevřenou přesně při výplatě. Strategie proto výplatu pozná
   podle kalendáře (ne podle `funding_paid`) a backtest je vůči ní spíš konzervativní (platí
   funding, kterému by ve skutečnosti uhnula). U ostatních strategií jde o posun fundingu o jeden
   bar – zanedbatelné, ale stojí za opravu (zaokrouhlit časy událostí na sekundy). Engine jsem
   neměnil, změnila by se čísla všech strategií.
2. `volume_reversal` – denní objem (6 barů) má z-skóre vůči 90 dnům > `k` → obchod **proti**
   dennímu pohybu na `hold` barů. Mřížka k 0.25–2.0 × hold 1–12 barů (8 × 8).
   *Proč:* Campbell, Grossman a Wang (1993): pohyb s vysokým objemem bez nové informace je
   poptávka po likviditě (likvidace, rebalancování, nucené prodeje), kterou tvůrci trhu
   uspokojí jen se slevou, a cena se pak vrací. Navazuje na `volume_attention`: ta četla objem
   jako pozornost (long bez ohledu na směr) a nefungovala; tohle je opačné, směrové čtení.
   Od `liq_reversion` se liší spouštěčem – ten reagoval na velikost pohybu, tady rozhoduje
   objem a stačí jakkoli velký pohyb. *Protistrana:* nucení prodávající/kupující, kteří platí
   za okamžitou likviditu. *Riziko:* v kryptu bývá objem nejvyšší při kaskádách likvidací,
   kdy může převládnout pokračování – pak brána 1 ukáže PF < 1 a je to také odpověď.
   *Metodicky:* objem v permutacích zůstává na místě, testuje se vztah časování objemu a směru.

Ověření (jen syntetická data, na skutečných datech nespouštěno): shoda `signals` vs
`fast_signals` na celé mřížce (2 seedy, syntetika s náhodným objemem a objemovými šoky), pozice
jen ±1/0, test pohledu do budoucnosti – zkrácení dat o 1, 7 a 2000 barů i přepsání budoucích
cen, objemů a fundingu nemění minulé pozice. Vstupy `funding_settlement` padají jen na close
00/08/16 UTC. `python -m lab demo --perms 50 --wf-perms 20` doběhl bez chyb; samostatný syntetický
běh všech bran s novými strategiemi bez chyb (na šumu obě skončily v bráně 1). Ze skutečných dat
jsem četl jen časové značky fundingu (kvůli kalendáři výplat), ne výsledky. Mřížky jsem neměnil.

**Počet testů:** **360 řádků** v `log.jsonl` (strategie × symbol × noc), **33 unikátních dvojic**,
**11 různých strategií** v registru za celou dobu, s dnešními **13**. Aktivní od dnešní noci
4 strategie (`trend_vol`, `vol_reversion`, `funding_settlement`, `volume_reversal`) → 12 řádků
za noc, celkem **39 dvojic**; hranice potvrzení brány 2 klesne na 1 % / 39 ≈ 0,026 % (z 10 000
permutací smí být lepší nejvýš 2).
**Varování:** jsme na 3,6násobku hranice ~100 testů (řádků) a na 39 nezávislých dvojicích.
Brána 2 je už zpřísněná (0,5 % + Bonferroni potvrzení), další zpřísnění teď nedoporučuji.
Při tempu ~6 dvojic týdně přejde N hodnotu 50 kolem 10. 1. 2027 – tehdy bude potřeba buď
víc permutací v potvrzení (např. 20 000), nebo zpomalit přidávání nápadů. Proto tento týden
jen 2 nové strategie místo 3.

**Otázky pro Fandu:** (1) Platí návrh z 20. 12. – pravidlo vyřazení jen za posledních 7 nocí?
Vyřadilo by `trend_vol` (17 nocí bez brány 1). (2) Opravit ms posun časů fundingu
v `attach_funding`?
