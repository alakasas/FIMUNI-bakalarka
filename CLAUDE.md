# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## O čo ide

Bakalárska práca (Lukáš Mateička, FI MUNI). Informácie o študijných programoch FI sa dnes
udržiavajú vo viacerých formátoch oddelene. Cieľom je uložiť ich **raz** do YAML (`yaml/`)
a formáty z nich generovať.

Aktuálne nás zaujíma **jediná dvojica: YAML → JSON katalóg**. Priečinky sú dva: `yaml/`
(zdrojové YAMLy, trackované) a `json/` (katalógy, ktoré z nich vznikli, tiež trackované — README to tak používateľovi hovorí) —
konverzia beží medzi nimi v oboch smeroch. Súbory v `support_jsons/` sú
**referencie** (exporty z ISu) — merítko, či generátor produkuje to, čo má; používajú ich už
len testy. Nikdy ich needituj kvôli zhode s výstupom; opravuje sa YAML alebo generátor.

Generovanie CSV šablón (kontrolné KS26, akreditačné ASB26/ASN26) bolo **zrušené** — pozri
sekciu „Čo zostalo po CSV šablónach“ na konci.

## Príkazy

```bash
python main.py             # spusti Streamlit GUI (konverzia oboma smermi, vyhladavanie predmetu, editor)
python tests/run_tests.py  # vygeneruje katalogy (yaml_to_json) a porovna ich s referenciami
python tests/run_tests.py -v   # + vypis jednotlivych rozdielov
python tests/test_jsons.py     # len porovnanie, bez generovania
python tests/test_yaml_to_json.py   # generator vs. nezavisla implementacia pravidiel (presna zhoda)
python tests/test_json_to_yaml.py   # opacny prevod: katalog -> YAML -> katalog (3 casti, -v vypise rozdiely)
python tests/test_ulozenie.py [pocet] [seed]   # nahodne upravy ako v editore -> ulozenie -> katalog
python tests/test_only_warning.py   # only_warning: kontroly, katalog, editor, skripty CI na kopii projektu
python tests/test_editor_gui.py [filter] [-nPOCET -sSEED]   # klikanie v editore (AppTest), kopia projektu
python tests/test_preklady.py          # kazdy text rozhrania ma cesky a anglicky preklad, nic nie je natvrdo
python tests/test_streamlit_ci.py [pocet] [seed]   # chyby v aplikacii (editor, Kontrola) == chyby, na ktorych zlyha CI
python tests/test_garanti_kredity.py   # tituly garantov, garant z XML, kredity planov podla typu planu
```

Závislosti sú v `requirements.txt` (**PyYAML**, **streamlit**, **pandas**) —
`python -m pip install -r requirements.txt`. `main.py` je teraz Streamlit appka — pri spustení
bez bežiaceho streamlit runtime sa reštartuje sám cez `streamlit.web.cli` a otvorí GUI
v prehliadači (preto ho `run_tests.py` nespúšťa, ale volá `yaml_to_json()` priamo). Tlačidlo „CONVERT“ v GUI zavolá `yaml_to_json()` pre každý súbor v zadanom
priečinku; záložka „Hľadanie predmetu“ (`functions/zalozka_hladanie.py`) ukáže, v ktorých programoch sa predmet
nachádza: každý program je karta s **názvom programu ako nadpisom** (bc vľavo, nmgr vpravo), **zameranie** je menší
nadpis pod ním a ako tam predmet je (povinný / voliteľný, voľba a pod ňou zoznam jej predmetov), je malým písmom. Počíta sa pri každom
vykreslení zo súborov. Štúdium (program + podobor) sa v záložke „Porovnanie štúdií“
vyberá **v dvoch krokoch** — najprv súbor, potom podobor v ňom (`vyber_studia` a `studia_podla_suboru`
v `functions/zalozka_porovnanie.py` nad `functions/porovnanie.py`); jediný podobor sa vyberie sám a po zmene
súboru sa výber podoboru zahodí. Testy nie sú pytest, sú to obyčajné skripty —
návratový kód 0 znamená úplnú zhodu s referenciami.

## Tok dát

```
yaml/{bc,nmgr}/*.yaml  ── yaml_to_json() ──→  json/<program>.json
```

Jeden YAML = jeden program = jeden JSON katalóg. `main.py` je Streamlit GUI okolo
orchestrácie; samotná záložka je `functions/zalozka_konverzia.py` a má **obe tlačidlá**
(`SMERY`): „YAML → JSON“ (`yaml/` → `json/`) a „JSON → YAML“ (`json/` → `yaml/`) — tá istá
dvojica priečinkov, len opačne; medzi stĺpcami smerov je tenká svislá čiara (`CIARA`). Podpriečinky zdroja sa do cieľa neprenášajú; dva súbory s rovnakým názvom sú chyba, aby jeden
katalóg ticho neprepísal druhý (pri voľbe „premenovať“ dostane druhý číslo). **Ktoré súbory sa prevádzajú**, sa vyberá
v `st.multiselect` pod tlačidlom daného smeru (vlastný výber pre každý smer, kľúče `vyber` v `SMERY`; nič nevybrané =
všetky súbory zdrojového priečinka, ponuku dáva `zdrojove_subory`) — stĺpce smerov oddeľuje tenká svislá čiara
(`CIARA`). Výnimku chytá pri každom súbore
zvlášť (do `vysledok["chyby"]`), aby jeden pokazený súbor nezhodil celý beh — keď niečo
záhadne chýba, zavolaj generátor priamo.

Výsledok **nie je výpis**: je to štvorica počtov (`st.metric`) — nové, zmenené, bez zmeny,
chyby — v `st.session_state["vysledok_konverzie"]` (jeden pre oba smery, pod tlačidlami).
Čo by sa z výpisu
stratilo, má vlastné miesto pod počtami: chyby ako `st.error`, poznámky prevodu (záznam,
ktorý sa do YAMLu zapísať nedal) ako `st.warning`. Čo so súborom, ktorý v cieli už je,
určuje voľba nad tlačidlami (kľúč `pri_zhode`, platí pre oba smery): **preskočiť** (predvolené, počíta sa ako „bez
zmeny“ a napíše sa to pod počty), **premenovať** — prvé voľné číslo na konci názvu (`bc_prog_cz_1.yaml`; počíta
sa ako nový, názvy sa vypíšu pod počty) alebo **prepísať**.

### Jazyk rozhrania (čeština / angličtina)

Aplikácia je po česky alebo anglicky, prepína sa vpravo hore; jazyk je aj v adrese (`?lang=en`), predvolená je
čeština. **Texty v kóde sú slovenské** a sú zároveň kľúčmi prekladov (`functions/preklady.py`); mimo aplikácie (CI,
skripty, testy funkcií) sa vypisujú slovensky, takže `functions/jazyk.py` nesmie používať streamlit. Texty v tomto
súbore sa uvádzajú slovensky, v aplikácii sú preložené. Neprekladajú sa kľúče a hodnoty z YAMLov a XML a názvy
priečinkov.

- Nový text pre človeka ide cez `t("Uložené: {subor}", subor=…)` — doslovný text, nie f-string — a treba mu pridať
  oba preklady. Hlásenie, ktoré vzniká v logike alebo sa ukladá do session (zistenia, výsledok konverzie), ide cez
  `sprava(…)`, pamätá si šablónu a pri zobrazení ho `preloz()` vypíše v aktuálnom jazyku. Stráži to
  `test_preklady.py` (chýbajúci / nadbytočný preklad, parametre, popis prvku natvrdo).
- Popis prvku je v Streamlite súčasťou jeho identity, prvok s preloženým popisom by prišiel o hodnotu. Nový jazyk preto
  začne platiť až na konci behu (`prepni` v `prepinac_jazyka.py`): beh v starom jazyku zachytí úpravy, potom dostane
  editor novú generáciu kľúčov (načíta sa zo `stav["dict"]`) a ostatné výbery prežijú cez `ZACHOVANE`.
- Hodnoty výberov (záložky, spôsob porovnania) sú slovenské konštanty, prekladá sa len zobrazenie; `format_func` má
  brať hotové texty (slovník), nie volať `t()`. Stav záložiek je názov v jazyku rozhrania, `otvorena_zalozka()`
  ho po prepnutí preloží — testy môžu nastavovať slovenský názov.

### Opačný prevod (JSON → YAML)

`functions/json_to_yaml.py` robí opačný smer: z katalógu zloží YAML. V GUI je to tlačidlo
„JSON → YAML“ v záložke Konverzia (`json/` → `yaml/`; `tests/test_json_to_yaml.py` si píše
do `generated_yamls/`, aby nesiahal na zdroje), `json_to_yaml()` vracia
zoznam záznamov, ktoré sa zapísať nedali — záložka ich ukáže ako upozornenie.

