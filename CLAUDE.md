# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## O čo ide

Bakalárska práca (Lukáš Mateička, FI MUNI). Informácie o študijných programoch FI sa dnes
udržiavajú vo viacerých formátoch oddelene. Cieľom je uložiť ich **raz** do YAML (`yamls/`)
a formáty z nich generovať.

Aktuálne nás zaujíma **jediná dvojica: YAML → JSON katalóg**. Súbory v `jsons/` sú
**referencie** (exporty z ISu) — merítko, či generátor produkuje to, čo má. Nikdy ich
needituj kvôli zhode s výstupom; opravuje sa YAML alebo generátor.

Generovanie CSV šablón (kontrolné KS26, akreditačné ASB26/ASN26) bolo **zrušené** — pozri
sekciu „Čo zostalo po CSV šablónach“ na konci.

## Príkazy

```bash
python main.py             # spusti Streamlit GUI (konvertovanie yamls/ -> generated_jsons/, vyhladavanie predmetu)
python tests/run_tests.py  # vygeneruje katalogy (yaml_to_json) a porovna ich s referenciami
python tests/run_tests.py -v   # + vypis jednotlivych rozdielov
python tests/test_jsons.py     # len porovnanie, bez generovania
python tests/test_yaml_to_json.py   # generator vs. nezavisla implementacia pravidiel (presna zhoda)
python tests/test_ulozenie.py [pocet] [seed]   # nahodne upravy ako v editore -> ulozenie -> katalog
python tests/test_editor_gui.py [filter] [-nPOCET -sSEED]   # klikanie v editore (AppTest), kopia projektu
```

Závislosti sú v `requirements.txt` (**PyYAML**, **streamlit**, **pandas**) —
`python -m pip install -r requirements.txt`. `main.py` je teraz Streamlit appka — pri spustení
bez bežiaceho streamlit runtime sa reštartuje sám cez `streamlit.web.cli` a otvorí GUI
v prehliadači (preto ho `run_tests.py` nespúšťa, ale volá `yaml_to_json()` priamo). Tlačidlo „CONVERT“ v GUI zavolá `yaml_to_json()` pre každý súbor v zadanom
priečinku; pole „subor na vyhladanie“ vypíše, v ktorých programoch/zameraniach sa daný
predmet (kód) nachádza (`find_subject()`). Testy nie sú pytest, sú to obyčajné skripty —
návratový kód 0 znamená úplnú zhodu s referenciami.

## Tok dát

```
yamls/{bc,nmgr}/*.yaml  ── yaml_to_json() ──→  generated_jsons/<program>.json
```

Jeden YAML = jeden program = jeden JSON katalóg. `main.py` je Streamlit GUI okolo
orchestrácie: po kliknutí na „CONVERT“ prejde oba adresáre a pri každom súbore zavolá
`yaml_to_json()`. Výnimku chytá pri každom súbore zvlášť (vypíše jej text cez `st.toast`,
nie traceback), aby jeden pokazený YAML nezhodil celý beh — keď niečo záhadne chýba,
zavolaj generátor priamo.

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

## Editor YAML (záložka v GUI)

