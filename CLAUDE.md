# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## O čo ide

Bakalárska práca (Lukáš Mateička, FI MUNI). Informácie o študijných programoch FI existujú
v troch rôznych formátoch, ktoré sa dnes udržiavajú oddelene:

- **katalógy programov** — JSON (`jsons/`)
- **kontrolné šablóny** — CSV pre IS MUNI (`csv/KS26.csv`)
- **akreditačné šablóny** — CSV pre IS MUNI (`csv/ASB26.csv` bakalárske, `csv/ASN26.csv` magisterské)

Cieľom je uložiť tie informácie **raz** do YAML (`yamls/`) a všetky tri formáty z nich
generovať. Súbory v `jsons/` a `csv/` sú **referencie** (exporty z ISu) — merítko, či
generátor produkuje to, čo má. Nikdy ich needituj kvôli zhode s výstupom; opravuje sa
YAML alebo generátor.

## Príkazy

```bash
python main.py             # vygeneruje vsetky vystupy z yamls/
python tests/run_tests.py  # spusti main.py a porovna vystupy s referenciami
python tests/run_tests.py -v   # + vypis jednotlivych rozdielov
python tests/test_jsons.py     # len katalogy
python tests/test_csv.py       # len sablony
```

Bez virtuálneho prostredia a bez `requirements.txt`. Jediná závislosť je **PyYAML**
(`python -m pip install pyyaml`). Testy nie sú pytest, sú to obyčajné skripty —
návratový kód 0 znamená úplnú zhodu s referenciami.

## Tok dát

```
yamls/{bc,nmgr}/*.yaml
   │
   ├─ yaml_to_json()          → generated_jsons/<program>.json        (1 súbor / program)
   ├─ yaml_to_kontrolni_csv() → generated_csv_kontrloni/
   │                            Kontrolni-<spec>-<program>.csv        (1 súbor / špecializáciu)
   └─ yaml_to_akreditace()    → generaded_csv_akreditace/
                                akreditace_{bc,nmgr}.csv              (všetky programy stupňa v 1 súbore)
```

`main.py` je len orchestrátor. Názvy výstupných adresárov obsahujú preklepy
(`kontrloni`, `generaded`) — sú také zámerne konzistentne, nepremenúvaj ich bez dôvodu.

Obidva CSV generátory produkujú **strom** riadkov (`ID`, `RODIC_ID`, `UROVEN_ZANORENI`)
podľa hlavičky v `functions/header.py`. Kontrolná šablóna začína na úrovni 1,
akreditačná na úrovni 2 (úroveň 1 je spoločný koreň, ktorý negenerujeme).

### Úrovne akreditačnej šablóny

```
2  program          name_sablona_akreditace
3  špecializácia    akreditCZ — vrátane ID uzla z ISu, napr. "Principy programovacích jazyků [22989]"
4  sekcie           povinné programu / povinné špecializácie / voľné kredity
5  predmety a voľby (predmety voľby na úrovni 6)
```

Úroveň 4 je to, čím sa akreditačná šablóna líši od kontrolnej: tam visia všetky
predmety pod jedným uzlom, tu sú rozdelené do troch sekcií. Špecializácia bez
`akreditCZ` sa na úrovni 3 nespáruje, `main.py` to pri generovaní vypíše.

**Názvy sekcií sú zámerne jeden kanonický tvar, nie údaj z YAMLu.** Referencia ich
píše každému programu inak — dvojjazyčne v `nmgr_pskb`
(`Obligatory courses of the programme / …`), s preklepom `Povinne` v `nmgr_rsss`
a `nmgr_swing`, jedinú sekciu `Povinné předměty` v `nmgr_ucit`, `Volitelné předměty`
v bakalárskych. Názov sekcie je popis, nie fakt o programe; sedieť musia **kódy
predmetov a to, do ktorej sekcie patria**. Generátor preto používa najčastejší tvar
(konštanty `SEKCIA_*` a `VOLNE_KREDITY` v `yaml_to_akreditace.py`) a test tie podoby
páruje podľa úlohy — `ROVNAKE_SEKCIE` v `tests/compare.py`. Rozdiel v `NAZEV` samej
sekcie test aj tak vypíše (19×), aby bolo vidieť, kde sa tvary rozchádzajú.