Prevod nie je jednoznačný — ten istý katalóg sa dá zapísať viacerými YAMLmi, text sa teda
nemá s čím porovnávať. Merítkom je spätný prevod: `yaml_to_json` nad vygenerovaným YAMLom
musí dať **ten istý katalóg** (`tests/test_json_to_yaml.py`, porovnanie ako v `compare.py`).
Hlavná práca je `plan`: v katalógu je rozbalený po špecializáciách, prevod ho zbiera naspäť
do jedného `sem:` (rovnaká stopa vo všetkých špecializáciách → `sem: 1`, inak predpony
`sem: "dev:2 ops:1"`), záznamy, ktoré neberie žiadna položka bloku, pridá ako `nobase: true`
a špecializácii, ktorej plán položky z `base:` nepreberá, dá na začiatok bloku `SKIPBASE`.

Z katalógu sa nedá prečítať `only_warning:` (nie je to údaj o programe, ale pokyn pre
kontroly). A nedá sa zachovať naraz **zoznam špecializácií aj plán špecializácie, ktorá v ňom
nie je** (`major` v bc_ucit, `alg` v nmgr_tei, `net` v nmgr_pskb_en): generátor dáva `plan` len
špecializáciám zo zoznamu a zoznam kopíruje do katalógu nezmenený, takže taký katalóg nevyrobí
žiadny YAML — ani s `nobase:`, ten rozhoduje len o tom, či položka ide do `base`. Prevod si
preto vyberá plán a špecializáciu do zoznamu doplní (`_doplni_zoznam`): plán sú desiatky
položiek, zoznam jedno slovo. Sú to tie isté 4 programy, čo má `run_tests.py`, len odchýlkou je
slovo navyše v zozname namiesto chýbajúceho plánu. Záznam plánu s `completion`, ktorý nevyrobí
žiadna položka, prevod nahlási (návratová hodnota `json_to_yaml`), nezahodí ho ticho.

Test má tri časti: referenčné katalógy (`support_jsons/`, 4 akceptované odchýlky), katalógy, ktoré
vyrobil generátor z `yaml/` (tie sú v obraze generátora, zhoda musí byť úplná) a umelé
katalógy na zápisy, ktoré v referenciách nie sú. Každý vygenerovaný YAML navyše musí prejsť
`kontrola_struktury`.

## Formát YAML

Každý súbor je jeden študijný program. Kľúčové časti:

- hlavička — `nameCZ/EN`, `trace_status`, `type`, `garantuco`, `garant`, `lang`,
  `descCZ/EN`, `gradCZ/EN`, `reqs`; kopíruje sa do katalógu ako je
- `base:` — predmety a voľby spoločné celému programu
- **bloky pomenované podľa špecializácie** (`dev:`, `ops:`, `hw:`, `minor:` …) — predmety
  navyše pre danú špecializáciu; sú to *top-level kľúče*, nie podstrom `spec:`
- `spec:` — popisné texty jednotlivých špecializácií (`nameCZ/EN`, `descCZ/EN`,
  `recoCZ/EN`, `focs`)
- `specializations:` / `focs:` / `variants:` — tri názvy pre to isté: zoznam špecializácií,
  ktorým sa generuje `plan`. Špecializácia, ktorá v tomto zozname nie je, `plan` nedostane,
  aj keď má vlastný blok. Keď chýba celý kľúč, použije sa `["single"]`.

### Položky v zoznamoch (`base:` a bloky špecializácií)

```yaml
base:
- IB002: {p: Z, sem: 1}          # predmet: kľúč je kód, hodnota sú jeho údaje
- SZB                            # predmet bez údajov sa píše ako holý kód
- "PřF:C1170": {p: Z, sem: 4}    # kód s dvojbodkou alebo * treba dať do uvodzoviek
- SDIPR: {sem: "3,4/5,15", nobase: true}
- textCZ: Absolvovat povinné předměty programu.    # textová poznámka
  textEN: Pass all obligatory courses of the program.
- lang:                          # voľba — poznať ju podľa `list:`
    type: "0:3"
    sem: 5
    list:
    - VB035: {sem: 1}
    - VV064
    refnCZ: Angličtina
    refnEN: English
```

| kľúč | význam |
|---|---|
| `p:` | `profile` v katalógu (`Z`/`P`) |
| `sem:` | do ktorého semestra plánu položka patrí (mini-jazyk nižšie) |
| `credits:`, `completion:` | idú do katalógu pod tým istým názvom |
| `nazevCZ:`, `nazevEN:` | len pri zástupných kódoch (`*:CORE*`, `FSpS:p9*`) |
| `nobase: true` | položka sa **nezapíše do zoznamu `base`**, všetko ostatné platí |
| `only_warning: true` | chyby položky sa len vypíšu ako upozornenie, nezhodia pipeline; do katalógu nejde (predmet a voľba) |

V hlavičke je `only_warning: [garant_programu, 'kredity_planu:uni+fundmat', 'suz:single']` — **zoznam chýb celého
programu a jednotlivých študijných plánov**, ktoré sa len vypíšu ako upozornenie (`PROGRAMOVE`). Celého programu sa
týkajú `garant_programu`, `vedlajsi_plan`, `preklad` a `garant_programov`; kredity, SUZ a predmety Z (`PLANOVE`) sa
píšu **so štúdiom** (`druh:bloky` spojené `+`, ako sa
štúdium volá v hláške — `uni+fundmat` je jednoodborové so zameraním, `major` bez zamerania), takže sa dá umlčať jeden
plán bez ostatných. Zistenie si plán pamätá (`Zistenie.plan`), položku hlavičky k nemu dá `zistenie_programu`.
Holé `kredity_planu`/`suz`, iný druh alebo štúdium s blokom, ktorý nie je v `spec:`, je chyba štruktúry
`only_warning_programu` (štúdium mimo zoznamu chybou nie je, len nič neumlčí); do katalógu nejde (generátor kopíruje
len `HLAVICKA`). Premenovanie a zmazanie špecializácie v editore (`editor_spec`) upraví aj tieto štúdiá.

**Predmet vs. voľba.** Oboje je mapa s jediným kľúčom. Voľbou je položka, ktorej hodnota
má niektorý z kľúčov `list`, `type`, `refnCZ`, `refnEN`, `add_to_kontrolni_sablona`
(`rozober()` v `functions/yaml_to_json.py`). Inak je to predmet a kľúč je jeho kód.

**Kľúče, ktoré katalóg nepozná, sa ticho prehliadnu** — tak v YAMLe prežijú poznámky
autora (`todo-profile: Z` v `nmgr_tei`), ktoré do JSONu patriť nemajú. Na jednej strane to
drží YAML čitateľný, na druhej preklep v názve kľúča (`sem` → `semestr`) generátor
nenahlási, len ho zahodí.

**`nobase:`** je pre veci, ktoré patria do plánu (alebo do `choices`), ale nie medzi
povinné predmety: `SDIPR`, `VB035`, zahraničná stáž v `nmgr_diglin`, mŕtve voľby
`minorsem`/`connect` v `bc_inf`. Rovnako sa ním rieši predmet uvedený **aj v `base`, aj
vo voľbe**, ktorý by sa inak v `base` objavil dvakrát (referencia ho má raz).

### Zápisy, ktoré sú vlastné mini-jazyky

**`sem:`** — určuje, do ktorého semestra plánu položka patrí, a voliteľne s koľkými kreditmi.

| zápis | význam |
|---|---|
| `sem: 3` | 3. semester |
| `sem: "5,6"` | v 5. aj 6. semestri |
| `sem: "5,6/14,6"` | 5. semester za 14 kreditov, 6. za 6 |
| `sem: "dev:2 ops:1"` | iný semester pre každú špecializáciu |
| `sem: "5,6,6/3,3,3"` | v 6. semestri dvakrát (opakovania sa počítajú) |

Parsuje to `functions/pars_semester.py`. **Semestre musia zostať reťazce** — používajú sa
ako kľúče do `plan`, ktorý má v JSONe kľúče `"1"`…`"6"`. Kredity sú `int`. Čokoľvek okrem
jednej číslice patrí do uvodzoviek, inak z toho YAML urobí niečo iné (`{sem: 5,6/5,5}` sa
vo flow mape rozpadne na tri kľúče).

**`type:`** pri voľbe je `"min_počet:min_kreditov"`. Ak je prvá časť `0`, platí požiadavka
na kredity, inak na počet predmetov. Do katalógu ide reťazec ako je.

**Predmet vnútri zoznamu voľby** môže mať vlastný `sem:` — potom ide do plánu, ale zo
zoznamu voľby sa `sem` odstráni. Ak po tom neostanú žiadne údaje, zapíše sa ako holý
reťazec (`"VB035"`), nie ako `{"code": "VB035"}`.