`functions/editor_yaml.py` (UI), `editor_predmety.py` (tabuľka predmetov ↔ zoznam v YAMLe),
`ulozenie.py` (zápis). Upravujú sa zatiaľ **predmety priamo v zozname** `base:` / bloku
špecializácie, **voľby** (aj ich zoznam predmetov), **texty**, **odkazy** na voľbu, hlavička a
**špecializácie** (`functions/editor_spec.py`): popisy v `spec:`, `focs:`, členstvo v zozname,
premenovanie, pridanie a zmazanie. Premenovanie zmení kľúč bloku aj v `spec:` na mieste a tiež
zoznamy, `focs:` a predpony v `sem: "dev:2 ops:1"`; zmazanie odstráni aj tieto predpony. Poradie položiek sa mení prepísaním pozície (stĺpec `#` v tabuľke predmetov, číslo `#` pri voľbe/texte/odkaze; jedno číslovanie pre celý zoznam bloku, resp. zoznam voľby) — `presun()` v `editor_predmety.py`. Zmenená položka sa v súbore prepíše celá. Ukladanie **neprepisuje celý
súbor** — v pôvodnom texte nahradí iba zmenené položky zoznamov (komentáre a zalomenie
ostanú), výsledok overí `safe_load == upravený program`. Kontroly pri ukladaní sú v
`functions/kontroly.py` (tie isté volá CI): najprv štruktúra (aj `kontrola_volieb` a `kontrola_specializacii` — každá špecializácia zo zoznamu a z `focs:` má popis v `spec:`, `focs:` netvoria kruh), potom obsah (existencia a vypísanosť predmetov — XML obsahuje len predmety vypísané v obdobiach zo šablóny a `semester` je najnovšie z nich (`jaro 2027`); `nevypisuje_sa` chce každý semester → najnovšie obdobie, raz ročne alebo neuvedené → posledné 2, raz za dva roky → posledné 4; `kontrola_rozvrhu` — položka „len do rozvrhu“, v YAMLe `nobase: true`, musí mať `sem`, okrem voľby, na ktorú odkazuje iná voľba; v editore sa `nobase` ukazuje ako „len do rozvrhu“ — a `kontrola_semestrov` — `sem` predmetu musí sedieť s `pravidelnost`/`semester` z XML: raz za rok (aj neuvedená pravidelnosť) = nepárny semester v podzim, párny v jaro); chyby vzniknuté úpravou sa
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

Záložka „Kontrola“ (`functions/zalozka_kontrola.py`) spustí tie isté kontroly nad vybranými YAMLmi a navyše `kontrola_upozorneni` (zadané `credits`/`completion` iné než doporučené v XML; editor ich nekontroluje). Každé hlásenie je `Zistenie` — `str` s atribútom `druh` (kľúče v `DRUHY_STRUKTURY`, `DRUHY_OBSAHU`, `DRUHY_UPOZORNENI` v `kontroly.py`); checkboxy v záložke filtrujú výpis podľa druhu, chyby sú predvolene zapnuté, upozornenia vypnuté. Nové hlásenie v kontrolách treba vytvoriť ako `Zistenie(text, druh)`, inak sa v záložke neukáže.

Záložka „Vytvor nový“ (`functions/zalozka_novy.py`) vezme šablónu zo `sablony_yaml/`, nechá zadať
priečinok a názov súboru a vytvorí jej kópiu; potom prepne do Editora YAML s týmto súborom. Šablóny kontroluje CI (`pipeline_tests/viable_sablony.py`, job `yaml-templates-check`).

**CI** (`.gitlab-ci.yml`) má dve stage. `validate` = čo rozbije funkcionalitu: štruktúra YAMLov (`viable_yaml.py` → `kontrola_struktury`), šablóny, XML; keď zlyhá, `content` sa nespustí. `content` = job `content-check` cez `parallel: matrix`, jeden pre každý kľúč `DRUHY_OBSAHU` (`pipeline_tests/obsah.py <druh>`); každý prejde všetky YAMLy a vypíše všetky nálezy naraz. Nový druh obsahu treba pridať aj do matice. Upozornenia (`DRUHY_UPOZORNENI`) v CI nie sú.

## Testy

- `test_yaml_to_json.py` — `ocakavany_katalog()` je **nezávislá** implementácia pravidiel z
  tohto súboru; porovnáva sa s generátorom presne (aj poradie). Na všetkých YAMLoch musí sedieť.
- `test_ulozenie.py` — náhodné úpravy funkciami editora (presuny, bunky, pridanie/zmazanie,
  voľby, texty, odkazy, hlavička s „zlými“ textami ako `yes`, `a: b`, `# x`, špecializácie);
  overí, že `uprav_text` zapíše presne upravený program, nezmenené kľúče ostanú bajt po bajte
  a ak kontrola zmenu pustí, katalóg = `ocakavany_katalog`. Plus `test_zle_hodnoty`: zlé `sem`,
  `type`, `credits`, `p` musí kontrola zastaviť.
