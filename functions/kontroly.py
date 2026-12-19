"""Kontroly YAMLov a XML so zoznamom predmetov.

Pouzivaju ich skripty v `pipeline_tests/` (CI) aj aplikacia. Kazda kontrola vrati
zoznam textov chyb, prazdny zoznam znamena, ze je vsetko v poriadku.

Predmet alebo volba s `only_warning: true` nezhodi pipeline ani nezastavi ulozenie: jej zistenia
`kontrola_struktury` a `kontrola_obsahu` nevratia, su v `only_warning_struktury` / `only_warning_obsahu`.
Chyby celeho programu (`PROGRAMOVE`: garant programu) a chyby jedneho studijneho planu (`PLANOVE`: kredity planu,
SUZ) znizi zoznam v hlavicke `only_warning: [garant_programu, "kredity_planu:uni+fundmat", "suz:major"]`.
"""
from pathlib import Path
import json
import re
import tempfile

import yaml

from .jazyk import Sprava, spoj, sprava, z_udajov
from .yaml_to_json import rozober, yaml_to_json, PLAN_ID, UDAJE_VOLBY, SKIPBASE
from .editor_predmety import z_xml, udaje_xml
from .porovnanie import _kredity_volby, _kluce_specializacii, obsah_studia, studia_programu
from .pravidla import nacitaj_pravidla, zodpoveda

ROOT = Path(__file__).resolve().parent.parent
SUBJECTS_DIR = ROOT / "subjects"
# hlavne xml, ked je v `subjects/` xml suborov viac
XML_NAZOV = "prezentator.xml"
SABLONA_XML_PATH = ROOT / "subjects" / "sablona_na_vygenerovani_predmetu.txt"
YAML_DIR = ROOT / "yaml"
SABLONY_DIR = ROOT / "sablony_yaml"
# pravidla zo smernice a checklistu (pravidla/pravidla.yaml): tituly garantov, SUZ, zaverecna praca, kredity planov;
# funkcie ich citaju az pri volani, test ich moze vymenit
PRAVIDLA = nacitaj_pravidla()


# --- druhy zisteni ---

class Zistenie(Sprava):
    """Text chyby, ktory si pamata svoj druh (kluc z `DRUHY`) - zalozka Kontrola podla neho filtruje.

    Inak je to obycajny str, takze ho ostatne miesta (editor, CI) pouzivaju ako doteraz. Ked je `text` `sprava(...)`,
    aplikacia ho vypise v jazyku rozhrania (`preloz`); v CI ostava slovensky.
    `only_warning` = zistenie patri polozke s `only_warning: true`, hlasi sa len ako upozornenie.
    `polozka` = cesta k polozke, ktorej `only_warning` zistenie umlci: `(blok, i)` v bloku, `(blok, i, j, ...)`
    v zozname volby (kazdy dalsi index ide do `list` volby); None, ked sa zistenie oznacit neda.
    `plan` = studium (`"uni+fundmat"`, bloky spojene `+`), ktoreho sa tyka zistenie druhu z `PLANOVE`.
    `zdroj` = presnejsi zdroj pravidla ({clanok, citacia}) pre toto zistenie; bez neho plati zdroj druhu
    (`zdroje` v pravidla/pravidla.yaml, funkcia `zdroj_zistenia`).
    """
    def __new__(cls, text, druh="ine", only_warning=False, polozka=None, plan=None, zdroj=None):
        zistenie = super().__new__(cls, text, getattr(text, "sablona", None), getattr(text, "parametre", None))
        zistenie.druh = druh
        zistenie.only_warning = only_warning
        zistenie.polozka = polozka
        zistenie.plan = plan
        zistenie.zdroj = zdroj
        return zistenie


def zdroj_zistenia(zistenie) -> dict:
    """{predpis, clanok, citacia} zistenia: zdroj jeho druhu z pravidiel, spresneny zdrojom samotneho
    pravidla (kredity planu maju clanok a citaciu pri cislach). Prazdny slovnik = zdroj nepozname."""
    zdroj = dict((PRAVIDLA.get("zdroje") or {}).get(getattr(zistenie, "druh", None)) or {})
    zdroj.update(getattr(zistenie, "zdroj", None) or {})
    return zdroj


def _only_warning(druh, udaje, rodic=False) -> bool:
    """Hlasia sa zistenia polozky len ako upozornenie? Volba s `only_warning` plati aj pre svoj zoznam."""
    return rodic or (druh in ("predmet", "volba") and bool(udaje.get("only_warning")))


def _oznacitelna(cesta: tuple, druh: str) -> tuple | None:
    """Cesta polozky, ktorej `only_warning` umlci zistenie polozky na `cesta`: predmet a volba samy seba,
    text a odkaz v zozname volby tu volbu; text a odkaz priamo v bloku sa oznacit nedaju."""
    if druh in ("predmet", "volba"):
        return cesta
    return cesta[:-1] if len(cesta) > 2 else None


# druh -> popis v zalozke Kontrola; skupiny su podla toho, kde sa zistenie hlasi
DRUHY_STRUKTURY = {
    "yaml": "YAML sa nedá načítať / nie je mapa",
    "generovanie": "generovanie katalógu zlyhalo",
    "volba_obsah": "rovnomenné voľby s rôznym obsahom",
    "odkaz": "odkaz na neexistujúcu voľbu",
    "spec_popis": "špecializácia nemá popis v spec",
    "focs_kruh": "focs tvoria kruh",
    "type_programu": "type programu nie je bc/nmgr",
    "plan_id": "planId nie je text",
    "sem": "zlý zápis sem",
    "credits": "credits nie je celé číslo",
    "kod": "prázdny kód predmetu",
    "p": "p nie je Z/P",
    "type_volby": "type voľby nie je pocet:kredity",
    "only_warning_programu": "only_warning programu nie je zoznam druhov",
    "nazov": "rovnaký názov súboru v inom priečinku",
}
DRUHY_OBSAHU = {
    "slovnik": "fakulta (slovník) v XML neexistuje",
    "neexistuje": "predmet bol naposledy vypísaný pred obdobiami šablóny alebo neexistuje",
    "nevypisuje": "predmet sa v zadaných obdobiach nevypisuje",
    "semester": "sem nesedí s pravidelnosťou",
    "ukoncenie": "ukončenie, ktoré predmet neponúka",
    "rozvrh": "len do rozvrhu, ale bez sem",
    "garant_programu": "garant programu nemá požadovaný titul",
    "garant_predmetu": "garant predmetu Z/P nemá požadovaný titul",
    "kredity_planu": "kredity plánu mimo vymedzenia smernice",
    "suz": "spoločný univerzitný základ (SUZ) neúplný",
    "vedlajsi_plan": "vedľajší plán bez jednoodborového alebo hlavného",
    "predmety_z": "študijný plán bez predmetu Z",
    "preklad": "text len v jednom jazyku (CZ/EN)",
    "garant_programov": "garant viacerých programov rovnakého typu",
}
# chyby, ktore sa daju znizit na upozornenie v zozname `only_warning:` hlavicky: garant celeho programu
# (`garant_programu`) a chyby jedneho studijneho planu (`PLANOVE`), tie sa pisu so studiom - `"kredity_planu:uni+fundmat"`
PROGRAMOVE = ("garant_programu", "vedlajsi_plan", "preklad", "garant_programov", "kredity_planu", "suz", "predmety_z")
PLANOVE = ("kredity_planu", "suz", "predmety_z")
# upozornenia nie su chyby - editor ich pri ulozeni nekontroluje a v zalozke su predvolene vypnute
DRUHY_UPOZORNENI = {
    "ine_kredity": "kredity iné než doporučené v XML",
    "ine_ukoncenie": "ukončenie iné než doporučené v XML",
}


def oznacenie_programu(druh: str, plan: str | None = None) -> str | None:
    """Polozka zoznamu `only_warning:` v hlavicke, ktora umlci zistenie druhu `druh` (pri `PLANOVE` v studiu `plan`);
    None, ked sa taka chyba v hlavicke oznacit neda."""
    if druh in PLANOVE:
        return f"{druh}:{plan}" if plan else None
    return druh if druh in PROGRAMOVE else None


def zistenie_programu(zistenie) -> str | None:
    """`oznacenie_programu` pre zistenie (chyba celeho programu alebo jedneho planu), inak None."""
    return oznacenie_programu(getattr(zistenie, "druh", None), getattr(zistenie, "plan", None))


def studia_v_hlavicke(yaml_dict: dict) -> list[str]:
    """Studia, ktore sa daju zapisat do `only_warning:` hlavicky (`uni`, `uni+fundmat`, ...) - ako v `kontrola_kreditov`."""
    return ["+".join(s["bloky"]) for s in studia_programu(yaml_dict)]