**Odkaz na inú voľbu** vnútri zoznamu voľby sa píše `{choice: naval_bio}` (vnorená voľba
v `bc_bio`). Prejde do katalógu ako je. Odkaz **priamo v bloku** (editor ho ponúka tlačidlom
„＋ Odkaz na voľbu“) znamená, že voľba definovaná inde patrí aj do tohto bloku — v katalógu
je `{"choice": X}` v `base` bloku.

**Blok `single:`** sa spracuje ako každý iný blok špecializácie (editor ho vie založiť pri
programe so špecializáciou `single`; generátor ho kedysi ticho preskakoval).

**Prefix fakulty** v kóde predmetu (`FSS:BSSb1203`, `PřF:C1170`) je v katalógoch súčasťou
kódu, takže sa nikde neodrezáva — len treba kód dať do uvodzoviek, keď je kľúčom mapy.

## Porovnanie štúdií (záložka v GUI)

`functions/porovnanie.py` zistí obsah štúdia a porovná dve, `functions/zalozka_porovnanie.py` je záložka
a vykreslenie. `porovnaj` / `najpodobnejsi_priechod` / `prehlad` **nevracajú text, ale štruktúru** („výpis“ — jej
popis je v docstringu `porovnanie.py`); záložka z nej poskladá HTML a pošle ho cez `st.html`. Histórie „Výpis“ už
niet, nepíše do nej žiadna záložka.

**Jedno vybrané štúdium sa vypíše samo** — prehľad štúdia, nie porovnanie (`prehlad`): tlačidlo sa menuje
„ZOBRAZIŤ“, všetko je na strane `a`, `oddelene` je prázdne a výpis sa vykreslí **v jednom stĺpci** (`pv-m1`)
a bez farieb strán (`jedno` v `_bunka` / `_sekcia_html` / `_kredity_html`), so sekciou `Obsah štúdia` →
`kr. celkom`. To isté štúdium v oboch výberoch je jedno štúdium (`vybrane_studia`). Koľko štúdií výpis má,
povie dĺžka `hlavicka` — podľa nej sa rozhoduje aj vykreslenie.

Výpis má **dva stĺpce vedľa seba** (vľavo 1. štúdium, vpravo 2.) a **dve sekcie**: `Spoločné` → `kr. spolu` →
`Oddelené` → `kr. oddelene`. Riadok spoločnej časti je jeden predmet v oboch štúdiách, takže sa dajú porovnať
aj **dva ročníky toho istého programu**. V sekcii `Oddelené` sú na jednom riadku položka 1. štúdia **aj** položka
2. — nie sú to dve strany tej istej veci, ale dve samostatné položky vedľa seba, aby pod sebou nezostal prázdny
blok (`_oddelene()`, páruje po druhoch, takže voľba nestojí proti jednému predmetu). Farby: spoločné neutrálne,
1. štúdium oranžovo, 2. modro — v spoločnej časti sa zvýraznia **len údaje, ktoré nesedia** (`UDAJE_PREDMETU`:
`sem`, `completion`, `credits`, `p`), v oddelenej je zafarbená celá strana. Riadok spoločnej časti, v ktorom niečo
nesedí, má navyše **značku `≠` v ľavom stĺpci** (`_lisi_sa` v `zalozka_porovnanie.py`: iný údaj, položka len
v jednom štúdiu, alebo taký riadok v zozname voľby — rozdiel vo voľbe sa tak ukáže na jej riadku). Samotná farba
hodnoty sa v dlhom výpise prehliadne; v oddelenej sekcii a v prehľade jedného štúdia značka nie je (tam je
rozdielom všetko, resp. nič). Samotný riadok teda nepovie, či sú jeho
strany porovnaním, alebo dvoma položkami — vie to sekcia (`oddelene` v `_sekcia_html` / `_bunka`). Voľba je
**orámovaná sekcia** s názvom a požiadavkou (`type`) v hlavičke a so svojím zoznamom; zoznam má riadky v oboch
stĺpcoch zarovno (strana, ktorá položku nemá, drží prázdny riadok). Nový druh riadku treba pridať do `_bunka()`
aj do `_oddelene()`, inak sa nevykreslí.

**Kredity predmetu sú tie, čo dá za doporučené ukončenie** — `doporucene_kr` z XML, kde `2+1` znamená 2 kredity
a 1 za ukončenie, teda 3 (sčíta ich `z_xml` z `editor_predmety.py`, to isté číslo ukazuje editor). Keď má ale
položka vlastné `completion` a **iné, než XML doporučuje**, doporučené kredity za ňu neplatia: vtedy sa berie
`credits` z YAMLu a až po ňom `kr` z XML (`_polozka`). Vďaka tomu voľbu `0:6` nasýtia **dva** semináre po `2+1`,
nie tri. **Kredity uvedené v `sem` majú prednosť pred všetkým** (`SDIPR: {sem: "3,4/5,15"}` = 5 + 15 = 20) — je to,
čo položka v tomto štúdiu dá. `completion` je z YAMLu, inak `doporucene_konceni`; `p` je len z YAMLu.

**Semester** je z YAMLu a platí pre vybrané štúdium (`_plan` vracia semestre aj kredity): `sem: "5,6/5,5"` dá
semestre `5,6` a 10 kreditov, `sem: "dev:2 ops:1"` semester bloku tohto štúdia (predpona `base` platí pre každé,
aj pre `SKIPBASE` špecializáciu) a položka, ktorú generátor do plánu tejto špecializácie nedáva, nemá semester
žiadny. Voľba má vlastný `sem` v hlavičke za požiadavkou, predmet v stĺpci za kódom.

**Položky s `nobase: true` sú vo výpise s poznámkou „len do rozvrhu“** (rovnako ich menuje editor) — patria do
plánu, nie medzi povinné predmety, takže majú v `obsah_studia` vlastné miesto (`plan` a `plan_volby`): neznižujú
voľby (`_uprav_volbu`) ani nerozhodujú o najpodobnejšom priechode, len sa vypíšu (`_riadky_planu` ich pridá
do spoločnej alebo samostatnej časti podľa kódu, resp. kľúča voľby). **Do kreditov ide taká položka len vtedy,
keď jej ich dáva `sem`**: `SDIPR` svojich 20 áno, `MA018` v `nmgr_pskb` (`sem: "hw:1"`) nie — platí ju voľba,
v ktorej je, a dvakrát sa počítať nemá; v stĺpci kreditov má potom `—`. Voľba `nobase` (`minorsem`, `connect`,
`naval_bio`) sa vypíše s požiadavkou, ale do súčtu nejde — požaduje ju to, čo na ňu odkazuje. Položka, ktorá len
pridáva semester predmetu, čo už povinný je (`SZB` v `bc_ucit`, `IB000` v bloku špecializácie), sa nevypíše
druhý raz — pripíše sa k nemu ako ďalší semester (`1,4`).

Kredity sekcie sú súčtom za každú stranu zvlášť: predmet dá svoje kredity, voľba `0:N` dá `N` a voľba `M:0`
`M` najmenších zo svojho zoznamu (najmenej, čo sa ňou dá získať). Za súčtom sú **kódy, ktorých kredity
nepoznáme** a do súčtu teda nejdú (`15+IA178`) — zostali na to len predmety, ktoré XML vôbec nepozná
(`PV248`, `IA178` …).

Spôsob porovnania sa vyberá radiom: **„Spoločné a samostatné“** (spoločné je, čo majú obe — predmet, text
a voľba s rovnakým kľúčom; voľba len v jednom štúdiu príde o predmety, ktoré sú už medzi spoločnými povinnými,
a požiadavka sa jej zníži) a **„Najpodobnejší priechod“** (do spoločných sa vyberie čo najviac predmetov, aj
z volieb, a voľby sa o ne znížia; pri predmete je potom malým písmom, za čo sa započítal — bez poznámky je
povinný).

Výsledok je v `st.session_state["vysledok_porovnania"]` ako `{"vypis": …}` / `{"info": …}` / `{"chyba": …}`
a **je bez jazyka** — poznámky vznikajú ako `sprava(…)`, nadpisy sa prekladajú až pri vykreslení, takže
po prepnutí jazyka sa ten istý výsledok ukáže v novom jazyku.

## Editor YAML (záložka v GUI)