### Čím sa obidve rodiny šablón líšia

| | kontrolná (KS26) | akreditačná (ASB26/ASN26) |
|---|---|---|
| `SEMESTR` | len bakalárske (224 z 1187; v mgr. prázdny pri všetkých 1425) | vždy (389 zo 476 bc, 1580 z 1843 nmgr) |
| predmet vo viacerých semestroch | **prvý** | **posledný** (22 z 23 takých; výnimka `SB200` v `bc_kyber`) |
| `MIN_POCET` pri kreditovej voľbe | prázdne (33 z 33) | `vše` (73 zo 77) |
| `POZADOVANE_UKONCENI` pri kreditovej voľbe | nevypĺňa (8 z 1390) | vypĺňa vždy (85 %) |
| `NAZEV_ANGLICKY` | nevypĺňa vôbec | vypĺňa pri uzloch volieb |

Oba prepínače žijú v `semester_polozky()` v `functions/pars_semester.py` (`posledny=`),
ktorú zdieľajú obidva generátory.

`MIN_KREDITU` sa pri predmete **nepíše** — v referencii ho má 6 zo 476 riadkov v ASB26
a 8 z 1843 v ASN26. `min_kredit:` z YAMLu sa tak dostane len na uzol voľby.

## Formát YAML

Každý súbor je jeden študijný program. Kľúčové časti:

- hlavička — `nameCZ/EN`, `garant`, `faculty_code`, `descCZ/EN`, `gradCZ/EN`, `reqs`,
  `name_sablona_akreditace` (jedna akreditačná šablóna na program)
- `base:` — predmety a voľby spoločné celému programu
- **bloky pomenované podľa špecializácie** (`dev:`, `ops:`, `hw:`, `minor:` …) — predmety
  navyše pre danú špecializáciu; sú to *top-level kľúče*, nie podstrom `spec:`
- `spec:` — popisné texty jednotlivých špecializácií (názvy, `descCZ`, `recoCZ` …) a
  názvy ich šablón: `name_sablona_kontrolni`, `name_sekce_program`,
  `name_sekce_specializace`. Kontrolná šablóna je **jedna na špecializáciu**, nie na
  program. Špecializácia bez `name_sablona_kontrolni` sa negeneruje — nemá v KS26.csv
  protajšok (7 z 10 v `bc_inf`, celé `bc_bio` a `nmgr_bio`, `nmgr_ucit/major`).
  Keď šablóna nemá `name_sekce_specializace`, predmety špecializácie idú do sekcie
  programu.
- `specializations:` / `focs:` / `variants:` — tri názvy pre to isté: zoznam špecializácií,
  ktorým sa generuje `plan`. Špecializácia, ktorá v tomto zozname nie je, `plan` nedostane,
  aj keď má vlastný blok. Keď chýba celý kľúč, použije sa `["single"]`.

### Zápisy, ktoré sú vlastné mini-jazyky

**`semester:`** — určuje, do ktorého semestra plánu položka patrí, a voliteľne s koľkými kreditmi.

| zápis | význam |
|---|---|
| `semester: 3` | 3. semester |
| `semester: "5,6"` | v 5. aj 6. semestri |
| `semester: "5,6/14,6"` | 5. semester za 14 kreditov, 6. za 6 |
| `semester: "dev:2 ops:1"` | iný semester pre každú špecializáciu |
| `semester: "5,6,6/3,3,3"` | v 6. semestri dvakrát (opakovania sa počítajú) |

Parsuje to `functions/pars_semester.py`. **Semestre musia zostať reťazce** — používajú sa
ako kľúče do `plan`, ktorý má v JSONe kľúče `"1"`…`"6"`. Kredity sú `int`.

**`type:`** pri voľbe je `"min_počet:min_kreditov"`. Ak je prvá časť `0`, použije sa
požiadavka na kredity, inak na počet predmetov (`functions/yaml_to_kontrolni.py:135`).