def chyba_oznacenia_programu(polozka, yaml_dict: dict) -> bool:
    """Je polozka zoznamu `only_warning:` hlavicky zla? Druh celeho programu, alebo `druh_planu:studium`, kde su
    vsetky bloky studia specializacie programu (nie nutne zo zoznamu - po vyradeni zo zoznamu oznacenie len nic
    neumlci)."""
    if not isinstance(polozka, str):
        return True
    if polozka in PROGRAMOVE:
        return polozka in PLANOVE  # kredity a SUZ sa oznacuju pre kazdy plan zvlast
    druh, _, studium = polozka.partition(":")
    bloky = {"single", *(yaml_dict.get("spec") or {})}
    return druh not in PLANOVE or not studium or not all(b in bloky for b in studium.split("+"))


def only_warning_programu(yaml_dict: dict) -> list[str]:
    """Platne polozky zoznamu `only_warning:` v hlavicke (`garant_programu`, `"kredity_planu:uni+fundmat"`)."""
    hodnota = yaml_dict.get("only_warning")
    if not isinstance(hodnota, list):
        return []
    return [d for d in hodnota if not chyba_oznacenia_programu(d, yaml_dict)]


# --- struktura ---

def nacitaj_xml_text(text: str) -> dict:
    """Text xml z prezentatora -> {"fi": {kod: {...}}, "přf": {...}, ...}.

    Vyhodi `json.JSONDecodeError`, ked sa po vycisteni neda nacitat.
    """
    # export z prezentatora moze zacinat chybovym hlasenim - JSON zacina pred prvym slovnikom "fi"
    zaciatok = text.find('"fi"')
    if zaciatok != -1:
        text = text[text.rfind("{", 0, zaciatok):]
    text = re.sub(r"<.*?>", "", text, flags=re.DOTALL)  # remove <BR> and other <ANYTHING>
    # `doporucene_konceni` / `doporucene_kr` (a `vypsan` mimo fi) sa v exporte vypisuju bez uvodzoviek (`k`, `SZk`, `-`, `3`, `Ne`)
    text = re.sub(r'^(\s*"(?:doporucene_(?:konceni|kr)|vypsan)":)[ \t]*(,|$)', r"\1 null\2", text, flags=re.MULTILINE)  # prazdna hodnota
    text = re.sub(r'^(\s*"(?:doporucene_(?:konceni|kr)|vypsan)":\s*)([^",\s][^,\n]*?)(\s*,?\s*)$',
                  lambda m: m.group(1) + (m.group(2) if re.fullmatch(r"\d+|null", m.group(2)) else json.dumps(m.group(2)))
                  + m.group(3), text, flags=re.MULTILINE)
    # `garant` je tiez bez uvodzoviek a v mene su ciarky (`Matyáš, M.Sc., Ph.D.`) - hodnota je cely zvysok riadku
    text = re.sub(r'^(\s*"garant":)[ \t]*(.*?)[ \t]*$', lambda m: m.group(1) + " " + _hodnota_garanta(m.group(2)),
                  text, flags=re.MULTILINE)
    text = re.sub(r",\s*([}\]])", r"\1", text)  # remove , at the end for json compatibility
    # nazvy predmetov maju niekedy neescapovane uvodzovky (`Syntetické metody "zelené" chemie`)
    text = re.sub(r'^(\s*"nazev":\s*")(.*)(",?\s*)$',
                  lambda m: m.group(1) + m.group(2).replace('"', '\\"') + m.group(3), text, flags=re.MULTILINE)
    return json.loads(text)


def _hodnota_garanta(hodnota: str) -> str:
    """Zvysok riadku `"garant": ...` z exportu -> JSON hodnota (meno nekonci ciarkou, ciarka za nim oddeluje kluce)."""
    if hodnota.startswith('"'):  # sablona ho uz dava do uvodzoviek
        return hodnota
    ciarka = "," if hodnota.endswith(",") else ""
    meno = hodnota.removesuffix(",").strip()
    return (json.dumps(meno, ensure_ascii=False) if meno else "null") + ciarka


def najdi_xml(adresar: Path = SUBJECTS_DIR) -> Path:
    """Xml so zoznamom predmetov: jediny `.xml` v `adresar`, a ked ich je viac, `prezentator.xml`.

    Vyhodi FileNotFoundError, ked tam ziadne nie je, alebo ich je viac a ziadne sa nevola `prezentator.xml`.
    """
    subory = sorted(p for p in adresar.glob("*") if p.is_file() and p.suffix.lower() == ".xml")
    if len(subory) == 1:
        return subory[0]
    hlavne = [p for p in subory if p.name.lower() == XML_NAZOV]
    if hlavne:
        return hlavne[0]
    if not subory:
        raise FileNotFoundError(f"v priecinku {adresar} nie je ziadny .xml subor so zoznamom predmetov")
    raise FileNotFoundError(f"v priecinku {adresar} je viac .xml suborov ({', '.join(p.name for p in subory)}) "
                            f"a ziadny sa nevola {XML_NAZOV} - hlavny treba premenovat na {XML_NAZOV}")


def nacitaj_xml(path: Path | None = None) -> dict:
    with open(path or najdi_xml(), encoding="utf-8") as f:
        return nacitaj_xml_text(f.read())


def kontrola_xml(path: Path | None = None) -> list[str]:
    try:
        nacitaj_xml(path)
    except OSError as e:
        return [str(e)]
    except json.JSONDecodeError as e:
        return [f"Neplatny JSON: {e.msg} (riadok {e.lineno}, stlpec {e.colno})"]
    return []


def kontrola_yaml_text(text: str) -> list[str]:
    """Da sa text naparsovat ako YAML a je to mapa (jeden program)?"""
    try:
        obsah = yaml.safe_load(text)
    except yaml.YAMLError as e:
        return [Zistenie(str(e), "yaml")]
    if not isinstance(obsah, dict):
        return [Zistenie(sprava("YAML nie je mapa (jeden program)"), "yaml")]
    return []


def kontrola_yaml(path: Path) -> list[str]:
    with open(path, "r", encoding="utf-8") as file:
        return kontrola_yaml_text(file.read())


def kontrola_volieb(yaml_dict: dict) -> list[str]:
    """Kazdy odkaz `{choice: X}` ma volbu X a rovnako pomenovane volby maju rovnaky obsah.

    Volba s rovnakym nazvom sa moze opakovat vo viacerych specializaciach (`hwprog`),
    do katalogu ide ale len jedna - ked sa obsah lisi, generator ticho vezme poslednu.
    """
    obsahy, prve, odkazy, oznacene, chyby = {}, {}, [], set(), []

    def prejdi(zoznam, cesta, rodic=False):
        for i, polozka in enumerate(zoznam or []):
            druh, nazov, udaje = rozober(polozka)
            if druh == "volba":
                obsahy.setdefault(nazov, []).append({k: udaje[k] for k in UDAJE_VOLBY if k in udaje})
                prve.setdefault(nazov, cesta + (i,))
                only_warning = _only_warning(druh, udaje, rodic)
                if only_warning:
                    oznacene.add(nazov)  # staci jedna kopia - zistenie sa tyka vsetkych naraz
                prejdi(udaje.get("list"), cesta + (i,), only_warning)
            elif druh == "odkaz":
                odkazy.append((nazov, rodic, _oznacitelna(cesta + (i,), druh)))

    for blok in ["base"] + list(yaml_dict.get("spec") or {}):
        prejdi(yaml_dict.get(blok), (blok,))

    chyby += [Zistenie(sprava("volba '{nazov}' je v programe viackrat s roznym obsahom", nazov=n), "volba_obsah",
                       n in oznacene, prve[n])
              for n, o in obsahy.items() if any(x != o[0] for x in o)]
    chyby += [Zistenie(sprava("odkaz na neexistujucu volbu '{nazov}'", nazov=o), "odkaz", only_warning, polozka)
              for o, only_warning, polozka in odkazy if o not in obsahy]
    return chyby


