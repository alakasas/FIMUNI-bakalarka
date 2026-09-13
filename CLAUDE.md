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

## Formát YAML

Každý súbor je jeden študijný program. Kľúčové časti:

- hlavička — `nameCZ/EN`, `garant`, `faculty_code`, `descCZ/EN`, `gradCZ/EN`, `reqs`,
  `name_sablona_kontrolni`, `name_sablona_akreditace`
- `base:` — predmety a voľby spoločné celému programu
- **bloky pomenované podľa špecializácie** (`dev:`, `ops:`, `hw:`, `minor:` …) — predmety
  navyše pre danú špecializáciu; sú to *top-level kľúče*, nie podstrom `spec:`
- `spec:` — popisné texty jednotlivých špecializácií (názvy, `descCZ`, `recoCZ` …)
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

**`skip: ["json_base"]`** vynechá položku zo zoznamu `base` v JSONe, ale nič iné —
voľba sa aj tak zaregistruje do `choices` a položka sa aj tak dostane do `plan` podľa
`semester:`. Používa sa pre veci, ktoré patria do plánu, ale nie medzi povinné predmety
(`SDIPR`, `VB035`…), alebo ktoré sú v `base` už uvedené cez voľbu. Číta to iba
`yaml_to_json.py`; CSV generátory `skip` ignorujú. Neznáma hodnota v zozname sa ticho
prehliadne.

**Prefix fakulty** v kóde predmetu (`FSS:BSSb1203`, `PřF:C1170`) sa v CSV prekladá cez
`functions/codes_of_facults.py` na číselný kód fakulty. Bez prefixu sa použije
`faculty_code` programu.

**Predmet vnútri zoznamu voľby** môže mať vlastný `semester:` — potom ide do plánu, ale
zo zoznamu voľby sa `semester` odstráni. Ak po tom ostane len `code`, zapíše sa ako holý
reťazec (`"VB035"`), nie ako `{"code": "VB035"}`.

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

`python tests/run_tests.py` je zdroj pravdy. Aktuálne 16 rozdielov v katalógoch
(10 zo 16 programov sedí presne) a 22 v šablónach. Z tých rozdielov **nie sú chyby**:

- `bc_kyber` (4×) — `credits: 0` pri voľbe `voluntary` v pláne. Vedomé rozhodnutie
  nechať nuly v YAMLe, referencia ich nemá.
- `nmgr_bio` (1×) — chybu má **referenčný JSON** (`type: bc`), YAML má správne `nmgr`.
- `nmgr_tei` (4×) — kľúče `todo-profile?` a `todo-profile-je-ve-statnicich`, teda TODO
  poznámky zavlečené do pôvodného katalógu.

Otvorené, čakajú na rozhodnutie: `bc_ucit spec/major` je v YAMLe zakomentovaná;
`nmgr_ucit` má v referencii `plan` pre `major`, hoci `variants` ho neuvádza; mŕtvy obsah
v referenciách (`choices/gra`, `chipprog-unused`, `note_status`).

Na CSV strane blokuje pokrok to, že `name_sablona_kontrolni` je v 15 zo 16 YAMLov
skopírovaný placeholder, takže sa šablóny nedajú spárovať s referenciou. Súvisiaci
návrhový problém: v referencii má **každá špecializácia vlastnú kontrolnú šablónu**,
ale YAML má len jedno `name_sablona_kontrolni` na celý program.

## Pasce

- `main.py` obaľuje generovanie JSONov a kontrolných šablón do holého `except:`, ktorý
  zožerie akúkoľvek výnimku a vypíše len „nepodarilo sa vygenerovat". Keď niečo záhadne
  chýba, spusti daný generátor priamo, aby si videl traceback.
- V `yaml_to_kontrolni.py` a `yaml_to_akreditace.py` ostali ladiace `print`y (`xdxd`, cesty).
- Generované akreditačné CSV má **duplicitné ID** naprieč programami — každý program
  začína číslovať od 2, `main.py` výstupy len zreťazí.
- `functions/header.py` nemá stĺpec `PLANY`, ktorý referenčné CSV majú (22 vs 23 stĺpcov).
- Git tu veľa nepomôže: v HEAD je celý projekt pod `start_again/`, kým na disku je
  v koreni, takže súčasné `yamls/` sú netrackované. Pred hromadnou úpravou YAMLov si
  urob kópiu.
- Výstup obsahuje češtinu; skripty v `tests/` si preto nastavujú
  `sys.stdout.reconfigure(encoding="utf-8")`. Pri vlastných skriptoch na to mysli tiež.
