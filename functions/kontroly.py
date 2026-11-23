"""Kontroly YAMLov a XML so zoznamom predmetov.

Pouzivaju ich skripty v `pipeline_tests/` (CI) aj aplikacia. Kazda kontrola vrati
zoznam textov chyb, prazdny zoznam znamena, ze je vsetko v poriadku.

Predmet alebo volba s `only_warning: true` nezhodi pipeline ani nezastavi ulozenie: jej zistenia
`kontrola_struktury` a `kontrola_obsahu` nevratia, su v `only_warning_struktury` / `only_warning_obsahu`.
"""
from pathlib import Path
import json
import re
import tempfile

import yaml

from .jazyk import Sprava, spoj, sprava
from .yaml_to_json import rozober, yaml_to_json, UDAJE_VOLBY, SKIPBASE
from .editor_predmety import z_xml

ROOT = Path(__file__).resolve().parent.parent
XML_PATH = ROOT / "subjects" / "prezentator.xml"
SABLONA_XML_PATH = ROOT / "subjects" / "sablona_na_vygenerovani_predmetu.txt"
YAML_DIR = ROOT / "yamls"
SABLONY_DIR = ROOT / "sablony_yaml"


# --- druhy zisteni ---

class Zistenie(Sprava):
    """Text chyby, ktory si pamata svoj druh (kluc z `DRUHY`) - zalozka Kontrola podla neho filtruje.

    Inak je to obycajny str, takze ho ostatne miesta (editor, CI) pouzivaju ako doteraz. Ked je `text` `sprava(...)`,
    aplikacia ho vypise v jazyku rozhrania (`preloz`); v CI ostava slovensky.
    `only_warning` = zistenie patri polozke s `only_warning: true`, hlasi sa len ako upozornenie.
    `polozka` = cesta k polozke, ktorej `only_warning` zistenie umlci: `(blok, i)` v bloku, `(blok, i, j, ...)`
    v zozname volby (kazdy dalsi index ide do `list` volby); None, ked sa zistenie oznacit neda.
    """
    def __new__(cls, text, druh="ine", only_warning=False, polozka=None):
        zistenie = super().__new__(cls, text, getattr(text, "sablona", None), getattr(text, "parametre", None))
        zistenie.druh = druh
        zistenie.only_warning = only_warning
        zistenie.polozka = polozka
        return zistenie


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
    "sem": "zlý zápis sem",
    "credits": "credits nie je celé číslo",
    "kod": "prázdny kód predmetu",
    "p": "p nie je Z/P",
    "type_volby": "type voľby nie je pocet:kredity",
    "nazov": "rovnaký názov súboru v inom priečinku",
}
DRUHY_OBSAHU = {
    "slovnik": "fakulta (slovník) v XML neexistuje",
    "neexistuje": "predmet nie je na fakulte alebo neexistuje",
    "nevypisuje": "predmet sa v zadaných obdobiach nevypisuje",
    "semester": "sem nesedí s pravidelnosťou",
    "ukoncenie": "ukončenie, ktoré predmet neponúka",
    "rozvrh": "len do rozvrhu, ale bez sem",
}
# upozornenia nie su chyby - editor ich pri ulozeni nekontroluje a v zalozke su predvolene vypnute
DRUHY_UPOZORNENI = {
    "ine_kredity": "kredity iné než doporučené v XML",
    "ine_ukoncenie": "ukončenie iné než doporučené v XML",
}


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
    text = re.sub(r",\s*([}\]])", r"\1", text)  # remove , at the end for json compatibility
    # nazvy predmetov maju niekedy neescapovane uvodzovky (`Syntetické metody "zelené" chemie`)
    text = re.sub(r'^(\s*"nazev":\s*")(.*)(",?\s*)$',
                  lambda m: m.group(1) + m.group(2).replace('"', '\\"') + m.group(3), text, flags=re.MULTILINE)
    return json.loads(text)


def nacitaj_xml(path: Path = XML_PATH) -> dict:
    with open(path, encoding="utf-8") as f:
        return nacitaj_xml_text(f.read())


def kontrola_xml(path: Path = XML_PATH) -> list[str]:
    try:
        nacitaj_xml(path)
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

    Katalog sa vola podla nazvu suboru (`generated_jsons/<nazov>.json`), CONVERT by jeden prepisal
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


# v kolkych poslednych obdobiach musi byt predmet vypisany podla pravidelnosti;
# chybajuca (alebo ina) pravidelnost sa berie ako jednou ročně
POSLEDNYCH_OBDOBI = {"každý semestr": 1, "jednou ročně": 2, "jednou za dva roky": 4, "jednou za tři roky": 6}
# pravidelnost predmetu, ktory sa uz dalej vypisovat nebude (v programe by nemal byt)
KONCIACE = {"naposledy", "již není vypisováno"}


def nevypisuje_sa(udaje: dict, obdobia: list[str]) -> bool:
    """Nie je predmet vypisany tak, ako by mal podla pravidelnosti?

    `semester` v xml je najnovsie obdobie z `obdobia`, v ktorom bol predmet vypisany. Ked je
    obdobi menej, ako pravidelnost vyzaduje (2 obdobia a `jednou za dva roky`), staci ktorekolvek.
    """
    if udaje.get("vypsan", "Ano") != "Ano" or udaje.get("pravidelnost") in KONCIACE:
        return True
    if udaje.get("semester") not in obdobia:  # obdobie mimo sablony - xml je z inej sablony, nevieme posudit
        return False
    return udaje["semester"] not in ocakavane_obdobia(udaje, obdobia)