def kontrola_specializacii(yaml_dict: dict) -> list[str]:
    """Kazda specializacia v zozname programu a vo `focs:` ma popis v `spec:`.

    Specializacia nemoze byt vo `focs:` sama pod sebou a `focs:` nemozu tvorit kruh.
    """
    spec = yaml_dict.get("spec") or {}
    chyby = []
    for kluc in ("focs", "variants", "specializations"):
        for nazov in yaml_dict.get(kluc) or []:
            if nazov not in spec and nazov != "single":
                chyby.append(Zistenie(sprava("{miesto}: specializacia '{nazov}' nema popis v spec",
                                             miesto=kluc, nazov=nazov), "spec_popis"))
    for nazov, popis in spec.items():
        for podriadena in (popis or {}).get("focs") or []:
            if podriadena not in spec:
                chyby.append(Zistenie(sprava("{miesto}: specializacia '{nazov}' nema popis v spec",
                                             miesto=f"spec/{nazov}/focs", nazov=podriadena), "spec_popis"))

    def kruh(nazov, cesta):
        for podriadena in ((spec.get(nazov) or {}).get("focs") or []):
            if podriadena in cesta:
                return cesta + [podriadena]
            najdeny = kruh(podriadena, cesta + [podriadena])
            if najdeny:
                return najdeny
        return None

    kruhy = {tuple(sorted(set(k))): k for k in (kruh(n, [n]) for n in spec) if k}
    chyby += [Zistenie(sprava("focs tvoria kruh: {kruh}", kruh=" -> ".join(k)), "focs_kruh") for k in kruhy.values()]
    return chyby


def kontrola_generovania(text: str) -> list[str]:
    """Da sa z textu YAMLu vygenerovat katalog? (to, co robi tlacidlo CONVERT)"""
    with tempfile.TemporaryDirectory() as adresar:
        vstup, vystup = Path(adresar) / "program.yaml", Path(adresar) / "program.json"
        vstup.write_text(text, encoding="utf-8")
        try:
            yaml_to_json(vstup, vystup)
        except Exception as chyba:
            return [Zistenie(sprava("generovanie katalogu zlyhalo: {typ}: {chyba}", typ=type(chyba).__name__,
                                    chyba=str(chyba)), "generovanie")]
    return []


def yaml_subory(adresar: Path = YAML_DIR) -> list[Path]:
    return sorted(p for p in adresar.rglob("*")
                  if p.is_file() and p.suffix.lower() in {".yaml", ".yml"})


def kontrola_nazvov(subory: list[Path], adresar: Path = YAML_DIR) -> dict[Path, list[str]]:
    """{subor: chyby} pre subory s rovnakym nazvom (bez pripony) ako iny subor.

    Katalog sa vola podla nazvu suboru (`json/<nazov>.json`), CONVERT by jeden prepisal
    druhym - preto ich zalozka "Vytvor nový" odmieta. Je to chyba celeho suboru (neoznacitelna).
    """
    podla_nazvu = {}
    for subor in subory:
        podla_nazvu.setdefault(subor.stem, []).append(subor)
    chyby = {}
    for rovnake in podla_nazvu.values():
        for subor in rovnake if len(rovnake) > 1 else []:
            ine = ", ".join(str(s.relative_to(adresar)) for s in rovnake if s != subor)
            chyby[subor] = [Zistenie(sprava("rovnaký názov ako {ine} - katalógy by sa prepisovali", ine=ine), "nazov")]
    return chyby


# --- obsah ---

def kody_predmetov(zoznam, rodic=False, cesta=()):
    """(kod, only_warning, cesta polozky) predmetov v zozname `base:` / bloku specializacie, aj z volieb."""
    for i, polozka in enumerate(zoznam or []):
        if polozka == SKIPBASE:  # znacka specializacie, nie predmet
            continue
        druh, nazov, udaje = rozober(polozka)
        if druh == "predmet":
            yield str(nazov), _only_warning(druh, udaje, rodic), cesta + (i,)
        elif druh == "volba":
            yield from kody_predmetov(udaje.get("list"), _only_warning(druh, udaje, rodic), cesta + (i,))


def obdobia_zo_sablony(path: Path = SABLONA_XML_PATH) -> str:
    """Obdobia, za ktore sa xml generuje (`<!ENTITY obdobi "...">` v sablone pre prezentator)."""
    try:
        zhoda = re.search(r'<!ENTITY\s+obdobi\s+"([^"]*)"', path.read_text(encoding="utf-8"))
    except OSError:
        zhoda = None
    return zhoda.group(1) if zhoda else sprava("zo sablony na generovanie xml")


# poradie obdobi v jednom kalendarnom roku
SEZONY = {"jaro": 0, "léto": 1, "podzim": 2}


def _poradie_obdobia(obdobie: str):
    """`"jaro 2027"` -> (2027, 0); None, ked to nie je `sezona rok`."""
    casti = str(obdobie).split()
    if len(casti) != 2 or casti[0] not in SEZONY or not casti[1].isdigit():
        return None
    return int(casti[1]), SEZONY[casti[0]]


def zoznam_obdobi(path: Path = SABLONA_XML_PATH) -> list[str]:
    """Obdobia zo sablony od najstarsieho po najnovsie (`["podzim 2025", "jaro 2026", ...]`)."""
    obdobia = [o.strip() for o in obdobia_zo_sablony(path).split(",")]
    return sorted((o for o in obdobia if _poradie_obdobia(o)), key=_poradie_obdobia)


def pravidelnost(udaje: dict) -> str:
    """Pravidelnost predmetu z xml; neuvedenu (a tu, ktoru `predmety/obdobia` v pravidlach nepozna)
    nahradi `predmety/predvolena`."""
    predmety = PRAVIDLA["predmety"]
    return udaje.get("pravidelnost") if udaje.get("pravidelnost") in predmety["obdobia"] else predmety["predvolena"]


def nevypisuje_sa(udaje: dict, obdobia: list[str]) -> bool:
    """Nie je predmet vypisany tak, ako by mal podla pravidelnosti?

    `semester` v xml je najnovsie obdobie z `obdobia`, v ktorom bol predmet vypisany. Ked je
    obdobi menej, ako pravidelnost vyzaduje (2 obdobia a `jednou za dva roky`), staci ktorekolvek.
    """
    if udaje.get("vypsan", "Ano") != "Ano" or udaje.get("pravidelnost") in PRAVIDLA["predmety"]["konciace"]:
        return True
    if udaje.get("semester") not in obdobia:  # obdobie mimo sablony - xml je z inej sablony, nevieme posudit
        return False
    return udaje["semester"] not in ocakavane_obdobia(udaje, obdobia)


def ocakavane_obdobia(udaje: dict, obdobia: list[str]) -> list[str]:
    """Posledne obdobia, z ktorych v niektorom ma byt predmet podla pravidelnosti vypisany
    (`predmety/obdobia` v pravidlach)."""
    return obdobia[-PRAVIDLA["predmety"]["obdobia"][pravidelnost(udaje)]:]


def nazov_predmetu(kod: str, slovniky: dict | None) -> str:
    """`PB154 - Základy databázových systémů` - kod s nazvom z xml (do hlaseni); holy kod, ked ho xml nepozna."""
    nazov = udaje_xml(kod, slovniky).get("nazev") if slovniky and "*" not in str(kod) else None
    return f"{kod} - {nazov}" if nazov else str(kod)


def miesto_predmetu(blok: str, kod: str, slovniky: dict | None) -> str:
    """`base/PB154 - Základy databázových systémů` - kde je predmet, na zaciatok hlasenia o nom."""
    return f"{blok}/{nazov_predmetu(kod, slovniky)}"


def chyba_kodu(kod: str, slovniky: dict) -> str | None:
    """None, ked je predmet v slovniku a vypisuje sa podla svojej pravidelnosti, inak text chyby."""
    if "*" in kod:  # zastupny kod (`*:CORE*`, `FSpS:p9*`) - nie je to konkretny predmet
        return None
    prefix, _, cislo = kod.rpartition(":")
    slovnik_name = (prefix or "fi").lower()  # bez predpony sa hlada vo fi
    if slovnik_name not in slovniky:
        return Zistenie(sprava("{kod}: slovnik '{slovnik}' v xml neexistuje", kod=kod, slovnik=slovnik_name), "slovnik")
    udaje = slovniky[slovnik_name].get(cislo)
    obdobia = zoznam_obdobi()
    if udaje is None:  # xml ma len predmety vypisane v obdobiach sablony - najskor sa dlho nevypisoval
        if obdobia:
            return Zistenie(sprava("{kod}: predmet bol naposledy vypísaný pred {obdobie} alebo neexistuje",
                                   kod=kod, obdobie=obdobia[0]), "neexistuje")
        return Zistenie(sprava("{kod}: predmet nie je v XML (nevypisuje sa alebo neexistuje)", kod=kod), "neexistuje")
    kod = nazov_predmetu(kod, slovniky)  # hlasenia o predmete, ktory v xml je, maju aj jeho nazov
    if nevypisuje_sa(udaje, obdobia):
        if udaje.get("vypsan", "Ano") != "Ano":
            return Zistenie(sprava('{kod}: predmet sa v obdobiach "{obdobia}" nevypisuje', kod=kod,
                                   obdobia=obdobia_zo_sablony()), "nevypisuje")
        if udaje.get("pravidelnost") in PRAVIDLA["predmety"]["konciace"]:
            posledne = sprava(" (naposledy v {semester})", semester=udaje["semester"]) if udaje.get("semester") else ""
            return Zistenie(sprava("{kod}: predmet má pravidelnosť „{pravidelnost}“{posledne} - ďalej sa už nebude "
                                   "vypisovať", kod=kod, pravidelnost=udaje["pravidelnost"], posledne=posledne),
                            "nevypisuje")
        if udaje.get("pravidelnost") == PRAVIDLA["predmety"]["posledny_raz"]:
            return Zistenie(sprava("{kod}: predmet sa vypisoval naposledy v {semester}, to nie je v posledných "
                                   "obdobiach {obdobia} - ďalej sa už nebude vypisovať", kod=kod,
                                   semester=udaje["semester"],
                                   obdobia=spoj(sprava(" alebo "), ocakavane_obdobia(udaje, obdobia))), "nevypisuje")
        ako_casto = udaje.get("pravidelnost") or sprava("bez pravidelnosti (berie sa {pravidelnost})",
                                                        pravidelnost=pravidelnost(udaje))
        return Zistenie(sprava("{kod}: predmet je {pravidelnost}, mal by byť vypísaný v {obdobia}, ale naposledy bol "
                               "vypísaný v {semester}", kod=kod, pravidelnost=ako_casto, semester=udaje["semester"],
                               obdobia=spoj(sprava(" alebo "), ocakavane_obdobia(udaje, obdobia))), "nevypisuje")
    return None