`functions/editor_yaml.py` (UI), `editor_predmety.py` (tabuľka predmetov ↔ zoznam v YAMLe),
`ulozenie.py` (zápis). Upravujú sa zatiaľ **predmety priamo v zozname** `base:` / bloku
špecializácie, **voľby** (aj ich zoznam predmetov), **texty**, **odkazy** na voľbu, hlavička a
**špecializácie** (`functions/editor_spec.py`): popisy v `spec:`, `focs:`, členstvo v zozname,
premenovanie, pridanie a zmazanie. Premenovanie zmení kľúč bloku aj v `spec:` na mieste a tiež
zoznamy, `focs:` a predpony v `sem: "dev:2 ops:1"`; zmazanie odstráni aj tieto predpony. Kód predmetu je `MarkdownColumn` (`_info_predmetu`): v bunke je kód ako nadpis a dvojklik naň otvorí okno s názvom, kreditmi, ukončením, pravidelnosťou a posledným vypísaním z XML (bublinu nad bunkou Streamlit z Pythonu nevie). **Kód sa tým nedá prepísať** — predmet sa mení zmazaním riadku a pridaním nového; samostatný stĺpec s názvom z XML už nie je. V bunke je markdown, takže po `data_editor` sa kódy do riadkov vrátia z `df`. Poradie položiek sa mení prepísaním pozície (stĺpec `#` v tabuľke predmetov, číslo `#` pri voľbe/texte/odkaze; jedno číslovanie pre celý zoznam bloku, resp. zoznam voľby) — `presun()` v `editor_predmety.py`. Zmenená položka sa v súbore prepíše celá. Ukladanie **neprepisuje celý
súbor** — v pôvodnom texte nahradí iba zmenené položky zoznamov (komentáre a zalomenie
ostanú), výsledok overí `safe_load == upravený program`. Kontroly pri ukladaní sú v
`functions/kontroly.py` (tie isté volá CI): najprv štruktúra (aj `kontrola_volieb` a `kontrola_specializacii` — každá špecializácia zo zoznamu a z `focs:` má popis v `spec:`, `focs:` netvoria kruh), potom obsah (existencia a vypísanosť predmetov — XML obsahuje len predmety vypísané v obdobiach zo šablóny a `semester` je najnovšie z nich (`jaro 2027`); predmet, ktorý v XML nie je, hlási `neexistuje` ako „naposledy vypísaný pred <prvé obdobie šablóny> alebo neexistuje“ (to prvé je pravdepodobnejšie, fakulta sa v hláške neuvádza); hlásenie o predmete, ktorý XML pozná, má za kódom aj jeho názov (`base/PB154 - Základy databázových systémů: …`, `miesto_predmetu` / `nazov_predmetu`; kontroly štruktúry XML nemajú, tam je len kód); `nevypisuje_sa` chce každý semester → najnovšie obdobie, raz ročne alebo neuvedené → posledné 2, raz za dva roky → posledné 4, `naposledy` → posledné 2 (predmet sa vypisuje posledný raz; kým je to v posledných dvoch obdobiach šablóny, je v poriadku, inak je to chyba s vlastnou hláškou); pravidelnosť `již není vypisováno` je chyba vždy (`KONCIACE`) — predmet sa už ďalej vypisovať nebude (a editor ho nepúšťa ani do výberu „Pridať predmet“, rovnako ako `naposledy` mimo posledných dvoch období); `kontrola_rozvrhu` — položka „len do rozvrhu“, v YAMLe `nobase: true`, musí mať `sem`, okrem voľby, na ktorú odkazuje iná voľba; v editore sa `nobase` ukazuje ako „len do rozvrhu“ — a `kontrola_semestrov` — `sem` predmetu musí sedieť s `pravidelnost`/`semester` z XML: raz za rok (aj neuvedená pravidelnosť) = nepárny semester v podzim, párny v jaro; `kontrola_ukoncenia` — zadané `completion` musí byť jedno z `vsechna_ukonceni` v XML, napr. `zk k z`; editor obe ukazuje aj červeno pod tabuľkou predmetov v zozname „Nesedí s XML“, spolu s neexistujúcim / nevypisovaným predmetom). Editor chyby ukazuje **priebežne**, nie až pri uložení: panel hore vypíše chyby aktuálneho, aj neuloženého stavu (`_aktualne_zistenia` — text sa tvorí zo slovníka, chyby samotného textu ukáže až uloženie). Pri uložení sa chyby vzniknuté úpravou
vypisujú oddelene od tých, čo v súbore boli už predtým, no obe skupiny zastavia uloženie
a človek potvrdí „Uložiť aj tak“. **Chyby štruktúry uloženie zastavia úplne** (tlačidlo
„Uložiť aj tak“ sa neukáže) — z takého YAMLu sa nedá vygenerovať katalóg, alebo by v ňom
časť ticho chýbala. Štruktúru tvorí aj `kontrola_hodnot`: `sem` podľa mini-jazyka (semestre
1–6 pre bc, 1–4 pre nmgr, počet kreditov za `/` = počet semestrov, predpony len existujúcich
špecializácií alebo `base`), `type` voľby `N:M`, `credits` celé číslo, `p` `Z`/`P`, `type`
programu `bc`/`nmgr`. **Rovnomenné voľby** v rôznych blokoch (`hwprog` v `nmgr_pskb`, `sem6`
v `nmgr_tei`) editor zjednocuje sám (`zjednot_volby`): zmena obsahu jednej kópie sa prenesie
do ostatných, `sem` a `nobase` ostanú pri každej kópii vlastné. Zmazanie riadku tabuľky
nechá ostatné predmety na ich miestach (`zloz_blok`); blok, ktorý v súbore nebol, po zmazaní
poslednej položky zmizne.

Záložka „Kontrola“ (`functions/zalozka_kontrola.py`) spustí tie isté kontroly nad vybranými YAMLmi a navyše `kontrola_upozorneni` (zadané `credits`/`completion` iné než doporučené v XML — neponúkané ukončenie je chyba `ukoncenie`, nie upozornenie; editor ich nekontroluje). Každé hlásenie je `Zistenie` — `str` s atribútom `druh` (kľúče v `DRUHY_STRUKTURY`, `DRUHY_OBSAHU`, `DRUHY_UPOZORNENI` v `kontroly.py`); checkboxy v „Čo kontrolovať“ filtrujú výpis podľa druhu (chyby predvolene zapnuté, upozornenia vypnuté) a **globálny prepínač „Hľadať aj varovania“** (`VAROVANIA`, predvolene zapnutý) platí pre všetky druhy: varovanie (zistenie s `only_warning` alebo upozornenie) sa vypíše, len keď je zapnutý jeho druh **aj** prepínač. **Každé zistenie sa dá hneď prepnúť** tlačidlom pri ňom — „→ only warning“ pri chybe, „→ chyba“ pri zistení s `only_warning` (`prepni` v `oznacenie.py`): zapíše sa do súboru cez `uprav_text` bez potvrdenia a súbor sa skontroluje znova; súbor zmenený od kontroly sa nezapíše, len skontroluje. Zrušenie (`odznac`) odstráni `only_warning` z položky, z volieb, v ktorých zozname je, aj z ich rovnomenných kópií — chyby ostatných položiek týchto volieb sa tým tiež vrátia. Chyby celého programu a plánov sa prepínajú tiež len tlačidlom pri zistení (do hlavičky, plán len pre svoje štúdium) —
checkboxy celého programu záložka nemá. Nové hlásenie v kontrolách treba vytvoriť ako `Zistenie(text, druh)`, inak sa v záložke neukáže.

**Pravidlá zo smernice a checklistu sú v `pravidla/pravidla.yaml`**, nie v kóde — keď sa smernica zmení, upravuje
sa ten súbor: tituly garantov (`garanti`), predmety záverečnej práce (`zaverecna_praca`), časti SUZ s kreditmi
a vzormi kódov (`suz`) a kreditové vymedzenie plánov podľa typu programu a typu plánu (`plany`). Načíta ho
`functions/pravidla.py` (nezávisí od kontrol, overí tvar súboru a pri chybe vyhodí `ChybaPravidiel` so všetkými
chybami) do `kontroly.PRAVIDLA`; funkcie kontrol ho čítajú až pri volaní, test ho môže vymeniť. Tvar overuje CI (job
`rules-check`, `pipeline_tests/viable_pravidla.py`). Kópie projektu v testoch (`test_editor_gui`, `test_ci`
v `test_only_warning`) musia priečinok `pravidla/` kopírovať. Vzory kódov sú `fnmatch` bez ohľadu na veľkosť písmen
(`CORE*`, `FSpS:p9*`); kód s fakultou sa porovnáva celý.

**Garanti** (checklist RVH, časť 3) sú chyby obsahu, teda v CI: `kontrola_garanta_programu` — `garant:` z hlavičky
musí mať titul podľa `type` (`garanti/program`; je to chyba celého programu, prázdny garant sa nekontroluje — súbor
zo šablóny ho ešte nemá a mal by byť bez chýb) a `kontrola_garantov_predmetov` — garant predmetu s `p: Z`/`P` podľa
`garanti/predmet` (čo tam nie je, titul predpísaný nemá; `["*"]` = hocijaký garant, aj bez titulu — tak je P v bc,
`LUBOVOLNY_TITUL` v `ma_titul`). Garant predmetu je kľúč `garant` v XML
(šablóna ho vypisuje cez `F_PREDM_GARANT F_JMENA="longname"`, v rovnakom tvare ako `garant:` programu) — v exporte je
**bez úvodzoviek a s čiarkami v mene**, preto ho `nacitaj_xml_text` berie ako celý zvyšok riadku (`_hodnota_garanta`).
Predmet bez garanta v XML sa nekontroluje. Titul sa hľadá ako slovo mena (`ma_titul`), veľkosť písmen nerozhoduje —
zahraničné tituly (`PhD` bez bodiek, `Dr.`, `Dr. rer. nat.`) sú iné slová, a kým nie sú v pravidlách, hlásia sa.

