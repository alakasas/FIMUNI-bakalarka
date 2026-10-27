"""Kontroly YAMLov a XML so zoznamom predmetov.

Pouzivaju ich skripty v `pipeline_tests/` (CI) aj aplikacia. Kazda kontrola vrati
zoznam textov chyb, prazdny zoznam znamena, ze je vsetko v poriadku.
"""
from pathlib import Path
import json
import re
import tempfile

import yaml

from .yaml_to_json import rozober, yaml_to_json, UDAJE_VOLBY, SKIPBASE
from .editor_predmety import z_xml

ROOT = Path(__file__).resolve().parent.parent
XML_PATH = ROOT / "subjects" / "prezentator.xml"
SABLONA_XML_PATH = ROOT / "subjects" / "sablona_na_vygenerovani_predmetu.txt"
YAML_DIR = ROOT / "yamls"
SABLONY_DIR = ROOT / "sablony_yaml"


# --- druhy zisteni ---

class Zistenie(str):
    """Text chyby, ktory si pamata svoj druh (kluc z `DRUHY`) - zalozka Kontrola podla neho filtruje.

    Inak je to obycajny str, takze ho ostatne miesta (editor, CI) pouzivaju ako doteraz.
    """
    def __new__(cls, text, druh="ine"):
        zistenie = super().__new__(cls, text)
        zistenie.druh = druh
        return zistenie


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
}
DRUHY_OBSAHU = {
    "slovnik": "fakulta (slovník) v XML neexistuje",
    "neexistuje": "predmet nie je na fakulte alebo neexistuje",
    "nevypisuje": "predmet sa v zadaných obdobiach nevypisuje",
    "semester": "sem nesedí s pravidelnosťou",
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
        return [Zistenie("YAML nie je mapa (jeden program)", "yaml")]
    return []


def kontrola_yaml(path: Path) -> list[str]:
    with open(path, "r", encoding="utf-8") as file:
        return kontrola_yaml_text(file.read())


def kontrola_volieb(yaml_dict: dict) -> list[str]:
    """Kazdy odkaz `{choice: X}` ma volbu X a rovnako pomenovane volby maju rovnaky obsah.

    Volba s rovnakym nazvom sa moze opakovat vo viacerych specializaciach (`hwprog`),
    do katalogu ide ale len jedna - ked sa obsah lisi, generator ticho vezme poslednu.
    """
    obsahy, odkazy, chyby = {}, [], []

    def prejdi(zoznam):
        for polozka in zoznam or []:
            druh, nazov, udaje = rozober(polozka)
            if druh == "volba":
                obsahy.setdefault(nazov, []).append({k: udaje[k] for k in UDAJE_VOLBY if k in udaje})
                prejdi(udaje.get("list"))
            elif druh == "odkaz":
                odkazy.append(nazov)

    for blok in ["base"] + list(yaml_dict.get("spec") or {}):
        prejdi(yaml_dict.get(blok))

    chyby += [Zistenie(f"volba '{n}' je v programe viackrat s roznym obsahom", "volba_obsah")
              for n, o in obsahy.items() if any(x != o[0] for x in o)]
    chyby += [Zistenie(f"odkaz na neexistujucu volbu '{o}'", "odkaz") for o in odkazy if o not in obsahy]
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
                chyby.append(Zistenie(f"{kluc}: specializacia '{nazov}' nema popis v spec", "spec_popis"))
    for nazov, popis in spec.items():
        for podriadena in (popis or {}).get("focs") or []:
            if podriadena not in spec:
                chyby.append(Zistenie(f"spec/{nazov}/focs: specializacia '{podriadena}' nema popis v spec", "spec_popis"))

    def kruh(nazov, cesta):
        for podriadena in ((spec.get(nazov) or {}).get("focs") or []):
            if podriadena in cesta:
                return cesta + [podriadena]
            najdeny = kruh(podriadena, cesta + [podriadena])
            if najdeny:
                return najdeny
        return None

    kruhy = {tuple(sorted(set(k))): k for k in (kruh(n, [n]) for n in spec) if k}
    chyby += [Zistenie(f"focs tvoria kruh: {' -> '.join(k)}", "focs_kruh") for k in kruhy.values()]
    return chyby


def kontrola_generovania(text: str) -> list[str]:
    """Da sa z textu YAMLu vygenerovat katalog? (to, co robi tlacidlo CONVERT)"""
    with tempfile.TemporaryDirectory() as adresar:
        vstup, vystup = Path(adresar) / "program.yaml", Path(adresar) / "program.json"
        vstup.write_text(text, encoding="utf-8")
        try:
            yaml_to_json(vstup, vystup)
        except Exception as chyba:
            return [Zistenie(f"generovanie katalogu zlyhalo: {type(chyba).__name__}: {chyba}", "generovanie")]
    return []


def yaml_subory(adresar: Path = YAML_DIR) -> list[Path]:
    return sorted(p for p in adresar.rglob("*")
                  if p.is_file() and p.suffix.lower() in {".yaml", ".yml"})


# --- obsah ---

def kody_predmetov(zoznam):
    """Kody predmetov v zozname `base:` / bloku specializacie, aj z volieb."""
    for polozka in zoznam or []:
        if polozka == SKIPBASE:  # znacka specializacie, nie predmet
            continue
        druh, nazov, udaje = rozober(polozka)
        if druh == "predmet":
            yield str(nazov)
        elif druh == "volba":
            yield from kody_predmetov(udaje.get("list"))


def obdobia_zo_sablony(path: Path = SABLONA_XML_PATH) -> str:
    """Obdobia, za ktore sa xml generuje (`<!ENTITY obdobi "...">` v sablone pre prezentator)."""
    try:
        zhoda = re.search(r'<!ENTITY\s+obdobi\s+"([^"]*)"', path.read_text(encoding="utf-8"))
    except OSError:
        zhoda = None
    return zhoda.group(1) if zhoda else "zo sablony na generovanie xml"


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


def nevypisuje_sa(udaje: dict, obdobia: list[str]) -> bool:
    """Nie je predmet vypisany tak, ako by mal podla pravidelnosti?

    `semester` v xml je najnovsie obdobie z `obdobia`, v ktorom bol predmet vypisany. Ked je
    obdobi menej, ako pravidelnost vyzaduje (2 obdobia a `jednou za dva roky`), staci ktorekolvek.
    """
    if udaje.get("vypsan", "Ano") != "Ano":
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
        return Zistenie(f"{kod}: slovnik '{slovnik_name}' v xml neexistuje", "slovnik")
    udaje = slovniky[slovnik_name].get(cislo)
    if udaje is None:
        return Zistenie(f"{kod}: predmet nie je na fakulte '{slovnik_name}' alebo neexistuje", "neexistuje")
    obdobia = zoznam_obdobi()
    if nevypisuje_sa(udaje, obdobia):
        if udaje.get("vypsan", "Ano") != "Ano":
            return Zistenie(f'{kod}: predmet sa v obdobiach "{obdobia_zo_sablony()}" nevypisuje', "nevypisuje")
        pravidelnost = udaje.get("pravidelnost") or "bez pravidelnosti (berie sa jednou ročně)"
        return Zistenie(f"{kod}: predmet je {pravidelnost}, mal by byť vypísaný v "
                        f"{' alebo '.join(ocakavane_obdobia(udaje, obdobia))}, "
                        f"ale naposledy bol vypísaný v {udaje['semester']}", "nevypisuje")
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
        for kod in kody_predmetov(yaml_dict.get(blok)):
            chyba = chyba_kodu(kod, slovniky)
            if chyba:
                chyby.append(Zistenie(f"{blok}/{chyba}", chyba.druh))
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
    return (f"sem {', '.join(map(str, zle))} nesedí: predmet je {udaje.get('pravidelnost') or 'jednou ročně (neuvedené)'} "
            f"v období {obdobie} ({'nepárne' if obdobie == 'podzim' else 'párne'} semestre)")


def kontrola_semestrov(yaml_dict: dict, slovniky: dict) -> list[str]:
    """Sedi `sem` kazdeho predmetu (v bloku aj vo volbach) s jeho pravidelnostou?"""
    chyby = []

    def prejdi(blok, zoznam):
        for polozka in zoznam or []:
            druh, nazov, udaje = rozober(polozka)
            if druh == "predmet" and udaje.get("sem") is not None:
                problem = semester_nesedi(str(nazov), udaje["sem"], slovniky)
                if problem:
                    chyby.append(Zistenie(f"{blok}/{nazov}: {problem}", "semester"))
            elif druh == "volba":
                prejdi(blok, udaje.get("list"))

    for blok in ["base"] + list(yaml_dict.get("spec") or {}):
        prejdi(blok, yaml_dict.get(blok))
    return chyby


# --- hodnoty, ktore editor berie ako volny text ---

def chyba_sem(sem, yaml_dict: dict) -> str | None:
    """Text chyby, ked `sem` nie je platny zapis (CLAUDE.md, mini-jazyk `sem:`), inak None.

    Generator pri chybe bud spadne (`sem: 7` v bc, `"5,6/14"`), alebo cast zapisu ticho
    zahodi (predpona neznamej specializacie, kredity navyse) - preto sa to kontroluje tu.
    """
    if isinstance(sem, bool) or not isinstance(sem, (int, str)):
        return f"sem {sem!r}: ma byt cislo alebo text"
    semestre = {str(i) for i in range(1, 7 if yaml_dict.get("type") == "bc" else 5)}
    text = str(sem)
    if ":" in text:
        casti = [kus.split(":") for kus in text.split(" ")]
        if any(len(cast) != 2 for cast in casti):
            return f"sem {text!r}: zapis pre specializacie je `nazov:semester` oddelene jednou medzerou"
        nazvy = {"base", *(yaml_dict.get("spec") or {})}
        nezname = [nazov for nazov, _ in casti if nazov not in nazvy]
        if nezname:
            return f"sem {text!r}: specializacia {', '.join(nezname)} neexistuje"
    else:
        casti = [(None, text)]
    for _, cast in casti:
        sem_cast, lomka, kredity = cast.partition("/")
        zle = [s for s in sem_cast.split(",") if s not in semestre]
        if zle:
            return f"sem {text!r}: semester {', '.join(map(repr, zle))} nie je v plane (platne su {min(semestre)}-{max(semestre)})"
        if lomka:
            kredity = kredity.split(",")
            if not all(k.isdigit() for k in kredity):
                return f"sem {text!r}: kredity za `/` musia byt cele cisla"
            if len(kredity) != len(sem_cast.split(",")):
                return f"sem {text!r}: pocet kreditov za `/` nesedi s poctom semestrov"
    return None


def kontrola_hodnot(yaml_dict: dict) -> list[str]:
    """`sem`, `type` volby, `credits`, `p` a kody predmetov maju tvar, ktory generator pozna."""
    chyby = []
    if yaml_dict.get("type") not in ("bc", "nmgr"):
        chyby.append(Zistenie(f"type programu {yaml_dict.get('type')!r}: ma byt bc alebo nmgr", "type_programu"))

    def skontroluj(cesta, udaje):
        if "sem" in udaje:
            problem = chyba_sem(udaje["sem"], yaml_dict)
            if problem:
                chyby.append(Zistenie(f"{cesta}: {problem}", "sem"))
        if "credits" in udaje and (isinstance(udaje["credits"], bool) or not isinstance(udaje["credits"], int)):
            chyby.append(Zistenie(f"{cesta}: credits {udaje['credits']!r} ma byt cele cislo", "credits"))

    def prejdi(cesta, zoznam):
        for polozka in zoznam or []:
            if polozka == SKIPBASE:
                continue
            druh, nazov, udaje = rozober(polozka)
            if druh == "predmet":
                # medzery su povolene: zoznam volby moze mat aj slovny popis (`free` v nmgr_ucit)
                if not isinstance(nazov, str) or not nazov.strip():
                    chyby.append(Zistenie(f"{cesta}: kod predmetu {nazov!r} ma byt neprazdny text", "kod"))
                if "p" in udaje and udaje["p"] not in ("Z", "P"):
                    chyby.append(Zistenie(f"{cesta}/{nazov}: p {udaje['p']!r} ma byt Z alebo P", "p"))
                skontroluj(f"{cesta}/{nazov}", udaje)
            elif druh == "text":
                skontroluj(f"{cesta}/text", udaje)
            elif druh == "volba":
                typ = udaje.get("type")
                if typ is not None and not re.fullmatch(r"\d+:\d+", str(typ)):
                    chyby.append(Zistenie(f"{cesta}/{nazov}: type {typ!r} ma byt `pocet:kredity` (napr. 1:0)",
                                          "type_volby"))
                skontroluj(f"{cesta}/{nazov}", udaje)
                prejdi(f"{cesta}/{nazov}", udaje.get("list"))

    for blok in ["base"] + list(yaml_dict.get("spec") or {}):
        prejdi(blok, yaml_dict.get(blok))
    return chyby


# --- cely subor (to, co sa kontroluje pri ulozeni) ---

def kontrola_struktury(text: str) -> list[str]:
    """Struktura programu v texte YAMLu: platny YAML, da sa z neho generovat katalog, volby sedia."""
    chyby = kontrola_yaml_text(text)
    if chyby:
        return chyby
    generovanie = kontrola_generovania(text)
    obsah = yaml.safe_load(text)
    try:
        chyby = kontrola_volieb(obsah) + kontrola_specializacii(obsah) + kontrola_hodnot(obsah)
    except Exception as chyba:  # program je tak pokazeny, ze ho kontroly nevedia prejst
        return generovanie or [Zistenie(f"kontrola struktury zlyhala: {type(chyba).__name__}: {chyba}", "generovanie")]
    # generator pada aj na chybach, ktore kontroly popisu presnejsie (`sem: 7` -> KeyError: '7')
    return chyby or generovanie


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
        for polozka in yaml_dict.get(blok) or []:
            if polozka == SKIPBASE:
                continue
            druh, nazov, udaje = rozober(polozka)
            if not udaje.get("nobase") or udaje.get("sem") not in (None, ""):
                continue
            if druh == "volba" and nazov in odkazy:
                continue
            popis = f"text '{str(udaje.get('textCZ') or '')[:40]}'" if druh == "text" else nazov
            dosledok = ("v katalogu bude len v `choices`, nic ju nepouzije" if druh == "volba"
                        else "v katalogu nebude nikde")
            chyby.append(Zistenie(f"{blok}/{popis}: je len do rozvrhu, ale nema rozvrh (sem) - {dosledok}", "rozvrh"))
    return chyby


def kontrola_obsahu(yaml_dict: dict, slovniky: dict) -> list[str]:
    """Obsah programu: existencia predmetov a semestre voci xml, rozvrh poloziek len do rozvrhu."""
    return (kontrola_predmetov(yaml_dict, slovniky) + kontrola_semestrov(yaml_dict, slovniky)
            + kontrola_rozvrhu(yaml_dict))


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
            for kluc, popis, druh_zistenia, navrh in (("credits", "kredity", "ine_kredity", doporucene[0]),
                                                      ("completion", "ukončenie", "ine_ukoncenie", doporucene[1])):
                zadane = udaje.get(kluc)
                # predmet, ktory v xml nie je, nema doporucenu hodnotu - to hlasi kontrola_predmetov
                if zadane in (None, "") or not navrh or str(zadane).strip() == navrh:
                    continue
                upozornenia.append(Zistenie(f"{blok}/{nazov}: {popis} {zadane} (doporučené {navrh})", druh_zistenia))

    for blok in ["base"] + list(yaml_dict.get("spec") or {}):
        prejdi(blok, yaml_dict.get(blok))
    return upozornenia