def kontrola_predmetov(yaml_dict: dict, slovniky: dict) -> list[str]:
    """Existuju vsetky predmety programu v nacitanom xml?

    Berie uz nacitany program (nie subor), aby sa dal skontrolovat aj neulozeny
    stav z aplikacie.
    """
    # predmety su len v `base:` a v blokoch specializacii (top-level kluce podla `spec:`)
    bloky = ["base"] + list((yaml_dict.get("spec") or {}))
    chyby = []
    for blok in bloky:
        for kod, only_warning, cesta in kody_predmetov(yaml_dict.get(blok), cesta=(blok,)):
            chyba = chyba_kodu(kod, slovniky)
            if chyba:
                chyby.append(Zistenie(sprava("{blok}/{chyba}", blok=blok, chyba=chyba), chyba.druh, only_warning, cesta))
    return chyby


# --- semestre ---

def semestre_z_textu(sem) -> list[int]:
    """Cisla semestrov z `sem:` (`5`, `"5,6/14,6"`, `"dev:2 ops:1"`); kredity za `/` sa vynechaju."""
    cisla = []
    for kus in str(sem).split("/")[0].split():
        for cislo in kus.split(":")[-1].split(","):
            if cislo.strip().isdigit():
                cisla.append(int(cislo))
    return cisla


def semester_nesedi(kod: str, sem, slovniky: dict) -> str | None:
    """Text problemu, ked `sem` predmetu nesedi s jeho pravidelnostou v xml, inak None.

    Predmet vypisovany kazdy semester je v poriadku vo vsetkych. Predmet vypisovany
    raz za rok (alebo raz za viac rokov) je v nepárnom semestri v podzim, v parnom v jaro.
    """
    prefix, _, cislo = str(kod).rpartition(":")
    udaje = (slovniky.get((prefix or "fi").lower()) or {}).get(cislo)
    if not udaje or pravidelnost(udaje) not in PRAVIDLA["predmety"]["rocne"]:
        return None
    obdobie = str(udaje.get("semester") or "").split(" ")[0]  # `"jaro 2027"` -> `jaro`
    if obdobie not in ("podzim", "jaro"):
        return None
    zle = [c for c in semestre_z_textu(sem) if (c % 2 == 1) != (obdobie == "podzim")]
    if not zle:
        return None
    ako_casto = udaje.get("pravidelnost") or sprava("{pravidelnost} (neuvedené)", pravidelnost=pravidelnost(udaje))
    return sprava("sem {sem} nesedí: predmet je {pravidelnost} v období {obdobie} ({parita} semestre)",
                  sem=", ".join(map(str, zle)), pravidelnost=ako_casto, obdobie=obdobie,
                  parita=sprava("nepárne") if obdobie == "podzim" else sprava("párne"))


def kontrola_semestrov(yaml_dict: dict, slovniky: dict) -> list[str]:
    """Sedi `sem` kazdeho predmetu (v bloku aj vo volbach) s jeho pravidelnostou?"""
    chyby = []

    def prejdi(blok, zoznam, cesta, rodic=False):
        for i, polozka in enumerate(zoznam or []):
            druh, nazov, udaje = rozober(polozka)
            only_warning = _only_warning(druh, udaje, rodic)
            if druh == "predmet" and udaje.get("sem") is not None:
                problem = semester_nesedi(str(nazov), udaje["sem"], slovniky)
                if problem:
                    chyby.append(Zistenie(sprava("{miesto}: {problem}", miesto=miesto_predmetu(blok, nazov, slovniky),
                                                 problem=problem),
                                          "semester", only_warning, cesta + (i,)))
            elif druh == "volba":
                prejdi(blok, udaje.get("list"), cesta + (i,), only_warning)

    for blok in ["base"] + list(yaml_dict.get("spec") or {}):
        prejdi(blok, yaml_dict.get(blok), (blok,))
    return chyby


def ponukane_ukoncenia(kod: str, slovniky: dict) -> list[str]:
    """Ukoncenia, ktore predmet ponuka (`vsechna_ukonceni` v xml, napr. `zk k z`); prazdne, ked ich nepozname."""
    prefix, _, cislo = str(kod).strip().rpartition(":")
    udaje = (slovniky.get((prefix or "fi").lower()) or {}).get(cislo) or {}
    return [u for u in str(udaje.get("vsechna_ukonceni") or "").split() if u != "-"]  # `-` = bez ukoncenia


def ukoncenie_nesedi(kod: str, completion, slovniky: dict) -> str | None:
    """Text problemu, ked predmet zadane `completion` neponuka, inak None.

    Predmet, ktory v xml nie je (alebo nema ziadne ukoncenie), sa neda overit - chybajuci predmet hlasi
    `kontrola_predmetov`.
    """
    ponukane = ponukane_ukoncenia(kod, slovniky)
    if completion in (None, "") or not ponukane or str(completion).strip() in ponukane:
        return None
    return sprava("ukončenie {ukoncenie} predmet neponúka (ponúka {ponukane})", ukoncenie=completion,
                  ponukane=", ".join(ponukane))


def kontrola_ukoncenia(yaml_dict: dict, slovniky: dict) -> list[str]:
    """Ponuka predmet (v bloku aj vo volbach) zadane `completion`?"""
    chyby = []

    def prejdi(blok, zoznam, cesta, rodic=False):
        for i, polozka in enumerate(zoznam or []):
            if polozka == SKIPBASE:
                continue
            druh, nazov, udaje = rozober(polozka)
            only_warning = _only_warning(druh, udaje, rodic)
            if druh == "predmet":
                problem = ukoncenie_nesedi(str(nazov), udaje.get("completion"), slovniky)
                if problem:
                    chyby.append(Zistenie(sprava("{miesto}: {problem}", miesto=miesto_predmetu(blok, nazov, slovniky),
                                                 problem=problem),
                                          "ukoncenie", only_warning, cesta + (i,)))
            elif druh == "volba":
                prejdi(blok, udaje.get("list"), cesta + (i,), only_warning)

    for blok in ["base"] + list(yaml_dict.get("spec") or {}):
        prejdi(blok, yaml_dict.get(blok), (blok,))
    return chyby


# --- garanti (checklist RVH, cast 3; tituly su v `garanti` v pravidla/pravidla.yaml) ---

def tituly_garanta_programu(typ) -> list[str] | None:
    """Tituly, z ktorych garant programu typu `typ` musi mat aspon jeden; None, ked pre typ pravidlo nie je."""
    return (PRAVIDLA["garanti"].get("program") or {}).get(typ)


def tituly_garanta_predmetu(typ, p) -> list[str] | None:
    """Tituly garanta predmetu s profilom `p` v programe typu `typ`; None = titul nie je predpisany (`P` v bc)."""
    return ((PRAVIDLA["garanti"].get("predmet") or {}).get(typ) or {}).get(p)


LUBOVOLNY_TITUL = "*"


def ma_titul(meno, tituly) -> bool:
    """Ma meno (`prof. RNDr. Václav Matyáš, M.Sc., Ph.D.`) aspon jeden z titulov? Velkost pismen nerozhoduje.
    `*` medzi titulmi = hocijaky garant (aj bez titulu)."""
    if LUBOVOLNY_TITUL in tituly:
        return True
    slova = {slovo.lower() for slovo in re.split(r"[\s,]+", str(meno or "")) if slovo}
    return any(titul.lower() in slova for titul in tituly)