**Kredity plánov** (smernica MU 1/2024 čl. 9–16, checklist RVH časť 4) sú chyby obsahu `kredity_planu` a `suz`, teda
v CI. Smernica pripúšťa výnimky (Učiteľstvo, „primerane“) a súčet je pri textových požiadavkách len dolná hranica —
plán, pre ktorý neplatia, ich zníži na upozornenie v hlavičke (`only_warning: ['kredity_planu:minor', 'suz:single']`;
dnes ho majú `bc_kyber`, `bc_plin`, `bc_poin`, `bc_prog`, `bc_ucit`, `nmgr_bio`, `nmgr_diglin`, `nmgr_plin`, `nmgr_ucit`).
Nový súbor zo šablóny ich má (je rozpracovaný), CI šablón kontroluje len štruktúru. Typ plánu určuje kľúč so zoznamom (`typ_planu`, v kóde — je to význam formátu YAML,
nie smernica): `specializations` = plán so špecializáciou, `variants` = jednoodborový, `major` hlavný a `minor`
vedľajší; **`focs` typ plánu neurčujú** — sú to veľké povinne voliteľné skupiny, z ktorých treba splniť aspoň jednu,
takže program je jednoodborový a štúdium sa kontroluje s každou skupinou zvlášť (variant, ktorý má v `spec:` vlastné
`focs`, sám nie). Kredity sú tie isté ako v porovnaní štúdií (`obsah_studia`, `_kredity_volby`): povinné predmety,
voľby (čo vyžadujú) a položky `nobase` s kreditmi v `sem`. Voliteľné predmety v YAMLe nie sú, preto `plany` overujú,
že povinné + PV sa do plánu zmestia (`spolu`) a že ich je dosť (`min` — v hlavnom pláne zvyšok najviac 25/20
voliteľných, vo vedľajšom žiadny). **Spoločná časť** plánu so špecializáciou je prienik všetkých špecializácií
zoznamu, nie `base:` (`SDIPR` býva v pláne každej špecializácie zvlášť); v nej musí byť záverečná práca aj SUZ.
SUZ (`suz: true` v pláne, len programy v `jazyky_programu`) má tri časti ako v smernici (čl. 5 písm. l):
**všeobecný prehľad** 9 kr. (CORE), **cudzí jazyk** 4 kr. (angličtina `VB035`/`VB036`/`VV064` za 3 a `VB001` English
Exam za 1 — FI programy majú 15 kr. práve s `VB001`) a **telesná výchova** 2 kr. (`FSpS:p9*`); jazyk navyše
telesnú výchovu nenahradí. Predmet alebo voľba patrí do časti, keď všetky jej predmety zodpovedajú vzorom
časti (`_suz`). Názov časti (`nazov`) sa vypisuje, ako je (je to údaj, neprekladá sa). Na dnešných YAMLoch hlási
napr. chýbajúce CORE v `bc_kyber`/`bc_prog` a programy iných fakúlt (`bc_plin`, `nmgr_plin`, `nmgr_bio`,
`bc_poin`), ktorých YAML opisuje len časť od FI.

**Ďalšie pravidlá zo smernice, Rádu kvality a nariadenia vlády 274/2016** (zdroje sú v `zdroje/`), všetko chyby
obsahu, teda v CI:
- `vedlajsi_plan` (`kontrola_vedlajsieho_planu`, smernica čl. 11 ods. 3 a čl. 16 ods. 4) — vedľajší plán smie mať len
  program, ktorý má aj plán typu z `vedlajsi_plan_s` v pravidlách (jednoodborový alebo hlavný). Hlási `bc_ucit`
  (`variants: [minor]` — blok `major` v zozname chýba, to je známa odchýlka; Učiteľstvo má aj výnimku čl. 29).
- `predmety_z` (`kontrola_predmetov_z`, Rád kvality čl. 4 ods. 3 písm. n, checklist časť 4) — každý plán (štúdium ako
  pri kreditoch) má aspoň jeden predmet `p: Z` medzi povinnými predmetmi alebo vo voľbách. Chyba plánu (`PLANOVE`).
  Hlási programy, ktorých YAML opisuje len časť od FI, a `nmgr_diglin`; šablóna ju má tiež (je rozpracovaná).
- `preklad` (`kontrola_prekladov`, Rád kvality čl. 4 ods. 1 — charakteristika je česky aj anglicky) — text vyplnený
  len v jednom jazyku: hlavička (`name`, `desc`, `grad`), popisy plánov (`name`, `desc`, `reco`), názov voľby
  (`refn`) a text v zozname. Prázdne oba nie sú chyba (program zo šablóny). Ako jediný druh celého programu má aj
  zistenia s položkou: názov voľby a text v jej zozname sa označia pri voľbe, ostatné (hlavička, popisy, text
  priamo v bloku) položkou `preklad` v hlavičke, ktorá umlčí všetky. Hromadné označenie preto dáva do hlavičky len
  zistenia bez položky a „→ chyba“ zruší aj položku v hlavičke.
- `garant_programov` (`kontrola_garanta_programov`, nariadenie Hlava II A.1, checklist časť 3) — garant (podľa
  `garantuco`, bez neho podľa mena) smie mať najviac jeden program každého typu; jazykové mutácie (rovnaký `nameCZ`
  a `type`) sa nerátajú. Jediná kontrola naprieč súbormi v obsahu: `kontrola_obsahu(…, ine)` ju robí, len keď dostane
  `ine = ine_programy(subory, okrem=subor)` (súhrny ostatných programov, `suhrny_garantov` ich načíta raz) — tak to
  volá `obsah.py`, záložka Kontrola, editor (`_ine_programy`, cache podľa času zmeny súborov) aj hromadné označenie.

Tlačidlá **„Označiť chyby ako only warning“** a **„Zrušiť všetky only warning“** v záložke Kontrola
(`functions/oznacenie.py`) pracujú nad vybranými súbormi (nič nevybrané = všetky). Označenie pridá
`only_warning: true` položke každej chyby, ktorej druh je zapnutý v „Čo kontrolovať“ (upozornenia nie sú chyby,
tie nie), chyby celého programu a plánov do zoznamu v hlavičke (`oznac_program`, kredity a SUZ so štúdiom); opakuje sa, kým pribúdajú —
po označení chýb štruktúry sa prvýkrat skontroluje obsah. Zrušenie odstráni `only_warning` zo všetkých predmetov
a volieb aj z hlavičky (predmet bez ďalších údajov sa vráti na holý kód). Oboje najprv ukáže
návrh s diffom, zapisuje sa až po potvrdení cez `uprav_text` (ako editor — dotknutá položka sa prepíše celá) a súbor
zmenený medzitým na disku sa preskočí. Ktorú položku označiť, vie hlásenie samo: `Zistenie.polozka` je cesta
`(blok, i)` alebo `(blok, i, j, …)` do zoznamu voľby; text a odkaz vo voľbe označia voľbu, text a odkaz priamo v bloku
a chyby celého programu majú `None` (`_oznacitelna` v `kontroly.py`). Nové hlásenie o položke má dostať aj štvrtý
argument `Zistenie(text, druh, only_warning, polozka)`, inak ho tlačidlo neoznačí.

Záložka „Vytvor nový“ (`functions/zalozka_novy.py`) vezme šablónu zo `sablony_yaml/`, nechá zadať
priečinok a názov súboru a vytvorí jej kópiu; potom prepne do Editora YAML s týmto súborom. Názov, ktorý už je v inom priečinku `yaml/`, odmietne — katalóg sa volá podľa názvu súboru a CONVERT by jeden prepísal druhým. Šablóny kontroluje CI (`pipeline_tests/viable_sablony.py`, job `yaml-templates-check`).

**`only_warning`** (v editore checkbox „only warning“ pri predmete aj voľbe) je pre problémy, ktoré v programe majú zostať. `Zistenie` s `only_warning` vracajú `only_warning_struktury` / `only_warning_obsahu` namiesto `kontrola_struktury` / `kontrola_obsahu`, takže nezhodí CI ani nezastaví uloženie; CI ho vypíše ako `WARNING`, v aplikácii je to upozornenie: editor ho ukáže priebežne v paneli aj v dialógu pri uložení, oranžovo v zozname „Nesedí s XML“ pod tabuľkou, a záložka Kontrola v skupine Upozornenia (keď je zapnutý jeho druh aj prepínač „Hľadať aj varovania“). Pri voľbe platí aj pre predmety a odkazy v jej zozname a pri rovnomenných voľbách stačí na jednej kópii (`volba_obsah`), inak je to pre každý výskyt zvlášť, ako `sem`. **Neplatí, keď spadne generátor** (`sem: 7`): katalóg by nevznikol, súbor teda neprejde. Chyby celého programu z `PROGRAMOVE` sa označujú v hlavičke (v editore v „Upraviť hlavičku“ checkbox pre garanta
a výber štúdií pre kredity a SUZ — `_uprav_only_warning`; nový kľúč hlavičky zapíše `uprav_text` za posledný kľúč hlavičky, prázdny zoznam kľúč zmaže). Neoznačiteľné zostávajú ostatné chyby celého programu (`type_programu`, `spec_popis`, `focs_kruh`, neplatný YAML) a odkaz priamo v bloku. Nové hlásenie o položke má dostať tretí argument `Zistenie(text, druh, only_warning)`, inak ho checkbox neovplyvní.