def ocakavane_obdobia(udaje: dict, obdobia: list[str]) -> list[str]:
    """Posledne obdobia, z ktorych v niektorom ma byt predmet podla pravidelnosti vypisany."""
    return obdobia[-POSLEDNYCH_OBDOBI.get(udaje.get("pravidelnost") or "", 2):]


def chyba_kodu(kod: str, slovniky: dict) -> str | None:
    """None, ked je predmet v slovniku a vypisuje sa podla svojej pravidelnosti, inak text chyby."""
    if "*" in kod:  # zastupny kod (`*:CORE*`, `FSpS:p9*`) - nie je to konkretny predmet
        return None
    prefix, _, cislo = kod.rpartition(":")
    slovnik_name = (prefix or "fi").lower()  # bez predpony sa hlada vo fi
    if slovnik_name not in slovniky:
        return Zistenie(sprava("{kod}: slovnik '{slovnik}' v xml neexistuje", kod=kod, slovnik=slovnik_name), "slovnik")
    udaje = slovniky[slovnik_name].get(cislo)
    if udaje is None:
        return Zistenie(sprava("{kod}: predmet nie je na fakulte '{slovnik}' alebo neexistuje",
                               kod=kod, slovnik=slovnik_name), "neexistuje")
    obdobia = zoznam_obdobi()
    if nevypisuje_sa(udaje, obdobia):
        if udaje.get("vypsan", "Ano") != "Ano":
            return Zistenie(sprava('{kod}: predmet sa v obdobiach "{obdobia}" nevypisuje', kod=kod,
                                   obdobia=obdobia_zo_sablony()), "nevypisuje")
        if udaje.get("pravidelnost") in KONCIACE:
            posledne = sprava(" (naposledy v {semester})", semester=udaje["semester"]) if udaje.get("semester") else ""
            return Zistenie(sprava("{kod}: predmet má pravidelnosť „{pravidelnost}“{posledne} - ďalej sa už nebude "
                                   "vypisovať", kod=kod, pravidelnost=udaje["pravidelnost"], posledne=posledne),
                            "nevypisuje")
        pravidelnost = udaje.get("pravidelnost") or sprava("bez pravidelnosti (berie sa jednou ročně)")
        return Zistenie(sprava("{kod}: predmet je {pravidelnost}, mal by byť vypísaný v {obdobia}, ale naposledy bol "
                               "vypísaný v {semester}", kod=kod, pravidelnost=pravidelnost, semester=udaje["semester"],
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

# pravidelnost, pri ktorej sa predmet vypisuje v jednom semestri roka: nepárny semester = podzim, pary = jaro;
# chybajuca pravidelnost sa berie ako jednou ročně
JEDNOU_ROCNE = {"jednou ročně", "jednou za dva roky", "jednou za tři roky", ""}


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
    if not udaje or (udaje.get("pravidelnost") or "") not in JEDNOU_ROCNE:
        return None
    obdobie = str(udaje.get("semester") or "").split(" ")[0]  # `"jaro 2027"` -> `jaro`
    if obdobie not in ("podzim", "jaro"):
        return None
    zle = [c for c in semestre_z_textu(sem) if (c % 2 == 1) != (obdobie == "podzim")]
    if not zle:
        return None
    pravidelnost = udaje.get("pravidelnost") or sprava("jednou ročně (neuvedené)")
    return sprava("sem {sem} nesedí: predmet je {pravidelnost} v období {obdobie} ({parita} semestre)",
                  sem=", ".join(map(str, zle)), pravidelnost=pravidelnost, obdobie=obdobie,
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
                    chyby.append(Zistenie(sprava("{miesto}: {problem}", miesto=f"{blok}/{nazov}", problem=problem),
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
                    chyby.append(Zistenie(sprava("{miesto}: {problem}", miesto=f"{blok}/{nazov}", problem=problem),
                                          "ukoncenie", only_warning, cesta + (i,)))
            elif druh == "volba":
                prejdi(blok, udaje.get("list"), cesta + (i,), only_warning)

    for blok in ["base"] + list(yaml_dict.get("spec") or {}):
        prejdi(blok, yaml_dict.get(blok), (blok,))
    return chyby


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


def _zistenia_obsahu(yaml_dict: dict, slovniky: dict) -> list[str]:
    return (kontrola_predmetov(yaml_dict, slovniky) + kontrola_semestrov(yaml_dict, slovniky)
            + kontrola_ukoncenia(yaml_dict, slovniky) + kontrola_rozvrhu(yaml_dict))


def kontrola_obsahu(yaml_dict: dict, slovniky: dict) -> list[str]:
    """Obsah programu: existencia predmetov a semestre voci xml, rozvrh poloziek len do rozvrhu."""
    return [z for z in _zistenia_obsahu(yaml_dict, slovniky) if not z.only_warning]


def only_warning_obsahu(yaml_dict: dict, slovniky: dict) -> list[str]:
    """To iste ako `kontrola_obsahu`, ale pre polozky s `only_warning`."""
    return [z for z in _zistenia_obsahu(yaml_dict, slovniky) if z.only_warning]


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
                                                   miesto=f"{blok}/{nazov}", zadane=zadane, navrh=navrh), druh_zistenia))

    for blok in ["base"] + list(yaml_dict.get("spec") or {}):
        prejdi(blok, yaml_dict.get(blok))
    return upozornenia