**`skip:`** má dve hodnoty. `["kontrolni"]` vynechá predmet z kontrolných šablón —
štátnicové predmety (`SOBHA`, `SZMGR`, `SZB`) sú len v akreditačných, a rovnako sa ním
rieši predmet uvedený **aj v `base`, aj vo voľbe**, ktorý by sa inak vygeneroval dvakrát
(referencia ho má raz). `["json_base"]` vynechá položku zo zoznamu `base` v JSONe, ale nič iné —
voľba sa aj tak zaregistruje do `choices` a položka sa aj tak dostane do `plan` podľa
`semester:`. Používa sa pre veci, ktoré patria do plánu, ale nie medzi povinné predmety
(`SDIPR`, `VB035`…), alebo ktoré sú v `base` už uvedené cez voľbu. Číta to iba
`yaml_to_json.py`; CSV generátory z `skip` čítajú iba `"kontrolni"`. Neznáma hodnota
v zozname sa ticho prehliadne.

**`ukonceni:`** (`zk`/`k`/`z`) a **`min_kredit:`** sú údaje **len pre šablóny** —
`yaml_to_json.py` ich zo zoznamov volieb zahadzuje, aby neznečistili katalóg.
V JSON katalógoch táto informácia neexistuje (`completion` je tam 5× na 1283
predmetov), takže YAML je tu nadmnožinou oboch referencií. Doplnené sú spätne
z `KS26.csv`/`ASB26.csv`/`ASN26.csv`; pri 6 predmetoch sa šablóny navzájom
nezhodli a použila sa najčastejšia hodnota.

**Prefix fakulty** v kóde predmetu (`FSS:BSSb1203`, `PřF:C1170`) sa v CSV **neuvádza** —
`rozloz_kod()` v `functions/codes_of_facults.py` ho odreže a preloží na `FAKULTA_PREDMETU`
(`PřF:M8170` → kód `M8170`, fakulta `1431`). Bez prefixu sa použije `faculty_code`
programu. Zástupné kódy (`*:CORE*`, `FSpS:p9*`) ostávajú ako sú — referencia nemá
**žiadny** kód s `:` ani `*`, CORE predmety vymenúva jednotlivo aj s ich fakultou.

**Predmet vnútri zoznamu voľby** môže mať vlastný `semester:` — potom ide do plánu, ale
zo zoznamu voľby sa `semester` odstráni. Ak po tom ostane len `code`, zapíše sa ako holý
reťazec (`"VB035"`), nie ako `{"code": "VB035"}`.

**`uzel_akreditace:`** je názov uzla, do ktorého akreditačná šablóna predmet zabalí
(`SDIPR` → `Diplomová práce`, `SBAPR` → `Bakalářská práce`). Predmet potom nevisí
na úrovni 5, ale na 6 pod novým uzlom. Referencia aj tu píše každému programu trochu
inak (`Diplomová práce (min 20kr.)`, `Master's Thesis / Diplomová práce`) — rovnako
ako pri sekciách sa používa jeden tvar, ten najčastejší. Údaj je len pre akreditačnú
šablónu: `yaml_to_json.py` pri predmetoch `base` kopíruje iba `code`, `completion`,
`credits` a `profile`, takže sa do katalógu nedostane.

**Predmet uvedený aj samostatne, aj vo voľbe tej istej sekcie** má v akreditačnej
referencii len jeden výskyt — ten vo voľbe. `yaml_to_akreditace.py` preto samostatný
zápis vynechá, keď ten istý kód visí vo voľbe tej istej sekcie, a jeho `semester:`
použije pre predmet vo voľbe, keď ho voľba sama neuvádza (`MV013` vo `Statistika`
v `nmgr_pskb`). Poradie prednosti semestra je: vlastný semester predmetu vo voľbe →
semester voľby → semester samostatného zápisu. Krížom cez sekcie taký predmet ostáva
dvakrát, lebo referencia ho tam dvakrát má (`PA192`, `PV286` v `Informační bezpečnost`).