**CI** (`.gitlab-ci.yml`) má dve stage. `validate` = čo rozbije funkcionalitu: štruktúra YAMLov (`viable_yaml.py` → `kontrola_struktury`, plus `kontrola_nazvov` — rovnaký názov súboru v inom priečinku, ktorý odmieta „Vytvor nový“, a zhoda matice `content-check` s `DRUHY_OBSAHU`), šablóny, XML, súbor pravidiel (`viable_pravidla.py`); keď zlyhá, `content` sa nespustí. `content` = job `content-check` cez `parallel: matrix`, jeden pre každý kľúč `DRUHY_OBSAHU` (`pipeline_tests/obsah.py <druh>`); každý prejde všetky YAMLy a vypíše všetky nálezy naraz. Nový druh obsahu treba pridať aj do matice (inak zlyhá `viable_yaml.py`). **Čo aplikácia hlási ako chybu, musí zhodiť pipeline** — editor aj záložka Kontrola volajú tie isté funkcie z `kontroly.py`; overuje to `test_streamlit_ci.py`. Novú kontrolu preto nepíš len do GUI. Upozornenia (`DRUHY_UPOZORNENI`) v CI nie sú.

## Testy

- `test_yaml_to_json.py` — `ocakavany_katalog()` je **nezávislá** implementácia pravidiel z
  tohto súboru; porovnáva sa s generátorom presne (aj poradie). Na všetkých YAMLoch musí sedieť.
- `test_ulozenie.py` — náhodné úpravy funkciami editora (presuny, bunky, pridanie/zmazanie,
  voľby, texty, odkazy, hlavička s „zlými“ textami ako `yes`, `a: b`, `# x`, špecializácie);
  overí, že `uprav_text` zapíše presne upravený program, nezmenené kľúče ostanú bajt po bajte
  a ak kontrola zmenu pustí, katalóg = `ocakavany_katalog`. Plus `test_zle_hodnoty`: zlé `sem`,
  `type`, `credits`, `p` musí kontrola zastaviť.
- `test_only_warning.py` — `only_warning` v kontrolách a funkciách editora, v katalógu (nesmie ho zmeniť), hromadné označenie / zrušenie (`test_hromadne`) a skripty CI na kópii projektu; na skutočných YAMLoch s označeným všetkým musia prejsť všetky joby.
- `test_editor_gui.py` — Streamlit `AppTest` na kópii projektu (yaml/ sa nemenia): pevné
  scenáre a `s_nahodne` (náhodné kombinácie akcií). Po každej akcii porovná stav editora
  s programom, ktorý si test upraví sám priamo v slovníku; po uložení súbor, zmenené riadky
  a katalóg. AppTest nepozná `data_editor` ani stav záložiek a expanderov — test ich posiela pri každom
  behu (ako prehliadač), inak by sa úpravy buniek strácali len v teste. `s_zatvorenie` a náhodná
  akcia `zatvor` overujú, že úpravy prežijú zatvorenie bloku a prepnutie záložky.

`tests/compare.py` je spoločná porovnávacia logika. **Na poradí položiek pod tým istým
uzlom nezáleží** — zoznamy sa porovnávajú ako multimnožiny (vrátane násobnosti).
`normalizuj()` zahadzuje prázdne hodnoty, takže chýbajúci a prázdny kľúč sú to isté.

## Stav a známe odchýlky

`python tests/run_tests.py` je zdroj pravdy. Referencie v `support_jsons/` sú **tohtoročné šablóny**
(nahradené 2026-11-08; minuloročné sú v git histórii). YAMLy sa podľa nich prepísali tak, aby
generátor vyrobil čo najpresnejšie to isté — aktuálne **7 rozdielov** v 6 súboroch, všetky
**akceptované** (nie je ich čo opravovať v YAMLe); `run_tests.py` ich vypíše ako 8 riadkov, lebo
nesediaca položka je raz CHYBA a raz NAVYŠE:

| program | × | čo to je |
|---|---|---|
| `bc_ucit`, `nmgr_ucit` | 1+1 | `plan` pre `major`, ktorý `variants` neuvádza |
| `nmgr_tei` | 1 | `plan` pre `alg`, ktorá nie je v `specializations` |
| `nmgr_pskb_en` | 1 | `plan` pre `net`, ktorá nie je v `specializations` |
| `nmgr_bio`, `nmgr_plin` | 1+1 | chybu má **referencia** (`type: bc`), YAML má správne `nmgr` |
| `nmgr_swing` | 1 | `PA017` má v YAMLe `completion: k` navyše (XML ho neponúka, preto `only_warning`) |

**Plán pre špecializáciu mimo zoznamu sa vedome negeneruje** — generátor dáva `plan` len
špecializáciám zo zoznamu (`focs`/`variants`/`specializations`) a tak to ostane.

**Anglické verzie programov sú samostatné YAMLy** (`yaml/nmgr/nmgr_{pskb,rsss,umi,viz}_en.yaml`,
vznikli kópiou českej verzie). Sú to tie isté programy s `lang: EN` a s podmnožinou obsahu (bez
predmetov vyučovaných len česky, `pskb_en` bez špecializácie `net` v zozname; `viz_en` sa líši len
v `lang`). Zmenu, ktorá platí pre obe verzie, treba urobiť v oboch súboroch. `nameCZ` majú rovnaký
ako česká verzia — hľadanie predmetu preto k programu s `lang` iným než `CZ` pripíše jazyk.

Prepisom podľa nových referencií sa vrátili aj minuloročné obsahové rozhodnutia, ktoré
referencia nemá (`PB154` v `bc_inf` znova v 1. semestri, `PV080` už nie je v `minor`, `IB000`
v `bc_prog` bez `credits`/`completion`, `SDIPR` v `nmgr_rsss` znova `nobase`, `voluntary`
v `bc_kyber` v pláne bez `credits: 0`).

**XML so zoznamom predmetov** hľadá `najdi_xml` (`kontroly.py`): jediný `.xml` v `subjects/` s hocijakým názvom,
a keď ich je viac, `prezentator.xml`; inak `FileNotFoundError` (CI ju v `viable_xml.py` vypíše ako chybu, aplikácia
hlási, že XML sa nepodarilo načítať).

Nové referencie obsahujú predmety, ktoré `subjects/prezentator.xml` nepozná (napr. PV248,
PV249, PV288 v piatich programoch) a mŕtve voľby (`chipprog`, `ekon`, `progsw`, `gra`,
`connect` — sú v `choices`, nič ich nepoužíva); joby `content-check` preto padajú, kým sa
XML neaktualizuje alebo sa nálezy neoznačia ako `only_warning`.

Referenčné katalógy obsahujú aj preklepy, ktoré generátor vedome reprodukuje, lebo sú
v referencii (`Programing`, `Quality assuarance` v `support_jsons/nmgr_swing_cz.json`,
`Volba Semináře` oproti podobe `Volba semináře` v CSV exportoch).

## Čo zostalo po CSV šablónach

Generátory `functions/yaml_to_kontrolni.py` a `functions/yaml_to_akreditace.py` sú
**zmazané**. V git histórii (commit `9c3adf9` a starší) sú aj s testami a s rozpisom
všetkých odchýlok voči `csv/KS26.csv`, `csv/ASB26.csv` a `csv/ASN26.csv` — vrátane
analýzy, ktoré rozdiely sa z YAMLu riešiť nedali (`POKYNY`, `POZADOVANE_UKONCENI`,
zastarané plány, uzly generované z databázy predmetov ISu). Tam treba siahnuť, keď sa
k šablónam budeme vracať alebo keď ich bude treba opísať v texte práce.

Po nich ostalo na disku, nič z toho už `main.py` nepoužíva:

- `csv/` — referenčné exporty z ISu
- `functions/header.py`, `codes_of_facults.py`, `cores.py`, `nazvy_v_sablonach.py`,
  `vnorene_volby.py`, `test.py`
- `tests/test_csv.py` a CSV polovica `tests/compare.py` (`nacitaj_csv`, `IGNOROVANE_STLPCE`)