def kontrola_garanta_programu(yaml_dict: dict) -> list[str]:
    """Ma garant programu (`garant:` v hlavicke) titul, ktory typ programu vyzaduje? Chyba celeho programu.

    Prazdny garant sa nekontroluje - program zo sablony ho este nema vyplneny.
    """
    tituly = tituly_garanta_programu(yaml_dict.get("type"))
    garant = str(yaml_dict.get("garant") or "").strip()
    if tituly is None or not garant or ma_titul(garant, tituly):  # zly `type` programu hlasi `kontrola_hodnot`
        return []
    return [Zistenie(sprava("garant programu {garant} nemá titul {tituly}, ktorý {typ} program vyžaduje",
                            garant=garant, tituly="/".join(tituly), typ=yaml_dict["type"]), "garant_programu")]


def garant_nesedi(kod: str, p, typ, slovniky: dict) -> str | None:
    """Text problemu, ked garant predmetu Z/P (`garant` z xml) nema titul, ktory program typu `typ` vyzaduje, inak None.

    Predmet, ktory v xml nie je alebo nema garanta (export zo starsej sablony), sa overit neda.
    """
    tituly = tituly_garanta_predmetu(typ, p)
    if tituly is None or "*" in str(kod):
        return None
    prefix, _, cislo = str(kod).strip().rpartition(":")
    garant = ((slovniky.get((prefix or "fi").lower()) or {}).get(cislo) or {}).get("garant")
    if not garant or ma_titul(garant, tituly):
        return None
    return sprava("garant {garant} nemá titul {tituly}, ktorý {typ} program vyžaduje pri predmete {p}", garant=garant,
                  tituly="/".join(tituly), typ=typ, p=p)


def kontrola_garantov_predmetov(yaml_dict: dict, slovniky: dict) -> list[str]:
    """Maju garanti predmetov s `p: Z` / `p: P` (v bloku aj vo volbach) titul, ktory typ programu vyzaduje?"""
    chyby = []

    def prejdi(blok, zoznam, cesta, rodic=False):
        for i, polozka in enumerate(zoznam or []):
            if polozka == SKIPBASE:
                continue
            druh, nazov, udaje = rozober(polozka)
            only_warning = _only_warning(druh, udaje, rodic)
            if druh == "predmet":
                problem = garant_nesedi(str(nazov), udaje.get("p"), yaml_dict.get("type"), slovniky)
                if problem:
                    chyby.append(Zistenie(sprava("{miesto}: {problem}", miesto=miesto_predmetu(blok, nazov, slovniky),
                                                 problem=problem),
                                          "garant_predmetu", only_warning, cesta + (i,)))
            elif druh == "volba":
                prejdi(blok, udaje.get("list"), cesta + (i,), only_warning)

    for blok in ["base"] + list(yaml_dict.get("spec") or {}):
        prejdi(blok, yaml_dict.get(blok), (blok,))
    return chyby


# --- kredity planov (smernica MU c. 1/2024, cl. 9-16; checklist RVH, cast 4; cisla su v `plany`, `suz`
#     a `zaverecna_praca` v pravidla/pravidla.yaml) ---

# typ planu urcuje kluc so zoznamom: `specializations` = plan so specializaciou, `variants` = jednoodborovy, hlavny
# (`major`) a vedlajsi (`minor`). `focs` typ planu neurcuju - su to velke povinne volitelne skupiny, z ktorych treba
# splnit aspon jednu; program s nimi (aj bez zoznamu) je jednoodborovy
VARIANTY = {"major": "hlavny", "minor": "vedlajsi"}
TYPY_PLANOV = {"jednoodborovy": sprava("jednoodborový"), "specializacia": sprava("so špecializáciou"),
               "hlavny": sprava("hlavný"), "vedlajsi": sprava("vedľajší")}


def typ_planu(yaml_dict: dict, kluc: str) -> str:
    """Typ planu specializacie / varianty `kluc` (kluc z `TYPY_PLANOV`)."""
    zoznam = next((k for k in ("focs", "variants", "specializations") if k in yaml_dict), None)
    if zoznam == "specializations":
        return "specializacia"
    if zoznam == "variants":
        return VARIANTY.get(kluc, "jednoodborovy")
    return "jednoodborovy"


def _casti_studia(obsah: dict) -> dict:
    """{(druh, nazov): (kredity, kody s neznamymi kreditmi, kody predmetov)} toho, co studium pozaduje.

    Povinne predmety, polozky planu s kreditmi v `sem` (`SDIPR` s `nobase`) a volby s kreditmi, ktore vyzaduju
    (`_kredity_volby`) - rovnako ako sucet v porovnani studii.
    """
    casti = {}
    for kod, predmet in obsah["predmety"].items():
        casti[("predmet", kod)] = (predmet["credits"] or 0, [kod] if predmet["credits"] is None else [], [kod])
    for kod, predmet in obsah["plan"].items():
        if predmet["credits"] is not None:  # ostatne plati volba, v ktorej su
            casti[("predmet", kod)] = (predmet["credits"], [], [kod])
    for nazov, volba in obsah["volby"].items():
        kredity, nezname = _kredity_volby(volba)
        casti[("volba", nazov)] = (kredity, nezname, list(volba["predmety"]))
    return casti


def _suz(casti: dict) -> dict:
    """{cast SUZ (kluc z `suz/casti` v pravidlach): kredity} z casti studia.

    Predmet alebo volba patri do casti, ked vsetky jej predmety zodpovedaju vzorom casti (`lang` s VB035, VB036,
    VV064 do zakladu); zarata sa do prvej takej casti.
    """
    casti_suz = PRAVIDLA["suz"]["casti"]
    sucty = dict.fromkeys(casti_suz, 0)
    for kredity, _, kody in casti.values():
        cast = next((c for c, pravidlo in casti_suz.items() if kody and all(zodpoveda(k, pravidlo["predmety"])
                                                                           for k in kody)), None)
        if cast is not None:
            sucty[cast] += kredity
    return sucty


def _nezname(casti) -> str:
    kody = list(dict.fromkeys(kod for _, nezname, _ in casti for kod in nezname))
    return sprava(" (bez predmetov s neznámymi kreditmi: {kody})", kody=", ".join(kody)) if kody else ""


