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

ROOT = Path(__file__).resolve().parent.parent
XML_PATH = ROOT / "subjects" / "prezentator.xml"
SABLONA_XML_PATH = ROOT / "subjects" / "sablona_na_vygenerovani_predmetu.txt"
YAML_DIR = ROOT / "yamls"
SABLONY_DIR = ROOT / "sablony_yaml"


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
    # `doporucene_konceni` / `doporucene_kr` sa v exporte vypisuju bez uvodzoviek (`k`, `SZk`, `-`, `3`)
    text = re.sub(r'^(\s*"doporucene_(?:konceni|kr)":)[ \t]*(,|$)', r"\1 null\2", text, flags=re.MULTILINE)  # prazdna hodnota
    text = re.sub(r'^(\s*"doporucene_(?:konceni|kr)":\s*)([^",\s][^,\n]*?)(\s*,?\s*)$',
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
        return [str(e)]
    if not isinstance(obsah, dict):
        return ["YAML nie je mapa (jeden program)"]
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

    chyby += [f"volba '{n}' je v programe viackrat s roznym obsahom"
              for n, o in obsahy.items() if any(x != o[0] for x in o)]
    chyby += [f"odkaz na neexistujucu volbu '{o}'" for o in odkazy if o not in obsahy]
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
                chyby.append(f"{kluc}: specializacia '{nazov}' nema popis v spec")
    for nazov, popis in spec.items():
        for podriadena in (popis or {}).get("focs") or []:
            if podriadena not in spec:
                chyby.append(f"spec/{nazov}/focs: specializacia '{podriadena}' nema popis v spec")

    def kruh(nazov, cesta):
        for podriadena in ((spec.get(nazov) or {}).get("focs") or []):
            if podriadena in cesta:
                return cesta + [podriadena]
            najdeny = kruh(podriadena, cesta + [podriadena])
            if najdeny:
                return najdeny
        return None

    kruhy = {tuple(sorted(set(k))): k for k in (kruh(n, [n]) for n in spec) if k}
    chyby += [f"focs tvoria kruh: {' -> '.join(k)}" for k in kruhy.values()]
    return chyby


def kontrola_generovania(text: str) -> list[str]:
    """Da sa z textu YAMLu vygenerovat katalog? (to, co robi tlacidlo CONVERT)"""
    with tempfile.TemporaryDirectory() as adresar:
        vstup, vystup = Path(adresar) / "program.yaml", Path(adresar) / "program.json"
        vstup.write_text(text, encoding="utf-8")
        try:
            yaml_to_json(vstup, vystup)
        except Exception as chyba:
            return [f"generovanie katalogu zlyhalo: {type(chyba).__name__}: {chyba}"]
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


def chyba_kodu(kod: str, slovniky: dict) -> str | None:
    """None, ked je predmet v slovniku, inak text chyby."""
    if "*" in kod:  # zastupny kod (`*:CORE*`, `FSpS:p9*`) - nie je to konkretny predmet
        return None
    prefix, _, cislo = kod.rpartition(":")
    slovnik_name = (prefix or "fi").lower()  # bez predpony sa hlada vo fi
    if slovnik_name not in slovniky:
        return f"{kod}: slovnik '{slovnik_name}' v xml neexistuje"
    if cislo not in slovniky[slovnik_name]:
        # xml obsahuje len predmety vypisane v obdobiach zo sablony - nevieme, ktora z moznosti plati
        return (f"{kod}: neexistuje || nie je na fakulte '{slovnik_name}' "
                f'|| nevypisuje sa v obdobiach "{obdobia_zo_sablony()}"')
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
                chyby.append(f"{blok}/{chyba}")
    return chyby


# --- semestre ---

# pravidelnost, pri ktorej sa predmet vypisuje v jednom semestri roka: nepárny semester = podzim, pary = jaro
JEDNOU_ROCNE = {"jednou ročně", "jednou za dva roky", "jednou za tři roky"}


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
    if not udaje or udaje.get("pravidelnost") not in JEDNOU_ROCNE:
        return None
    obdobie = udaje.get("semester")
    if obdobie not in ("podzim", "jaro"):
        return None
    zle = [c for c in semestre_z_textu(sem) if (c % 2 == 1) != (obdobie == "podzim")]
    if not zle:
        return None
    return (f"sem {', '.join(map(str, zle))} nesedí: predmet je {udaje['pravidelnost']} "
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
                    chyby.append(f"{blok}/{nazov}: {problem}")
            elif druh == "volba":
                prejdi(blok, udaje.get("list"))

    for blok in ["base"] + list(yaml_dict.get("spec") or {}):
        prejdi(blok, yaml_dict.get(blok))
    return chyby


# --- cely subor (to, co sa kontroluje pri ulozeni) ---

def kontrola_struktury(text: str) -> list[str]:
    """Struktura programu v texte YAMLu: platny YAML, da sa z neho generovat katalog, volby sedia."""
    chyby = kontrola_yaml_text(text) + kontrola_generovania(text)
    if not chyby:
        obsah = yaml.safe_load(text)
        chyby = kontrola_volieb(obsah) + kontrola_specializacii(obsah)
    return chyby


def kontrola_obsahu(yaml_dict: dict, slovniky: dict) -> list[str]:
    """Obsah programu voci xml: existencia predmetov a semestre."""
    return kontrola_predmetov(yaml_dict, slovniky) + kontrola_semestrov(yaml_dict, slovniky)