Z YAMLov boli zahodené údaje, ktoré čítali len CSV generátory: `ukonceni:`, `min_kredit:`,
`uzel_akreditace:`, `skip: ["kontrolni"]`, `faculty_code:`, `name_sablona_akreditace:`,
`name_sablona_kontrolni:`, `name_sekce_program:`, `name_sekce_specializace:`, `akreditCZ:`,
`akreditEN:`. Sú v git histórii — `git show 9c3adf9:yamls/nmgr/nmgr_swing_cz.yaml`
(do premenovania priečinkov sa `yaml/` volalo `yamls/` a `support_jsons/` `jsons/`).

## Písomná časť (`pisomna_cast/`)

Text práce je jediný súbor `fi-pdflatex.tex` (šablóna `fithesis4`, `main=slovak`), bibliografia
`literatura.bib`. Preklad: `latexmk` alebo `pdflatex` v tomto priečinku (TeX Live je na
`D:\texlive\2026`). Pomocné súbory (`.aux`, `.pdf`, `.toc` …) sú trackované, takže sa pri commite
menia aj ony. Pri úprave `.tex` **vždy over, že sa to preloží** — kontrola skončí na prvej chybe a
PDF vôbec nevznikne; prekladať sa dá na kópii v scratchpade (stačí `.tex`, `fithesis4.cls`,
`literatura.bib`, `latexmkrc`).

Obrázky sú v `pisomna_cast/obrazky/` (9 screenshotov záložiek, `\includegraphics[width=\textwidth]`).
Snímali sa z aplikácie spustenej nad **kópiou projektu** (aby klikanie nemenilo `yaml/`) cez Playwright
v Edge: `--theme.baseFontSize 18`, viewport 1390 px, `device_scale_factor=2`, skrytý toolbar
Streamlitu. Šírka a písmo sú kompromis — pri širšom okne je text v PDF nečitateľný, pri užšom sa
orezáva prepínač jazyka. Chyby na obrázku `ulozenie.png` sú do kópie pridané zámerne (`PV9999`, `PA053`
so zlým semestrom). `kontrola.png` a `novy.png` (2026-11-30) sú snímané v Linuxe cez Playwright Chromium
(`.venv`), s tými istými nastaveniami a so skrytou hlavičkou Streamlitu. Kontrola ukazuje skutočné chyby
z kontrol smernice (`bc_ucit_cz` rozbalený, `nmgr_swing_cz` zbalený). Streamlit sa posúva vo vnútornom
kontajneri, preto `full_page` nestačí: treba vysoký viewport a orezať biely spodok (`clip`).
`editor.png` a `editor_volba.png` (2026-12-08) sú snímané nad kópiou projektu, v ktorej sa **`nobase`
a odkaz na voľbu nevykresľujú** — skryje ich `"nobase": None` v `column_config`, prázdny stĺpec namiesto
checkboxu v hlavičke voľby a vynechané tlačidlá „＋ Odkaz na voľbu“; `editor.png` je orezaný od prepínača
jazyka (y = 64) po koniec zoznamu „Nesedí s XML“, `editor_volba.png` je snímka samotného orámovaného
kontajnera voľby `progbase`. Vyšší orez sa do strany aj s popisom ešte zmestí, ďalší riadok už nie.

`python pisomna_cast/normostrany.py` vypíše rozsah textu v normostranách (1 800 znakov s
medzerami) celkovo aj po kapitolách. Počíta telo od `\chapter*{Úvod}` po `\printbibliography`,
takže bez titulky, vyhlásenia, zhrnutia, obsahu, zoznamov, bibliografie a **prílohy**; ukážky kódu
(`verbatim`, `lstlisting`, aj súbory vložené cez `\lstinputlisting`) vypisuje zvlášť a do rozsahu
textu ich nepridáva. Stav 2026-12-08: **36,8 ns textu** (38,6 s ukážkami).

**Výpisy YAMLu a JSONu** sa vkladajú zo súborov (`\lstinputlisting[style=vypis]{…}`), nepíšu sa do
`.tex` — tak sa nemôžu rozísť so skutočnosťou. Štýl `vypis` je v preambule.
**`listings` padá na UTF-8 vnútri ukážky** (`ročně` → `Invalid UTF-8 byte`), preto má štýl `literate`
mapovanie diakritiky; **znak, ktorý v ňom nie je, zhodí preklad**, a vtedy ho treba doplniť. Ukážka
exportu z prezentátora zostala v `verbatim` (bola tam skôr, než štýl vznikol). `upquote` drží vo
výpisoch rovné apostrofy (`'111111'`, nie `’111111’`).

**Príklad, na ktorom text vysvetľuje oba formáty, je v `pisomna_cast/priklad/`** — vymyslený program
s `variants` (`uni`, `major`, `minor`), zostavený tak, aby na 60 riadkoch ukázal všetky zápisy
formátu, ktoré text opisuje. `ukazka.yaml` je zdroj a vkladá sa celý; `ukazka.json` z neho vyrobí generátor (postup je
v `priklad/README.md`); `ukazka_katalog.json` a `ukazka_plan.json` sú **ručne skrátené** úryvky toho
istého katalógu pre výpisy v kapitolách 1 a 2 (vynechané časti sú `...`) — po zmene `ukazka.yaml`
ich treba zosúladiť. Program nie je v `yaml/`, takže kontroly ani CI o ňom nevedia.

**`nobase:` a odkaz na voľbu (`{choice: X}`) sa v práci nespomínajú vôbec** (rozhodnutie 2026-12-08) —
sú to komplexné veci, ktoré v texte nemajú byť opísané ani ukázané v príklade. Nemá ich preto ani
`priklad/ukazka.yaml` a vypadli aj z chýb štruktúry („odkaz na voľbu, ktorá v súbore nie je“), z opisu
druhov obsahu („len do rozvrhu“ bez semestra) a zo stĺpcov tabuľky predmetov v opise editora. Pri
ďalších úpravách textu ich nepridávaj. Preto sú aj snímky editora z kópie projektu, v ktorej sa
nevykresľujú (vyššie) — zapísané je to v `nezhody_s_kodom.md` ako bod 19.

**Príloha nie je napísaná a text sa na ňu už neodvoláva** (odkaz `\ref{app:priklad}` z 1. kapitoly
zrušený 2026-12-08, preklad je bez nevyriešených `\ref`). Mala to byť A „Obsah elektronickej prílohy“
a B „Príklad skutočného programu“ s celým `nmgr_swing_cz.yaml` a prvými 62 riadkami jeho katalógu.
`nmgr_swing_cz.yaml` má ale na riadku 67 `nobase: true`, takže ak príloha vznikne, treba vybrať program
bez `nobase`.

### Členenie, na ktoré text smeruje (stav 2026-12-07)

1. **Súčasný stav a možnosti riešenia** — prehľad a kontext, možné formáty, popis katalógu JSON
   (presunutý sem z neskoršej kapitoly) aj s výpisom vymysleného katalógu
2. **Návrh formátu YAML** — formát v rozsahu, v akom je potrebný na prevod do JSON: presunutie
   volieb, zmena kľúča, **štruktúra súboru** (celý vymyslený program vo výpise) a `sem`
3. **Kontroly** — ako overujeme správnosť a odhaľujeme chyby: zdroj pravdy, overovanie oproti XML,
   pravidlá smernice a Rádu kvality, **druhy zistení** (štruktúra / obsah / upozornenia), pipeline
4. **Implementácia a aplikácia** — generátor, Streamlit GUI, editor

Rozdelenie je zmysluplné (*čo ukladáme → ako overujeme, že je to správne → ako to človek
používa*). 3. kapitola sa volá „Kontrola správnosti“ a oddelenie kontroly údajov od overenia
nástroja v nej ešte nie je urobené. 4. kapitola („Implementácia a~aplikácia“, napísaná 2026-11-25)
má úvod o Pythone a Streamlite, sekciu o generátore (aj opačnom prevode), sekciu „Webová aplikácia“
s podsekciou ku každej zo šiestich záložiek a sekciu „Overenie nástroja“ (porovnanie
s referenčnými katalógmi a prehľad testov) — tá nesie `\label{sec:overenie}`, na ktorý sa odvoláva
1. kapitola.

### Nezhody textu s implementáciou

`pisomna_cast/nezhody_s_kodom.md` je zoznam miest, kde text tvrdí niečo iné než kód. **Vedome sa
neopravujú priebežne** — praktická časť sa môže ešte zmeniť a na konci sa rozhodne, či sa upraví
text alebo kód. Keď pri kontrole textu nájdeš ďalšiu takú nezhodu, dopíš ju tam (a text nemeň).

### Otvorené úpravy textu (nie sú urobené, čaká sa na ne)

- V 1. kapitole dať **popis katalógu pred sekciu „Možné formáty“** — porovnanie formátov sa už na
  štruktúru katalógu odvoláva a popis nesie motiváciu, ktorá má stáť pred výberom.