def kontrola_kreditov(yaml_dict: dict, slovniky: dict) -> list[str]:
    """Sedia kredity kazdeho studia s kreditovym vymedzenim jeho typu planu (`plany` v pravidlach)?

    Volitelne predmety v YAMLe nie su, takze sa overuje, ze povinne a povinne volitelne predmety sa do planu
    zmestia a ze ich je dost. Studium s `focs` sa kontroluje s kazdou skupinou zvlast - student si moze vybrat
    ktorukolvek. Spolocna cast planu so specializaciou je to, co maju vsetky specializacie zoznamu (nie len
    `base:` - `SDIPR` byva v plane kazdej specializacie zvlast). Kredity textovych poziadaviek (`Získat celkem
    66 kreditů ...`) sa spocitat nedaju; predmet s neznamymi kreditmi sa do suctu nepocita a hlasenie ho vymenuje.
    """
    typ = yaml_dict.get("type")
    spec = yaml_dict.get("spec") or {}
    studia = studia_programu(yaml_dict)
    obsahy = {tuple(s["bloky"]): obsah_studia(s, slovniky) for s in studia}
    casti = {bloky: _casti_studia(obsah) for bloky, obsah in obsahy.items()}
    jednotlive = [c for bloky, c in casti.items() if len(bloky) == 1]
    spolocne = set.intersection(*(set(c) for c in jednotlive)) if jednotlive else set()

    zistenia = []
    for bloky, casti_studia in casti.items():
        if _bez_skupiny_focs(yaml_dict, bloky):
            continue  # bez skupiny `focs` studium nie je - kontroluje sa s kazdou z nich
        typ_pl = typ_planu(yaml_dict, bloky[0])
        pravidla = (PRAVIDLA["plany"].get(typ) or {}).get(typ_pl)
        if pravidla is None:  # zly `type` programu hlasi `kontrola_hodnot`
            continue
        studium, plan = "+".join(bloky), TYPY_PLANOV[typ_pl]

        zdroj = {k: pravidla[k] for k in ("clanok", "citacia") if k in pravidla}

        def zisti(text):
            zistenia.append(Zistenie(text, "kredity_planu", plan=studium, zdroj=zdroj))

        kredity = sum(kr for kr, _, _ in casti_studia.values())
        if kredity > pravidla["spolu"]:
            zisti(sprava("{studium}: povinné a povinne voliteľné predmety majú {kredity} kr., {plan} plán má spolu "
                         "{spolu} kr.", studium=studium, kredity=kredity, plan=plan, spolu=pravidla["spolu"]))
        if kredity < pravidla.get("min", 0):
            zisti(sprava("{studium}: povinné a povinne voliteľné predmety majú {kredity} kr., {plan} plán ich vyžaduje "
                         "aspoň {min} kr.{nezname}", studium=studium, kredity=kredity, plan=plan,
                         min=pravidla["min"], nezname=_nezname(casti_studia.values())))
        zaklad, kde = casti_studia, ""
        if typ_pl == "specializacia":
            zaklad = {k: v for k, v in casti_studia.items() if k in spolocne}
            kde = sprava(" v spoločnej časti")
            v_spolocnej = sum(kr for kr, _, _ in zaklad.values())
            if v_spolocnej < pravidla["spolocne"]:
                zisti(sprava("{studium}: spoločná časť má {kredity} kr. povinných a povinne voliteľných predmetov, "
                             "treba aspoň {min} kr.{nezname}", studium=studium, kredity=v_spolocnej,
                             min=pravidla["spolocne"], nezname=_nezname(zaklad.values())))
            od, do = pravidla["specializacia"]
            if not od <= kredity - v_spolocnej <= do:
                ostatne = [v for k, v in casti_studia.items() if k not in spolocne]
                zisti(sprava("{studium}: časť špecializácie má {kredity} kr., má mať {od}-{do} kr.{nezname}",
                             studium=studium, kredity=kredity - v_spolocnej, od=od, do=do,
                             nezname=_nezname(ostatne)))
        if "praca" in pravidla:
            praca = sum(kr for (druh, kod), (kr, _, _) in zaklad.items()
                        if druh == "predmet" and kod in PRAVIDLA["zaverecna_praca"])
            if praca < pravidla["praca"]:
                zisti(sprava("{studium}: záverečná práca má{kde} {kredity} kr., treba aspoň {min} kr.",
                             studium=studium, kde=kde, kredity=praca, min=pravidla["praca"]))
        jazyky = [j.upper() for j in PRAVIDLA["suz"]["jazyky_programu"]]
        if pravidla.get("suz") and str(yaml_dict.get("lang") or "CZ").upper() in jazyky:
            for cast, kredity_suz in _suz(zaklad).items():
                pravidlo = PRAVIDLA["suz"]["casti"][cast]
                if kredity_suz < pravidlo["kredity"]:
                    zistenia.append(Zistenie(sprava("{studium}: SUZ - {cast} má{kde} {kredity} kr., treba {min} kr.",
                                                    studium=studium, cast=z_udajov(pravidlo["nazov"]), kde=kde,
                                                    kredity=kredity_suz, min=pravidlo["kredity"]), "suz",
                                             plan=studium))
    return zistenia


def _bez_skupiny_focs(yaml_dict: dict, bloky) -> bool:
    """Je studium variant, ktory ma vlastne `focs`, ale bez skupiny? Taky plan sam nie je - kontroluje sa s nimi."""
    return len(bloky) == 1 and bool(((yaml_dict.get("spec") or {}).get(bloky[0]) or {}).get("focs"))


def kontrola_vedlajsieho_planu(yaml_dict: dict) -> list[str]:
    """Vedlajsi plan (minor) smie mat len program, ktory ma aj jednoodborovy alebo hlavny plan (smernica cl. 11
    ods. 3, cl. 16 ods. 4; typy su vo `vedlajsi_plan_s` v pravidlach). Chyba celeho programu."""
    zoznam = _kluce_specializacii(yaml_dict)
    typy = {typ_planu(yaml_dict, kluc) for kluc in zoznam}
    povolene = PRAVIDLA["vedlajsi_plan_s"]
    if "vedlajsi" not in typy or typy & set(povolene):
        return []
    vedlajsie = [k for k in zoznam if typ_planu(yaml_dict, k) == "vedlajsi"]
    kluc = next((k for k in ("focs", "variants", "specializations") if k in yaml_dict), "variants")
    return [Zistenie(sprava("{plany}: vedľajší plán smie byť len v programe, ktorý má aj {typy} plán "
                            "({kluc}: {zoznam})", plany=", ".join(vedlajsie), kluc=kluc, zoznam=", ".join(zoznam),
                            typy=spoj(sprava(" alebo "), [TYPY_PLANOV[t] for t in povolene])), "vedlajsi_plan")]


def kontrola_predmetov_z(yaml_dict: dict, slovniky: dict) -> list[str]:
    """Ma kazdy studijny plan aspon jeden zakladny teoreticky predmet profilujuceho zakladu (`p: Z`)?

    Plan vymedzuje predmety profilujuceho zakladu a ich zakladne teoreticke predmety (Rad kvality cl. 4 ods. 3
    pism. n, checklist cast 4). Pocitaju sa povinne predmety a predmety volieb studia; chyba jedneho planu.
    """
    zistenia = []
    for studium in studia_programu(yaml_dict):
        if _bez_skupiny_focs(yaml_dict, studium["bloky"]):
            continue
        obsah = obsah_studia(studium, slovniky)
        predmety = list(obsah["predmety"].values()) + [p for v in obsah["volby"].values() for p in v["predmety"].values()]
        if not any(p.get("p") == "Z" for p in predmety):
            plan = "+".join(studium["bloky"])
            zistenia.append(Zistenie(sprava("{studium}: študijný plán nemá žiadny základný teoretický predmet "
                                            "profilujúceho základu (p: Z)", studium=plan), "predmety_z", plan=plan))
    return zistenia


# dvojice textov, ktore maju byt v oboch jazykoch (charakteristika programu je v cestine aj anglictine - Rad kvality
# cl. 4 ods. 1); pri volbe nazov, pri texte v zozname jeho znenie
TEXTY_HLAVICKY = ("name", "desc", "grad")
TEXTY_SPEC = ("name", "desc", "reco")


def _prazdny(hodnota) -> bool:
    return not str(hodnota or "").strip()


def _len_jeden_jazyk(udaje: dict, zaklad: str) -> tuple[str, str] | None:
    """(vyplneny, prazdny) kluc, ked je text `zaklad` (`desc`) vyplneny len v jednom jazyku; inak None."""
    cz, en = zaklad + "CZ", zaklad + "EN"
    if _prazdny(udaje.get(cz)) == _prazdny(udaje.get(en)):
        return None
    return (en, cz) if _prazdny(udaje.get(cz)) else (cz, en)


def kontrola_prekladov(yaml_dict: dict) -> list[str]:
    """Je kazdy text programu (hlavicka, popisy planov, nazvy volieb, texty v zoznamoch) v oboch jazykoch, alebo
    v ziadnom? Text len v jednom jazyku chyba v katalogu druhej jazykovej verzie; prazdne oba (rozpracovany
    program zo sablony) chybou nie su."""
    zistenia = []

    def zisti(miesto, dvojica, only_warning=False, polozka=None):
        if dvojica:
            zistenia.append(Zistenie(sprava("{miesto}: {vyplneny} je vyplnené, {prazdny} chýba", miesto=miesto,
                                            vyplneny=dvojica[0], prazdny=dvojica[1]), "preklad", only_warning, polozka))

    for zaklad in TEXTY_HLAVICKY:
        zisti(sprava("hlavička"), _len_jeden_jazyk(yaml_dict, zaklad))
    for nazov, popis in (yaml_dict.get("spec") or {}).items():
        for zaklad in TEXTY_SPEC:
            zisti(f"spec/{nazov}", _len_jeden_jazyk(popis or {}, zaklad))

    def prejdi(miesto, zoznam, cesta, rodic=False):
        for i, polozka in enumerate(zoznam or []):
            if polozka == SKIPBASE:
                continue
            druh, nazov, udaje = rozober(polozka)
            only_warning = _only_warning(druh, udaje, rodic)
            if druh == "volba":
                zisti(f"{miesto}/{nazov}", _len_jeden_jazyk(udaje, "refn"), only_warning, cesta + (i,))
                prejdi(f"{miesto}/{nazov}", udaje.get("list"), cesta + (i,), only_warning)
            elif druh == "text":
                zisti(f"{miesto}/text", _len_jeden_jazyk(udaje, "text"), only_warning,
                      _oznacitelna(cesta + (i,), druh))

    for blok in ["base"] + list(yaml_dict.get("spec") or {}):
        prejdi(blok, yaml_dict.get(blok), (blok,))
    return zistenia


def suhrn_garanta(yaml_dict, subor: str = "") -> dict | None:
    """To, co z programu potrebuje `kontrola_garanta_programov`; None, ked to nie je program (pokazeny YAML)."""
    if not isinstance(yaml_dict, dict):
        return None
    return {"subor": subor, "uco": str(yaml_dict.get("garantuco") or "").strip(),
            "garant": str(yaml_dict.get("garant") or "").strip(), "type": yaml_dict.get("type"),
            "nameCZ": str(yaml_dict.get("nameCZ") or "").strip()}


