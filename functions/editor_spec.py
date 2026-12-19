"""Logika uprav specializacii (bez streamlitu, aby sa dala testovat).

Specializacia je kluc v `spec:` (popisy), rovnomenny blok predmetov na najvyssej urovni,
polozka v zozname `focs` / `variants` / `specializations` alebo vo `focs:` inej
specializacie a predpona v zapisoch `sem: "dev:2 ops:1"`. Premenovanie a zmazanie
musia zmenit vsetky tieto miesta naraz.
"""
import re

from .jazyk import sprava

# kluce so zoznamom specializacii - tri nazvy pre to iste (poradie ako v generatore)
KLUCE_SPECIALIZACII = ["focs", "variants", "specializations"]
# popis specializacie v `spec:` (poradie ako v existujucich YAMLoch)
POPIS = ["nameCZ", "nameEN", "planId", "descCZ", "recoCZ", "descEN", "recoEN"]
# nazvy, ktore nemozu byt specializaciou (kluce programu)
REZERVOVANE = {"base", "spec", "single", *KLUCE_SPECIALIZACII}


def kluc_specializacii(yaml_dict) -> str | None:
    """Pod ktorym z troch nazvov (`focs` / `variants` / `specializations`) je zoznam."""
    return next((kluc for kluc in KLUCE_SPECIALIZACII if kluc in yaml_dict), None)


def chyba_nazvu(nazov: str, yaml_dict: dict) -> str | None:
    """Text chyby, ked `nazov` nemoze byt novym nazvom specializacie, inak None."""
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]*", nazov):
        return sprava("názov môže mať len písmená bez diakritiky, číslice, `_` a `-` a začínať písmenom")
    if nazov in REZERVOVANE:
        return sprava("`{nazov}` je vyhradený kľúč programu", nazov=nazov)
    if nazov in yaml_dict or nazov in (yaml_dict.get("spec") or {}):
        return sprava("`{nazov}` už v programe existuje", nazov=nazov)
    return None


def _premenuj_kluc(slovnik: dict, stare, nove) -> dict:
    """Ten isty slovnik s kľúčom `stare` premenovanym na `nove` na tom istom mieste."""
    return {(nove if k == stare else k): v for k, v in slovnik.items()}


def _premenuj_v_sem(sem: str, stare: str, nove: str) -> str:
    """`"dev:2 ops:1"` -> `"novy:2 ops:1"`; ostatne zapisy `sem` sa nemenia."""
    return " ".join(nove + kus[len(stare):] if kus.split(":", 1)[0] == stare and ":" in kus else kus
                    for kus in sem.split(" "))


def _prejdi_sem(hodnota, uprava):
    """Na kazdy textovy `sem` v strome poloziek zavola `uprava(sem) -> novy sem`."""
    if isinstance(hodnota, list):
        for prvok in hodnota:
            _prejdi_sem(prvok, uprava)
    elif isinstance(hodnota, dict):
        for kluc, v in hodnota.items():
            if kluc == "sem" and isinstance(v, str):
                hodnota[kluc] = uprava(v)
            else:
                _prejdi_sem(v, uprava)


def bloky(yaml_dict) -> list[str]:
    """Bloky s polozkami: `base` a bloky podla `spec:`."""
    return ["base"] + list(yaml_dict.get("spec") or {})


def _uprav_only_warning(yaml_dict: dict, uprava) -> None:
    """Studia v `only_warning:` hlavicky (`kredity_planu:uni+fundmat`): `uprava(bloky) -> nove bloky | None`
    (None = polozku zmazat); zoznam sa prepise, len ked sa zmenil, prazdny sa zmaze."""
    zoznam = yaml_dict.get("only_warning")
    if not isinstance(zoznam, list):
        return
    novy = []
    for polozka in zoznam:
        druh, dvojbodka, studium = polozka.partition(":") if isinstance(polozka, str) else (polozka, "", "")
        if dvojbodka:
            bloky = uprava(studium.split("+"))
            if bloky is None:
                continue
            polozka = f"{druh}:{'+'.join(bloky)}"
        novy.append(polozka)
    if novy == zoznam:
        return
    if novy:
        yaml_dict["only_warning"] = novy
    else:
        del yaml_dict["only_warning"]


def premenuj(yaml_dict: dict, stare: str, nove: str) -> dict:
    """Program so specializaciou `stare` premenovanou na `nove` vsade, kde sa pouziva.

    Vracia novy slovnik (poradie klucov ostava), vnutorne zoznamy upravuje na mieste.
    """
    for blok in bloky(yaml_dict):
        _prejdi_sem(yaml_dict.get(blok), lambda sem: _premenuj_v_sem(sem, stare, nove))
    kluc = kluc_specializacii(yaml_dict)
    if kluc:
        yaml_dict[kluc] = [nove if n == stare else n for n in yaml_dict[kluc] or []]
    for popis in (yaml_dict.get("spec") or {}).values():
        if popis and popis.get("focs"):
            popis["focs"] = [nove if n == stare else n for n in popis["focs"]]
    _uprav_only_warning(yaml_dict, lambda bloky: [nove if b == stare else b for b in bloky])
    yaml_dict = _premenuj_kluc(yaml_dict, stare, nove)
    yaml_dict["spec"] = _premenuj_kluc(yaml_dict["spec"], stare, nove)
    return yaml_dict