**Názvy, na ktorých sa referencie nezhodnú**, žijú v `functions/nazvy_v_sablonach.py`.
`NAZVY` platí pre obidve rodiny šablón (`Volba Semináře` → `Volba semináře`),
`NAZVY_AKREDITACE` len pre akreditačnú — tam, kde sa kontrolná drží JSON katalógu
(`Teorie Informatiky`, `Projekty a Laboratoř`, `Game Development`).
`NAZVY_EN_AKREDITACE` prekladá `refnEN`: katalóg píše všetky slová veľkým začiatočným
písmenom, akreditačná šablóna vetnou veľkosťou. Je to **zámerne vymenovaná mapa, nie
pravidlo** — strojové zmenšovanie by pokazilo názvy, ktoré veľké písmená držia aj
v šablóne (`Automated Reasoning and Verification`, `Graphic Design I`,
`Theory of Informatics`).

## Testy

`tests/compare.py` je spoločná porovnávacia logika. Dve veci, na ktorých stojí:

- **na poradí položiek pod tým istým uzlom nezáleží** — zoznamy sa porovnávajú ako
  multimnožiny (vrátane násobnosti)
- CSV strom sa stavia dvoma spôsobmi podľa toho, čo je v súbore spoľahlivé: referenčné
  `ASB/ASN` nie sú v hĺbkovom poradí, ale majú unikátne ID (stavia sa cez `RODIC_ID`),
  naše generované súbory sú naopak v hĺbkovom poradí s opakujúcimi sa ID (stavia sa cez
  zásobník úrovní). Pri porovnaní sa ignoruje `ID`, `RODIC_ID`, `UROVEN_ZANORENI`,
  `PLANY`, `ZMENENO`, `ZMENIL`.

Šablóny sa párujú podľa `NAZEV` koreňa. Keď sa názov v referencii nenájde, test vypíše
najpodobnejšie kandidáty — to je vodítko, čo má byť v `name_sablona_kontrolni` /
`name_sablona_akreditace`.

## Stav a známe odchýlky

`python tests/run_tests.py` je zdroj pravdy. Aktuálne **17 rozdielov v katalógoch**
(9 zo 16 programov sedí presne) a **563 v šablónach** (kontrolné 114, akreditačné 449).

**Katalógy sú uzavreté — ani jeden zo 17 rozdielov nie je naša chyba:**

| program | × | čo to je |
|---|---|---|
| `bc_kyber` | 4 | `credits: 0` pri voľbe `voluntary` v pláne; vedomé rozhodnutie, referencia nuly nemá |
| `bc_ucit` | 2 | `spec/major` je v YAMLe zakomentovaná, `uci_choice` s ňou |
| `nmgr_bio` | 1 | chybu má **referenčný JSON** (`type: bc`), YAML má správne `nmgr` |
| `nmgr_pskb` | 1 | `choices/chipprog-unused` — mŕtva voľba v referencii |
| `nmgr_rsss` | 1 | `note_status` — poznámka autora katalógu |
| `nmgr_tei` | 6 | `todo-profile?`, `todo-profile-je-ve-statnicich`, `choices/gra`, `spec/alg` |
| `nmgr_ucit` | 2 | `add_to_kontrolni_sablona` (šablónový údaj v katalógu) a `plan` pre `major`, ktorý `variants` neuvádza |

### Kontrolné šablóny — 14 z 29 presne

Páruje sa 29 z 29. Zo 113 rozdielov je 60 uzlov navyše a 13 chýbajúcich; väčšina je
v „variantných" šablónach `bc_inf/minor` (20) a `nmgr_ucit/minor` (12), ktoré
v referencii **neobsahujú celý `base`**, kým náš generátor doň base vždy vloží.
`skip:` to nerieši — platí na celý program, kým tu treba vynechať predmet len
v jednej špecializácii. `N-DL Digital Linguistics foreign students` má 19 rozdielov
len preto, že do anglickej šablóny píšeme české názvy volieb (`refnEN` v YAMLe je,
`yaml_to_kontrolni.py` ho nečíta). Zvyšok: 13× `SEMESTR`, 11× `POZADOVANE_UKONCENI`,
8× `PREZENTOVAT_VCETNE_PODUZLU`, 7× `POKYNY`.