def suhrny_garantov(subory) -> dict:
    """{subor: `suhrn_garanta`} - kazdy subor sa nacita raz; pokazeny chyba (hlasi ho kontrola struktury)."""
    suhrny = {}
    for subor in subory:
        try:
            suhrn = suhrn_garanta(yaml.safe_load(Path(subor).read_text(encoding="utf-8")), Path(subor).name)
        except (OSError, yaml.YAMLError):
            continue
        if suhrn:
            suhrny[Path(subor)] = suhrn
    return suhrny


def ine_programy(subory, okrem=None, suhrny: dict | None = None) -> list[dict]:
    """`suhrn_garanta` vsetkych suborov okrem `okrem` (ten sa kontroluje, mozno v neulozenom stave);
    `suhrny` = uz nacitane `suhrny_garantov(subory)`."""
    suhrny = suhrny_garantov(subory) if suhrny is None else suhrny
    okrem = None if okrem is None else Path(okrem).resolve()
    return [suhrn for subor, suhrn in suhrny.items() if okrem is None or subor.resolve() != okrem]


def _kluc_garanta(suhrn: dict) -> str:
    return suhrn["uco"] or suhrn["garant"]  # bez UCO aspon podla mena


def kontrola_garanta_programov(yaml_dict: dict, ine: list[dict]) -> list[str]:
    """Garantuje garant tohto programu aj iny program rovnakeho typu? Smie najviac jeden bakalarsky a jeden
    magistersky program; jazykove mutacie (rovnaky `nameCZ` a typ, napr. `nmgr_viz_cz` a `nmgr_viz_en`) sa
    nepocitaju (narizeni vlady 274/2016, Hlava II A.1; checklist cast 3). `ine` = `ine_programy(...)`."""
    ja = suhrn_garanta(yaml_dict)
    if not ja or not _kluc_garanta(ja):
        return []
    dalsie = sorted({f"{x['subor']} ({x['nameCZ']})" for x in ine
                     if _kluc_garanta(x) == _kluc_garanta(ja) and x["type"] == ja["type"] and x["nameCZ"] != ja["nameCZ"]})
    if not dalsie:
        return []
    return [Zistenie(sprava("garant programu {garant} garantuje aj {programy} - smie mať najviac jeden {typ} program "
                            "(jazykové mutácie sa nerátajú)", garant=ja["garant"] or ja["uco"],
                            programy=", ".join(dalsie), typ=ja["type"]), "garant_programov")]


# --- hodnoty, ktore editor berie ako volny text ---

def chyba_sem(sem, yaml_dict: dict) -> str | None:
    """Text chyby, ked `sem` nie je platny zapis (CLAUDE.md, mini-jazyk `sem:`), inak None.

    Generator pri chybe bud spadne (`sem: 7` v bc, `"5,6/14"`), alebo cast zapisu ticho
    zahodi (predpona neznamej specializacie, kredity navyse) - preto sa to kontroluje tu.
    """
    if isinstance(sem, bool) or not isinstance(sem, (int, str)):
        return sprava("sem {sem!r}: ma byt cislo alebo text", sem=sem)
    semestre = {str(i) for i in range(1, 7 if yaml_dict.get("type") == "bc" else 5)}
    text = str(sem)
    if ":" in text:
        casti = [kus.split(":") for kus in text.split(" ")]
        if any(len(cast) != 2 for cast in casti):
            return sprava("sem {sem!r}: zapis pre specializacie je `nazov:semester` oddelene jednou medzerou", sem=text)
        nazvy = {"base", *(yaml_dict.get("spec") or {})}
        nezname = [nazov for nazov, _ in casti if nazov not in nazvy]
        if nezname:
            return sprava("sem {sem!r}: specializacia {nazvy} neexistuje", sem=text, nazvy=", ".join(nezname))
    else:
        casti = [(None, text)]
    for _, cast in casti:
        sem_cast, lomka, kredity = cast.partition("/")
        zle = [s for s in sem_cast.split(",") if s not in semestre]
        if zle:
            return sprava("sem {sem!r}: semester {zle} nie je v plane (platne su {od}-{do})", sem=text,
                          zle=", ".join(map(repr, zle)), od=min(semestre), do=max(semestre))
        if lomka:
            kredity = kredity.split(",")
            if not all(k.isdigit() for k in kredity):
                return sprava("sem {sem!r}: kredity za `/` musia byt cele cisla", sem=text)
            if len(kredity) != len(sem_cast.split(",")):
                return sprava("sem {sem!r}: pocet kreditov za `/` nesedi s poctom semestrov", sem=text)
    return None


def kontrola_hodnot(yaml_dict: dict) -> list[str]:
    """`sem`, `type` volby, `credits`, `p` a kody predmetov maju tvar, ktory generator pozna."""
    chyby = []
    if yaml_dict.get("type") not in ("bc", "nmgr"):
        chyby.append(Zistenie(sprava("type programu {typ!r}: ma byt bc alebo nmgr", typ=yaml_dict.get("type")),
                              "type_programu"))

    # uzol akreditacnej sablony je v katalogu text; cislo bez uvodzoviek by v nom bolo cislo
    planid = [("", yaml_dict.get(PLAN_ID))] + [(f"spec/{plan}", popis.get(PLAN_ID))
                                               for plan, popis in (yaml_dict.get("spec") or {}).items()
                                               if isinstance(popis, dict)]
    for miesto, hodnota in planid:
        if hodnota is not None and not isinstance(hodnota, str):
            chyby.append(Zistenie(sprava("{miesto}planId {hodnota!r} ma byt text (cislo uzla v uvodzovkach)",
                                         miesto=f"{miesto}: " if miesto else "", hodnota=hodnota), "plan_id"))

    def skontroluj(cesta, udaje, only_warning, polozka):
        if "sem" in udaje:
            problem = chyba_sem(udaje["sem"], yaml_dict)
            if problem:
                chyby.append(Zistenie(sprava("{miesto}: {problem}", miesto=cesta, problem=problem), "sem",
                                      only_warning, polozka))
        if "credits" in udaje and (isinstance(udaje["credits"], bool) or not isinstance(udaje["credits"], int)):
            chyby.append(Zistenie(sprava("{miesto}: credits {kredity!r} ma byt cele cislo", miesto=cesta,
                                         kredity=udaje["credits"]), "credits", only_warning, polozka))

    def prejdi(cesta, zoznam, miesto, rodic=False):
        for i, polozka in enumerate(zoznam or []):
            if polozka == SKIPBASE:
                continue
            druh, nazov, udaje = rozober(polozka)
            only_warning = _only_warning(druh, udaje, rodic)
            oznacit = _oznacitelna(miesto + (i,), druh)
            if druh == "predmet":
                # medzery su povolene: zoznam volby moze mat aj slovny popis (`free` v nmgr_ucit)
                if not isinstance(nazov, str) or not nazov.strip():
                    chyby.append(Zistenie(sprava("{miesto}: kod predmetu {kod!r} ma byt neprazdny text", miesto=cesta,
                                                 kod=nazov), "kod", only_warning, oznacit))
                if "p" in udaje and udaje["p"] not in ("Z", "P"):
                    chyby.append(Zistenie(sprava("{miesto}: p {p!r} ma byt Z alebo P", miesto=f"{cesta}/{nazov}",
                                                 p=udaje["p"]), "p", only_warning, oznacit))
                skontroluj(f"{cesta}/{nazov}", udaje, only_warning, oznacit)
            elif druh == "text":
                skontroluj(f"{cesta}/text", udaje, only_warning, oznacit)
            elif druh == "volba":
                typ = udaje.get("type")
                if typ is not None and not re.fullmatch(r"\d+:\d+", str(typ)):
                    chyby.append(Zistenie(sprava("{miesto}: type {typ!r} ma byt `pocet:kredity` (napr. 1:0)",
                                                 miesto=f"{cesta}/{nazov}", typ=typ), "type_volby", only_warning, oznacit))
                skontroluj(f"{cesta}/{nazov}", udaje, only_warning, oznacit)
                prejdi(f"{cesta}/{nazov}", udaje.get("list"), miesto + (i,), only_warning)

    for blok in ["base"] + list(yaml_dict.get("spec") or {}):
        prejdi(blok, yaml_dict.get(blok), (blok,))
    chyby += _chyby_only_warning_programu(yaml_dict)
    return chyby