def _bez_spec_v_sem(hodnota, nazov):
    """Z `sem: "dam:4 faps:4"` odstrani casti zmazanej specializacie; prazdny `sem` zmaze."""
    if isinstance(hodnota, list):
        for prvok in hodnota:
            _bez_spec_v_sem(prvok, nazov)
    elif isinstance(hodnota, dict):
        sem = hodnota.get("sem")
        if isinstance(sem, str) and ":" in sem:
            zvysok = [kus for kus in sem.split(" ") if kus.split(":", 1)[0] != nazov]
            if len(zvysok) != len(sem.split(" ")):
                if zvysok:
                    hodnota["sem"] = " ".join(zvysok)
                else:
                    del hodnota["sem"]
        for kluc, v in hodnota.items():
            if kluc != "sem":
                _bez_spec_v_sem(v, nazov)


def zmaz(yaml_dict: dict, nazov: str) -> None:
    """Zmaze specializaciu: popis v `spec:`, blok predmetov, vyskyty v zoznamoch, v `sem` a studia s nou
    v `only_warning:` hlavicky."""
    _uprav_only_warning(yaml_dict, lambda bloky: None if nazov in bloky else bloky)
    for blok in bloky(yaml_dict):
        if blok != nazov:
            _bez_spec_v_sem(yaml_dict.get(blok), nazov)
    yaml_dict.pop(nazov, None)
    (yaml_dict.get("spec") or {}).pop(nazov, None)
    kluc = kluc_specializacii(yaml_dict)
    if kluc and nazov in (yaml_dict[kluc] or []):
        yaml_dict[kluc] = [n for n in yaml_dict[kluc] if n != nazov]
    for popis in (yaml_dict.get("spec") or {}).values():
        if popis and nazov in (popis.get("focs") or []):
            popis["focs"] = [n for n in popis["focs"] if n != nazov]
            if not popis["focs"]:
                del popis["focs"]  # `focs: []` by v subore pribudol, hoci tam predtym nebol


def pridaj(yaml_dict: dict, nazov: str, rodic: str | None = None, novy_kluc: str = "specializations") -> dict:
    """Prida prazdnu specializaciu do zoznamu programu, alebo do `focs:` specializacie `rodic`.

    Ked program zoznam nema (`single`), zalozi ho pod klucom `novy_kluc` - aby `single`
    neprisla o plan, dostane sa do neho tiez. Vracia novy slovnik (novy kluc zoznamu
    sa vlozi pred `base:`, ako v existujucich YAMLoch).
    """
    yaml_dict.setdefault("spec", {})[nazov] = {kluc: "" for kluc in POPIS}
    if rodic:
        popis = yaml_dict["spec"][rodic]
        popis["focs"] = list(popis.get("focs") or []) + [nazov]
        return yaml_dict
    kluc = kluc_specializacii(yaml_dict)
    if kluc:
        yaml_dict[kluc] = list(yaml_dict[kluc] or []) + [nazov]
        return yaml_dict
    zoznam = (["single"] if "single" in yaml_dict["spec"] else []) + [nazov]
    novy = {}
    for k, v in yaml_dict.items():
        if k == "base":
            novy[novy_kluc] = zoznam
        novy[k] = v
    novy.setdefault(novy_kluc, zoznam)
    return novy


def nastav_v_zozname(yaml_dict: dict, nazov: str, v_zozname: bool) -> None:
    """Prida specializaciu na koniec zoznamu programu, alebo ju z neho odoberie."""
    kluc = kluc_specializacii(yaml_dict)
    if not kluc:
        return
    zoznam = list(yaml_dict[kluc] or [])
    if v_zozname and nazov not in zoznam:
        yaml_dict[kluc] = zoznam + [nazov]
    elif not v_zozname and nazov in zoznam:
        yaml_dict[kluc] = [n for n in zoznam if n != nazov]


def nastav_focs(popis: dict, focs: list[str]) -> None:
    """`focs:` specializacie; prazdny zoznam kluc odstrani (ak ho specializacia nemala)."""
    if focs:
        if focs != popis.get("focs"):
            popis["focs"] = list(focs)
    elif "focs" in popis and popis["focs"]:
        del popis["focs"]


def nastav_text(popis: dict, kluc: str, text: str) -> None:
    """Textovy udaj popisu; nezmeneny text necha v povodnom tvare (`''` aj `None`)."""
    povodny = popis.get(kluc)
    if text == ("" if povodny is None else str(povodny)):
        return
    popis[kluc] = text


def zloz_premenovania(premenovania: dict, stare: str, nove: str, povodne_nazvy) -> None:
    """Zapise premenovanie do {povodny nazov v subore: aktualny nazov}."""
    for povodny, aktualny in premenovania.items():
        if aktualny == stare:
            premenovania[povodny] = nove
            return
    if stare in povodne_nazvy and stare not in premenovania:  # povodna, este nepremenovana
        premenovania[stare] = nove


def zabudni_premenovanie(premenovania: dict, nazov: str) -> None:
    """Zmazana specializacia sa uz nepremenovava (jej povodny blok sa zo suboru zmaze)."""
    for povodny in [p for p, a in premenovania.items() if a == nazov]:
        del premenovania[povodny]