- V 1. kapitole **odkomentovať odstavec zavádzajúci termín *špecializácia*** (zastrešuje
  `specializations`/`focs`/`variants`). 2. kapitola na tom termíne stojí, inak nie je zavedený.
- 3. kapitola musí oddeliť **kontrolu údajov** (`kontroly.py`, druhy zistení, `only_warning`, CI) od
  **overenia nástroja** (porovnanie s referenčnými katalógmi, testy). Výsledky a diskusia odchýlok
  patria na koniec práce, nie do návrhu.
- V sekcii „Zmena kľúča v požiadavkách“ je zvyklosť *veľké písmeno = predmet, malé = voľba*
  opísaná len ako pomôcka pre čitateľa, lebo generátor ju nepoužíva — `rozober()` rozhoduje podľa
  obsahu položky. Ak má byť záväzná, treba ju doplniť do `functions/yaml_to_json.py`; v `.tex` je
  na to `%% TODO`.
- Sekcia „Overenie nástroja“ má zastarané čísla: píše **15 presne a 6 súborov s rozdielmi**.
  `tests/run_tests.py` dnes hlási **21 programov, 14 presne, 7 rozdielov v 7 súboroch** (8 riadkov
  výpisu, `nmgr_swing` má jeden rozdiel na dvoch riadkoch). Tabuľka `tab:odchylky` je správna,
  nesedí len veta nad ňou.

### Konvencie textu

- **Autorský plurál** („urobili sme“, „pridávame“), nikdy druhá osoba; minulý čas pre rozhodnutia,
  prítomný pre opis formátu.
- Termíny podľa smernice MU 1/2024 (čl. 5–7, zavedené v 1. kapitole s `\cite{smernica}`):
  **študijný program** sa skladá zo **študijných plánov** — tak sa volá každá položka `spec` (nie
  podprogram, nie špecializácia); typy plánu: jednoodborový, **so špecializáciou** (`specializations`,
  slovo *špecializácia* len pre ne), **hlavný/vedľajší** (`major`/`minor` vo `variants`). `focs` sú
  **zamerania** — veľké povinné bloky, nie typ plánu. Kľúč `plan` je **odporúčaný priebeh štúdia**, nikdy
  holé „plán“ (to je študijný plán). **Voľba** je zavedená raz ako povinný blok smernice s povinne
  voliteľnými predmetmi, ďalej len *voľba*. Profil `P` = predmet profilujúceho základu, `Z` = základný
  teoretický predmet profilujúceho základu. Záložka „Porovnanie štúdií“ porovnáva študijné plány.
  **Referenčné katalógy** pre exporty v `support_jsons/`. Predpisy sú v bibliografii ako `smernica`,
  `checklist`, `radkvality` (Řád kvality studijních programů MU) a `narizeni` (nariadenie vlády
  274/2016 Sb.) — všetky štyri sú v PDF aj v `zdroje/`.
- `~` ako nezlomiteľná medzera po jednoslovných predložkách a v `IS~MU`, `FI~MUNI`.
- Kódy a kľúče v `\texttt{}`; celé ukážky YAMLu a JSONu sa vkladajú zo súborov
  (`\lstinputlisting[style=vypis]`), nepíšu sa do `.tex`.

### Pasce LaTeXu, na ktoré text už narazil

- **`_` mimo matematického režimu je fatálna chyba** (`! Missing $ inserted`). Všeobecný tvar zápisu
  písať matematicky: `$s_1,s_2,\dots,s_n/k_1,k_2,\dots,k_n$`.
- **Zložené zátvorky sa bez escapovania nevytlačia** — YAML ukážka musí byť
  `\texttt{SBAPR: \{sem: "5,6/5,5"\}}`, inak sa `{ }` stratí.
- **Dvojitá úvodzovka pred písmenom je v `babel`-slovak skratka pre prehlásku** — z `"IB000"` sa
  vysádza `ÏB000`. Pred číslicou je neškodná. Úryvky JSON/YAML s úvodzovkami okolo slov písať cez
  `\lstinline|...|`; dlhý úryvok nechať v `\texttt{}` — ten sa smie zalomiť v medzere, `\lstinline` nie.
- **Obrázky utekali do ďalšej podsekcie** (porovnanie štúdií skončilo v Editore). Pred každou podsekciou záložiek
  vo 4. kapitole je preto `\FloatBarrier` (balík `placeins`); novej podsekcii s obrázkom ho treba dať tiež.
  Snímky sú vysoké (až 83 % strany), preto sú v preambule uvoľnené `\topfraction` a spol. a `figure` stojí v kóde
  **pred** odsekom, ktorý naň odkazuje — za odsekom sa obrázok presunul až za celý text podsekcie.
- **Dlhý `\texttt{}` uprostred odseku pretečie okraj** (`\texttt{specializations}` v jednej vete s dvoma
  ďalšími kľúčmi dal Overfull 23 pt). Vetu treba preskladať; kontrola je `grep -c Overfull` v `.log`
  — pred úpravou ich bolo 8, po úprave musí byť rovnako.
- Odkazy: `\label{kap:yaml}`, `\label{kap:overenie}`, `\label{sec:formaty}`. Na kapitolu, ktorá ešte
  neexistuje, radšej „v nasledujúcej kapitole“ než nedefinované `\ref`.

## Pasce

- Výstupný adresár `json/` je **trackovaný** (nahráva sa do gitu so zdrojovými YAMLmi); cieľový priečinok si
  prevod vytvorí sám, zdrojový musí existovať. `generated_yamls/` (v `.gitignore`) už píše len
  `tests/test_json_to_yaml.py`.
- **„JSON → YAML“ zapisuje do trackovaného `yaml/`**, a to priamo doň (podpriečinky zdroja sa
  neprenášajú) — vzniknú teda súbory s rovnakým názvom, aké sú v `yaml/{bc,nmgr}/`, čo
  `kontrola_nazvov` hlási ako chybu a CONVERT ako „už vzniká z“. Predvolené „preskočiť“ ich
  nezastaví (názov v koreni sa s názvom v podpriečinku nebije), takže po takom prevode treba
  vzniknuté súbory z `yaml/` uprátať — `git status` ich ukáže.
- `yaml/` je trackované, takže sa dá vrátiť (`git diff`, `git show <commit>:yaml/…`; pred
  premenovaním priečinka `git show <commit>:yamls/…`).
  Pri hromadnej úprave si aj tak urob kópiu a over ju porovnaním vygenerovaných
  katalógov pred a po zmene — to je jediná kontrola, ktorá zachytí, že sa YAML síce
  naparsoval, ale znamená niečo iné.
- GUI vykresľuje **len otvorenú záložku a otvorené expandery** editora (`on_change="rerun"`,
  `.open`) — inak sa pri každom kliknutí posielalo ~20 MB (výber zo 15 tisíc predmetov v každom
  bloku a voľbe). Streamlit hodnoty nevykreslených widgetov zahodí, preto: výbery v `ZACHOVANE`
  (`main.py`) sa prepisujú do session na začiatku behu a blok editora, ktorý sa v predošlom behu
  nevykreslil, dostane nový základ zo `stav["dict"]` (`_uprav_blok`, počítadlo `novy_beh()`).
  Nový widget, ktorého hodnota má prežiť prepnutie záložky, treba pridať do `ZACHOVANE`
  (checkboxy záložky Kontrola sa zachovávajú podľa predpony `KLUC_DRUHU`).
  Výber „Pridať predmet“ (~1 MB možností) má kľúč **bez verzie bloku** (`kl_vyberu` v `edituj_zoznam`):
  Streamlit nezmenený prvok znova neposiela, s novým kľúčom by ho pri každom pridaní voľby či textu
  poslal a prehliadač vykreslil za každý zoznam v bloku (zamrznutie na ~2 s).
- `_slovniky()` (XML predmetov) je `st.cache_resource` — všetci volajúci dostanú **ten istý** objekt,
  nič doň nesmie zapisovať. (`cache_data` by pri každom volaní, teda za každý otvorený blok, kopírovala ~2,6 MB.)
- Hľadanie predmetu (`hladaj` v `zalozka_hladanie.py`) chytá výnimku pri každom súbore zvlášť —
  rozpracovaný YAML zo šablóny (prázdne `base:`) predtým zhodil hľadanie vo všetkých programoch.
- V scenároch `test_editor_gui.py` neimportuj `functions` priamo: AppTest nechá v `sys.modules` moduly z kópie
  projektu, ktorú predošlý scenár zmazal (`FileNotFoundError` na `subjects/prezentator.xml` len v celom behu).
  Výsledky ber z aplikácie (napr. `session_state["kontrola_vysledky"]`).
- Výstup obsahuje češtinu; skripty v `tests/` si preto nastavujú
  `sys.stdout.reconfigure(encoding="utf-8")`. Pri vlastných skriptoch na to mysli tiež.