Nedoriešené názvy uzlov na strane kontrolných šablón: `Gr.Design I/II` vs
`Grafický design I/II` a `Bezpečný kód` vs `Informační bezpečnost` (nie preklep, iný
názov).

### Akreditačné šablóny — štruktúra sedí, obsah nie

Páruje sa 14 zo 16 šablón (`bc_plin` je FF a `nmgr_bio` PřF — v ASB26/ASN26 nie sú
vôbec) a vnútri spárovaných špecializácií je **63 chýbajúcich a 68 uzlov navyše**
(pred rozdelením sekcií to bolo 872 a 819). Z 449 rozdielov:

| × | čo | riešiteľné z YAMLu? |
|---|---|---|
| 108 + 92 | `POKYNY`, `POKYNY_ANGL` | **nie** — v YAMLe nie sú (kľúč `pokiny:` existuje, texty nie) |
| 53 | `SEMESTR` | len časť; referencia má semester pri predmete vnútri voľby, YAML ho má na voľbe |
| 45 + 39 | uzly chýbajúce / navyše | pozri nižšie |
| 41 | `POZADOVANE_UKONCENI` | **nie** — 33× referencia prázdna, zvyšok si referencie protirečia |
| 20 | `PREZENTOVAT_VCETNE_PODUZLU` | **nie** — referencia má na sekciách 45× prázdno a 20× `a` |
| 19 | `NAZEV` | **nie** — názvy sekcií, zámerne jeden kanonický tvar (pozri vyššie) |
| 8 + 11 | `MIN_POCET`, `MIN_KREDITU` | **nie** — nekonzistencie referencie, plus `13` voľných kreditov aj v bakalárskych |

Zo zostávajúcich uzlov sú **16 zastaraných plánov**, ktoré referencia má a my ich
negenerujeme ani by sme nemali (`Sociální informatika (na dostudování)`,
`Kvantové a jiné neklasické výpočetní modely`, `Hardwarové systémy`,
`Informační bezpečnost Double Degree Cagliari`, `Podniková informatika`,
`Řízení vývoje služeb`, `… - NOVÉ` duplikáty v učiteľstve). Mali by sa z testu vyňať.

Otvorené, vyžadujú rozhodnutie o formáte YAMLu:

- **bakalárske sekcie `Společný univerzitní základ` a `Volitelné předměty`**
  (`bc_prog`, `bc_kyber`, ~8 rozdielov). Referencia dáva `Jazyky` (VB001 + `lang`)
  a `TV` do spoločného základu a `Relevantní nepovinné kurzy` do voliteľných.
  Potrebovalo by to tri veci: príznak sekcie na voľbe, akreditačný názov uzla
  (`Jazyky` ≠ `Angličtina`, `TV` ≠ `Tělesná výchova`) a zlúčenie samostatného
  predmetu do uzla voľby.
- **`nmgr_ucit`** má v referencii podsekciu `Povinné předměty a další povinnosti
  studijní varianty` (13 rozdielov) — obal nad skupinou predmetov, obdoba
  `uzel_akreditace`, ale pre viac predmetov naraz.
- **anglická vetva neexistuje** — v `yamls/` sú len `*_cz.yaml`, kým ASN26 má päť
  anglických dvojčiat (`Theoretical Computer Science`, `Visual Informatics`,
  `Artificial Intelligence and Data Processing`, `Computer Systems, Communication
  and Security`, `Software Systems and Services Management`) a dva programy bez
  YAMLu vôbec (`Informatika se zaměřením na uživatele`, `Kyberbezpečnost [KBN]`).
- **uzly, ktoré vymenúvajú celú fakultnú nabídku** —
  `Získat celkem 70 kreditů z předmětů FI s prefixem I nebo P` (+313 poduzlov)
  v `bc_ucit/minor`, (+350) v `nmgr_ucit/minor`, `Povinně volitelná zaměření` (+106)
  v `bc_inf`. IS ich generuje z databázy predmetov; bez zoznamu všetkých FI predmetov
  sa reprodukovať nedajú.