- `test_editor_gui.py` — Streamlit `AppTest` na kópii projektu (yamls/ sa nemenia): pevné
  scenáre a `s_nahodne` (náhodné kombinácie akcií). Po každej akcii porovná stav editora
  s programom, ktorý si test upraví sám priamo v slovníku; po uložení súbor, zmenené riadky
  a katalóg. AppTest nepozná `data_editor` ani stav záložiek a expanderov — test ich posiela pri každom
  behu (ako prehliadač), inak by sa úpravy buniek strácali len v teste. `s_zatvorenie` a náhodná
  akcia `zatvor` overujú, že úpravy prežijú zatvorenie bloku a prepnutie záložky.

`tests/compare.py` je spoločná porovnávacia logika. **Na poradí položiek pod tým istým
uzlom nezáleží** — zoznamy sa porovnávajú ako multimnožiny (vrátane násobnosti).
`normalizuj()` zahadzuje prázdne hodnoty, takže chýbajúci a prázdny kľúč sú to isté.

## Stav a známe odchýlky

`python tests/run_tests.py` je zdroj pravdy. Aktuálne **30 rozdielov v katalógoch**
(7 zo 16 programov sedí presne). Generátor sedí na všetkých YAMLoch s `test_yaml_to_json.py`,
rozdiely voči referenciám sú teda v obsahu YAMLov.

**13 rozdielov pribudlo úpravami YAMLov** (commity `95e2169`, `9b85adf`, `118067b`) — obsahové
rozhodnutia, nie chyby generátora:

| program | × | čo to je |
|---|---|---|
| `bc_inf` | 5 | `PB154` v semestri 3 (referencia 1), `PV080` pridaný do `minor` |
| `bc_prog` | 3 | `IB000` má `credits: 4, completion: z`; `lowprog` má v zozname `{choice: highprog}` |
| `nmgr_rsss` | 1 | `SDIPR` stratil `nobase: true` (v `9b85adf`), je teda v `base` — **pravdepodobne omyl**, všade inde `nobase` má |
| `nmgr_swing` | 4 | `progdev` má zakomentovaný `sem`, namiesto neho `IA014: {sem: 1}`, `IB016: {sem: 2}` |

**Pôvodných 17 rozdielov nie je naša chyba:**

| program | × | čo to je |
|---|---|---|
| `bc_kyber` | 4 | `credits: 0` pri voľbe `voluntary` v pláne; vedomé rozhodnutie, referencia nuly nemá |
| `bc_ucit` | 2 | `spec/major` je v YAMLe zakomentovaná, `uci_choice` s ňou |
| `nmgr_bio` | 1 | chybu má **referenčný JSON** (`type: bc`), YAML má správne `nmgr` |
| `nmgr_pskb` | 1 | `choices/chipprog-unused` — mŕtva voľba v referencii |
| `nmgr_rsss` | 1 | `note_status` — poznámka autora katalógu |
| `nmgr_tei` | 6 | `todo-profile?`, `todo-profile-je-ve-statnicich`, `choices/gra`, `spec/alg` |
| `nmgr_ucit` | 2 | `add_to_kontrolni_sablona` (šablónový údaj v katalógu) a `plan` pre `major`, ktorý `variants` neuvádza |

Referenčné katalógy obsahujú aj preklepy, ktoré generátor vedome reprodukuje, lebo sú
v referencii (`Programing`, `Quality assuarance` v `jsons/nmgr_swing_cz.json`,
`Volba Semináře` oproti podobe `Volba semináře` v CSV exportoch).

**Anglická vetva neexistuje** — v `yamls/` sú len `*_cz.yaml`.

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
`akreditEN:`. Sú v git histórii — `git show 9c3adf9:yamls/nmgr/nmgr_swing_cz.yaml`.

## Pasce

- Výstupný adresár `generated_jsons/` je v `.gitignore` a `main.py` si ho vytvára sám.
- `yamls/` je trackované, takže sa dá vrátiť (`git diff`, `git show <commit>:yamls/…`).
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
- Výstup obsahuje češtinu; skripty v `tests/` si preto nastavujú
  `sys.stdout.reconfigure(encoding="utf-8")`. Pri vlastných skriptoch na to mysli tiež.