def _chyby_only_warning_programu(yaml_dict: dict) -> list[str]:
    """Zle polozky zoznamu `only_warning:` hlavicky - kazda zvlast, s tym, ako sa ma napisat."""
    if "only_warning" not in yaml_dict:
        return []
    hodnota = yaml_dict["only_warning"]
    if not isinstance(hodnota, list):
        return [Zistenie(sprava("only_warning v hlavičke {hodnota!r}: má byť zoznam, napr. [garant_programu, "
                                "'kredity_planu:single']", hodnota=hodnota), "only_warning_programu")]
    studia = studia_v_hlavicke(yaml_dict)
    chyby = []
    for polozka in hodnota:
        if not chyba_oznacenia_programu(polozka, yaml_dict):
            continue
        druh = str(polozka).partition(":")[0]
        if druh in PLANOVE:  # holy druh planu alebo neexistujuce studium
            text = sprava("only_warning v hlavičke: {polozka!r} - {druh} sa označuje pre každé štúdium zvlášť, "
                          "napr. {navrh}", polozka=polozka, druh=druh,
                          navrh=", ".join(f"{druh}:{s}" for s in studia))
        else:
            text = sprava("only_warning v hlavičke: {polozka!r} nepoznáme - môže byť garant_programu, "
                          "kredity_planu:štúdium a suz:štúdium (štúdiá: {studia})", polozka=polozka,
                          studia=", ".join(studia))
        chyby.append(Zistenie(text, "only_warning_programu"))
    return chyby


# --- cely subor (to, co sa kontroluje pri ulozeni) ---

def _zistenia_struktury(obsah: dict) -> list[str]:
    return kontrola_volieb(obsah) + kontrola_specializacii(obsah) + kontrola_hodnot(obsah)


def kontrola_struktury(text: str) -> list[str]:
    """Struktura programu v texte YAMLu: platny YAML, da sa z neho generovat katalog, volby sedia.

    Zistenia poloziek s `only_warning` tu nie su (pozri `only_warning_struktury`), az na pripad, ked
    generator spadne: katalog by nevznikol, `only_warning` to nezachrani a zistenia vysvetluju preco.
    """
    chyby = kontrola_yaml_text(text)
    if chyby:
        return chyby
    generovanie = kontrola_generovania(text)
    obsah = yaml.safe_load(text)
    try:
        zistenia = _zistenia_struktury(obsah)
    except Exception as chyba:  # program je tak pokazeny, ze ho kontroly nevedia prejst
        return generovanie or [Zistenie(sprava("kontrola struktury zlyhala: {typ}: {chyba}",
                                               typ=type(chyba).__name__, chyba=str(chyba)), "generovanie")]
    chyby = [z for z in zistenia if not z.only_warning]
    # generator pada aj na chybach, ktore kontroly popisu presnejsie (`sem: 7` -> KeyError: '7')
    return chyby or (generovanie + zistenia if generovanie else [])


def only_warning_struktury(text: str) -> list[str]:
    """Zistenia struktury pri polozkach s `only_warning`; prazdne, ked sa program neda skontrolovat."""
    try:
        return [z for z in _zistenia_struktury(yaml.safe_load(text)) if z.only_warning]
    except Exception:  # pokazeny program hlasi `kontrola_struktury`
        return []


def kontrola_rozvrhu(yaml_dict: dict) -> list[str]:
    """Polozka "len do rozvrhu" (`nobase: true`) musi mat rozvrh (`sem`), inak v katalogu nie je nikde.

    Vynimka je volba, na ktoru odkazuje ina volba (`{choice: naval_bio}`) - do katalogu sa
    dostane cez odkaz. Kontroluju sa polozky priamo v blokoch; vo vnutri zoznamu volby
    generator `nobase` nepouziva.
    """
    odkazy = set()

    def zber_odkazov(zoznam):
        for polozka in zoznam or []:
            druh, nazov, udaje = rozober(polozka)
            if druh == "odkaz":
                odkazy.add(nazov)
            elif druh == "volba":
                zber_odkazov(udaje.get("list"))

    bloky = ["base"] + list(yaml_dict.get("spec") or {})
    for blok in bloky:
        zber_odkazov(yaml_dict.get(blok))

    chyby = []
    for blok in bloky:
        for i, polozka in enumerate(yaml_dict.get(blok) or []):
            if polozka == SKIPBASE:
                continue
            druh, nazov, udaje = rozober(polozka)
            if not udaje.get("nobase") or udaje.get("sem") not in (None, ""):
                continue
            if druh == "volba" and nazov in odkazy:
                continue
            popis = sprava("text '{text}'", text=str(udaje.get("textCZ") or "")[:40]) if druh == "text" else nazov
            dosledok = (sprava("v katalogu bude len v `choices`, nic ju nepouzije") if druh == "volba"
                        else sprava("v katalogu nebude nikde"))
            chyby.append(Zistenie(sprava("{blok}/{popis}: je len do rozvrhu, ale nema rozvrh (sem) - {dosledok}",
                                         blok=blok, popis=popis, dosledok=dosledok), "rozvrh",
                                  _only_warning(druh, udaje), _oznacitelna((blok, i), druh)))
    return chyby


def _zistenia_obsahu(yaml_dict: dict, slovniky: dict, ine=None) -> list[str]:
    programove = only_warning_programu(yaml_dict)
    zistenia = (kontrola_predmetov(yaml_dict, slovniky) + kontrola_semestrov(yaml_dict, slovniky)
                + kontrola_ukoncenia(yaml_dict, slovniky) + kontrola_rozvrhu(yaml_dict)
                + kontrola_garanta_programu(yaml_dict) + kontrola_garantov_predmetov(yaml_dict, slovniky)
                + kontrola_kreditov(yaml_dict, slovniky) + kontrola_vedlajsieho_planu(yaml_dict)
                + kontrola_predmetov_z(yaml_dict, slovniky) + kontrola_prekladov(yaml_dict)
                + (kontrola_garanta_programov(yaml_dict, ine) if ine is not None else []))
    for zistenie in zistenia:  # chyby celeho programu a jednotlivych planov umlci `only_warning` v hlavicke
        if zistenie_programu(zistenie) in programove:
            zistenie.only_warning = True
    return zistenia


def kontrola_obsahu(yaml_dict: dict, slovniky: dict, ine=None) -> list[str]:
    """Obsah programu: existencia predmetov a semestre voci xml, rozvrh poloziek len do rozvrhu, tituly garantov,
    kredity planov, vedlajsi plan, predmety Z a texty v oboch jazykoch podla smernice a Radu kvality.

    `ine` = `ine_programy(...)` ostatnych suborov - len s nimi sa kontroluje, ci garant negarantuje viac programov.
    """
    return [z for z in _zistenia_obsahu(yaml_dict, slovniky, ine) if not z.only_warning]


def only_warning_obsahu(yaml_dict: dict, slovniky: dict, ine=None) -> list[str]:
    """To iste ako `kontrola_obsahu`, ale pre polozky s `only_warning`."""
    return [z for z in _zistenia_obsahu(yaml_dict, slovniky, ine) if z.only_warning]


def kontrola_upozorneni(yaml_dict: dict, slovniky: dict) -> list[str]:
    """Predmety (aj vo volbach), ktorych zadane `credits` / `completion` nie su doporucene z xml.

    Nie su to chyby - ina hodnota moze byt umysel; editor ich pri ulozeni nekontroluje.
    """
    upozornenia = []

    def prejdi(blok, zoznam):
        for polozka in zoznam or []:
            if polozka == SKIPBASE:
                continue
            druh, nazov, udaje = rozober(polozka)
            if druh == "volba":
                prejdi(blok, udaje.get("list"))
            if druh != "predmet" or "*" in str(nazov):
                continue
            doporucene = z_xml(str(nazov), slovniky)[:2]
            for kluc, popis, druh_zistenia, navrh in (
                    ("credits", sprava("kredity"), "ine_kredity", doporucene[0]),
                    ("completion", sprava("ukončenie"), "ine_ukoncenie", doporucene[1])):
                zadane = udaje.get(kluc)
                # predmet, ktory v xml nie je, nema doporucenu hodnotu - to hlasi kontrola_predmetov
                if zadane in (None, "") or not navrh or str(zadane).strip() == navrh:
                    continue
                if kluc == "completion" and ukoncenie_nesedi(str(nazov), zadane, slovniky):
                    continue  # neponukane ukoncenie je chyba (`kontrola_ukoncenia`), nie upozornenie
                upozornenia.append(Zistenie(sprava("{miesto}: {popis} {zadane} (doporučené {navrh})", popis=popis,
                                                   miesto=miesto_predmetu(blok, nazov, slovniky), zadane=zadane,
                                                   navrh=navrh), druh_zistenia))

    for blok in ["base"] + list(yaml_dict.get("spec") or {}):
        prejdi(blok, yaml_dict.get(blok))
    return upozornenia