- **`akreditCZ` chýba** pri `bc_bio` (2), `bc_inf` (10), `bc_plin`, `bc_poin`,
  `bc_ucit/minor`, `nmgr_bio` (2), `nmgr_diglin` (2), `nmgr_ucit/major`+`minor` —
  bez neho sa špecializácia na úrovni 3 nespáruje. `main.py` ich vypíše pri generovaní.

**Kontrolná šablóna neuvádza ukončenie tam, kde je požiadavka na kredity.**
V `KS26.csv` to platí takmer bezvýhradne:

| kde predmet visí | má `POZADOVANE_UKONCENI` |
|---|---|
| povinný (`vše`) | 785 z 799 — 98 % |
| voľba s `MIN_POCET` | 422 z 423 — 99 % |
| voľba s `MIN_KREDITU` | **8 z 1390 — 0 %** |

Preto `yaml_to_kontrolni.py` pri kreditovej voľbe (`type: "0:N"`) stĺpec nevypĺňa.
V akreditačných šablónach toto pravidlo **neplatí** (`ASN26`: 85 % aj pri kreditoch),
takže `yaml_to_akreditace.py` ukončenie píše vždy.

Inak ukončenie nie je v ISe evidované konzistentne: naprieč šablónami toho istého
programu sa 476 predmetov zhoduje, ale 149× má jedna rodina šablón hodnotu a druhá
prázdno. Prázdna bunka sa mimo kreditových volieb berie ako neúplný záznam, nie ako
údaj — YAML drží vyplnenú hodnotu. Kde si dve šablóny odporujú priamo (5 predmetov),
použije sa najčastejšia.

Keď pribudne `ukonceni:` ručne, over ho voči referencii — `IB002` a `IB110`
v `bc_prog` takto mali `k`/`z` proti `zk` v oboch šablónach a boli opravené.

Referencie si miestami **protirečia**: `Volba Semináře` (jsons) vs `Volba semináře`
(KS26/ASN26) — opraviť jednu stranu znamená rozbiť druhú. Preklad žije
v `functions/nazvy_v_sablonach.py`. Rovnako `Programing` a `Quality assuarance`
(preklepy v `jsons/nmgr_swing_cz.json`, ktoré ASN26 nemá) a `Inovation thinking`
(preklep naopak v ASN26, ktorý `jsons/nmgr_rsss_cz.json` nemá).

Priame odpory v `ukonceni:`, kde sa nedá vyhrať na oboch stranách: `SA100`
(KS26 `k` × ASN26 `z`), `PV187` (`z` × `k`), `MPV_COMA` (`z` × `zk`), `SA300Reg`
(KS26 `z` × ASN26 `-`). YAML drží podobu, ktorú chce kontrolná šablóna.

## Pasce

- `main.py` chytá výnimky okolo JSONov a kontrolných šablón; vypisuje ich text, ale
  nie traceback. Keď niečo záhadne chýba, spusti daný generátor priamo.
- Výstupné adresáre sú v `.gitignore` a `main.py` si ich vytvára sám. Keby to niekto
  odstránil, v čistom klone sa nevygeneruje **nič** a chyba to len ticho vypíše.
- Generované akreditačné CSV má **duplicitné ID** naprieč programami — každý program
  začína číslovať od 2, `main.py` výstupy len zreťazí.
- `functions/header.py` nemá stĺpec `PLANY`, ktorý referenčné CSV majú (22 vs 23 stĺpcov).
- Git tu veľa nepomôže: v HEAD je celý projekt pod `start_again/`, kým na disku je
  v koreni, takže súčasné `yamls/` sú netrackované. Pred hromadnou úpravou YAMLov si
  urob kópiu.
- Výstup obsahuje češtinu; skripty v `tests/` si preto nastavujú
  `sys.stdout.reconfigure(encoding="utf-8")`. Pri vlastných skriptoch na to mysli tiež.
