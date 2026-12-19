"""Logika uprav predmetov v bloku (bez streamlitu, aby sa dala testovat).

Blok je zoznam `base:` / bloku specializacie. Upravuju sa len predmety, ktore su
priamo v zozname - volby, texty, odkazy a SKIPBASE zostavaju, kde su.
"""
import copy
import re

from .yaml_to_json import rozober, SKIPBASE, UDAJE_VOLBY

# stlpce tabulky; vsetko okrem `kod` su kluce udajov predmetu v YAMLe
STLPCE = ["kod", "p", "sem", "credits", "completion", "nobase", "only_warning"]
UDAJE = STLPCE[1:]
# zaskrtavacie stlpce: v YAMLe `kluc: true`, alebo kluc vobec nie je
ZASKRTAVACIE = {"nobase", "only_warning"}
# kluce, ktore su v YAMLe cele cislo (ostatne, napr. `sem`, ostavaju retazce)
CELE_CISLA = {"credits"}

# predpona v kode predmetu v YAMLe pre kluc slovnika v xml (kluce su malymi pismenami)
PREDPONY = {"přf": "PřF", "prf": "PrF", "fsps": "FSpS", "fss": "FSS", "ff": "FF",
            "esf": "ESF", "faf": "FaF", "pdf": "PdF", "lf": "LF", "cst": "CST"}


def _prazdne(hodnota) -> bool:
    # NaN z pandas nie je rovny sam sebe
    return hodnota is None or hodnota != hodnota or hodnota == ""


def predmety_bloku(zoznam) -> list[tuple[int, object]]:
    """(pozicia, polozka) pre kazdy predmet priamo v zozname."""
    return [(i, p) for i, p in enumerate(zoznam or [])
            if p != SKIPBASE and rozober(p)[0] == "predmet"]


def do_riadku(polozka) -> dict:
    _, kod, udaje = rozober(polozka)
    riadok = {"kod": str(kod)}
    for kluc in UDAJE:
        hodnota = udaje.get(kluc)
        riadok[kluc] = bool(hodnota) if kluc in ZASKRTAVACIE else (None if hodnota is None else str(hodnota))
    return riadok


def nastav_udaje(udaje: dict, povodne: dict, hodnoty: dict) -> None:
    """Zapise upravene hodnoty do `udaje`; prazdne kluce odstrani.

    Ked sa hodnota textovo rovna povodnej, ostane povodna (`sem: 3` nezmeni typ).
    """
    for kluc, hodnota in hodnoty.items():
        if kluc in ZASKRTAVACIE:
            if hodnota:
                udaje[kluc] = True
            else:
                udaje.pop(kluc, None)
        elif _prazdne(hodnota):
            if not (kluc in povodne and _prazdne(povodne[kluc])):  # `refnEN: ""` v YAMLe ostane
                udaje.pop(kluc, None)
        elif kluc in povodne and str(povodne[kluc]) == str(hodnota):
            udaje[kluc] = povodne[kluc]
        elif kluc in CELE_CISLA and str(hodnota).strip().isdigit():
            udaje[kluc] = int(hodnota)
        else:
            udaje[kluc] = str(hodnota).strip()


def z_riadku(riadok: dict, povodna=None):
    """Riadok tabulky -> polozka zoznamu, alebo None, ked je prazdny.

    Z povodnej polozky sa prenesu kluce, ktore tabulka nema (poznamky autora
    ako `todo-profile`) a povodny typ hodnoty (`sem: 3` ostane cislom).
    """
    if _prazdne(riadok.get("kod")):
        return None
    kod = str(riadok["kod"]).strip()

    povodne = {}
    if povodna is not None:
        _, _, povodne = rozober(povodna)
    udaje = dict(povodne)

    nastav_udaje(udaje, povodne, {kluc: riadok.get(kluc) for kluc in UDAJE})

    if udaje:
        return {kod: udaje}
    # `PA221:` bez udajov (hodnota None) ostane v povodnom zapise, nech sa YAML zbytocne nemeni
    if isinstance(povodna, dict) and list(povodna) == [kod] and povodna[kod] is None:
        return povodna
    return kod


def zloz_blok(zoznam, nove: list[tuple[int | None, dict]]) -> list:
    """Zoznam bloku s predmetmi nahradenymi tabulkou.

    `nove` su (poradie povodneho predmetu medzi predmetmi bloku | None, riadok).
    Kazdy predmet ostava na svojom mieste (aj voci volbam a textom), zmazany
    zmizne bez posunu ostatnych; predmety navyse sa vlozia za posledny predmet.
    """
    zoznam = list(zoznam or [])
    sloty = {i: poradie for poradie, (i, _) in enumerate(predmety_bloku(zoznam))}
    povodne = [zoznam[i] for i in sloty]

    na_mieste, pridane = {}, []
    for poradie, riadok in nove:
        povodna = povodne[poradie] if poradie is not None and 0 <= poradie < len(povodne) else None
        polozka = z_riadku(riadok, povodna)
        if polozka is None:
            continue
        if povodna is None:
            pridane.append(polozka)
        else:
            na_mieste[poradie] = polozka

    vysledok = []
    posledny_slot = max(sloty, default=None)
    for i, polozka in enumerate(zoznam):
        if i not in sloty:
            vysledok.append(polozka)
        elif sloty[i] in na_mieste:
            vysledok.append(na_mieste[sloty[i]])
        if i == posledny_slot:
            vysledok.extend(pridane)
    if posledny_slot is None:
        vysledok.extend(pridane)
    return vysledok


def presun(zoznam, ciele: dict[int, int]) -> list:
    """Zoznam s polozkami presunutymi na nove pozicie (`{pozicia: nova pozicia}`, od 0).

    Presunuta polozka skonci presne na novej pozicii, ostatne si zachovaju vzajomne poradie.
    """
    zoznam = list(zoznam or [])
    ciele = {i: min(max(int(c), 0), len(zoznam) - 1) for i, c in ciele.items() if 0 <= i < len(zoznam)}

    def kluc(i):
        if i not in ciele:
            return i, 1, i
        # posun dole: za polozku, ktora uz na cielovej pozicii je; posun hore: pred nu
        return ciele[i], 0 if ciele[i] < i else 2, i
    return [zoznam[i] for i in sorted(range(len(zoznam)), key=kluc)]


def pridaj_predmet(zoznam, kod: str) -> list:
    """Zoznam bloku s dalsim predmetom (bez udajov) za poslednym predmetom."""
    zoznam = copy.deepcopy(list(zoznam or []))
    riadky = [(i, do_riadku(p)) for i, (_, p) in enumerate(predmety_bloku(zoznam))]
    return zloz_blok(zoznam, riadky + [(None, {"kod": kod})])


def moznosti_predmetov(slovniky: dict, kreditov: str = "kr.") -> dict[str, str]:
    """{kod tak, ako sa pise v YAMLe: popis pre vyber} zo vsetkych slovnikov xml; `kreditov` je skratka za poctom."""
    moznosti = {}
    for slovnik, predmety in slovniky.items():
        predpona = "" if slovnik == "fi" else PREDPONY.get(slovnik, slovnik) + ":"
        for kod, udaje in predmety.items():
            kr = udaje.get("kr")
            moznosti[predpona + kod] = f"{predpona}{kod} — {udaje.get('nazev', '')}" + (f" ({kr} {kreditov})" if kr else "")
    return moznosti


def udaje_xml(kod: str, slovniky: dict) -> dict:
    """Zaznam predmetu v xml (nemenit, je spolocny pre vsetkych); prazdny, ked tam predmet nie je."""
    prefix, _, cislo = str(kod).strip().rpartition(":")
    return (slovniky.get((prefix or "fi").lower()) or {}).get(cislo) or {}


def z_xml(kod: str, slovniky: dict) -> tuple[str, str, str]:
    """(doporucene kredity, doporucene ukoncenie, pravidelnost) predmetu z xml; prazdne retazce, ked ich nie je."""
    udaje = udaje_xml(kod, slovniky)
    kr, ukoncenie, pravidelnost = (("" if udaje.get(k) in (None, "") else str(udaje[k]))
                                   for k in ("doporucene_kr", "doporucene_konceni", "pravidelnost"))
    if re.fullmatch(r"\d+(\s*\+\s*\d+)+", kr):
        kr = str(sum(int(c) for c in kr.split("+")))  # `3+2` -> 5
    semester = str(udaje.get("semester") or "")
    if pravidelnost and semester and pravidelnost != "každý semestr":
        pravidelnost += f" ({semester})"  # predmet sa nevypisuje kazdy semester - povedz, ktory
    elif not pravidelnost:
        pravidelnost = semester  # pravidelnost v xml chyba - aspon semester, ked ho pozname
    return kr, ukoncenie, pravidelnost


# --- volby, texty a odkazy (polozky bloku, ktore nie su predmety) ---

def nepredmety(zoznam) -> list[tuple[int, object]]:
    """(pozicia, polozka) pre volby, texty, odkazy a SKIPBASE priamo v zozname."""
    return [(i, p) for i, p in enumerate(zoznam or [])
            if p == SKIPBASE or rozober(p)[0] != "predmet"]


def nazvy_volieb(yaml_dict: dict) -> set[str]:
    """Nazvy vsetkych volieb programu (v `base:` aj v blokoch specializacii)."""
    nazvy = set()
    for blok in ["base"] + list(yaml_dict.get("spec") or {}):
        for _, polozka in nepredmety(yaml_dict.get(blok)):
            if polozka != SKIPBASE and rozober(polozka)[0] == "volba":
                nazvy.add(rozober(polozka)[1])
    return nazvy


def volba_do_polozky(nazov: str, povodne: dict, hodnoty: dict, zoznam) -> dict:
    """Polozka volby: povodne udaje, prepisane `hodnoty` a `list: zoznam`."""
    udaje = dict(povodne)
    nastav_udaje(udaje, povodne, hodnoty)
    if zoznam or "list" in povodne:  # volba bez `list` ho nedostane, ked sa nic nepridalo
        udaje["list"] = zoznam
    return {nazov: udaje}


def text_do_polozky(povodna: dict, cz, en) -> dict:
    """Textova poznamka s prepisanym `textCZ` / `textEN` (ostatne kluce zostavaju)."""
    polozka = dict(povodna)
    polozka["textCZ"], polozka["textEN"] = cz, en
    return polozka


def nova_volba(existujuce: set[str]) -> dict:
    nazov, cislo = "nova_volba", 1
    while nazov in existujuce:
        cislo += 1
        nazov = f"nova_volba{cislo}"
    return {nazov: {"type": "0:3", "list": []}}


def nova_polozka(druh: str, existujuce: set[str]):
    return {"volba": lambda: nova_volba(existujuce),
            "text": lambda: {"textCZ": "", "textEN": ""},
            "odkaz": lambda: {"choice": ""}}[druh]()


# --- rovnomenne volby (`hwprog` v nmgr_pskb je v blokoch `sec` aj `net`) ---

def _obsah_volby(udaje: dict) -> dict:
    """Cast volby, ktora ide do katalogu - ta musi byt pri rovnomennych volbach rovnaka (`sem` nie)."""
    return {k: copy.deepcopy(udaje[k]) for k in UDAJE_VOLBY if k in udaje}


def _volby_v_blokoch(yaml_dict: dict) -> dict[str, list[tuple[str, int]]]:
    """{nazov volby: [(blok, pozicia)]} pre volby priamo v blokoch."""
    vyskyty = {}
    for blok in ["base"] + list(yaml_dict.get("spec") or {}):
        for pozicia, polozka in nepredmety(yaml_dict.get(blok)):
            if polozka != SKIPBASE and rozober(polozka)[0] == "volba":
                vyskyty.setdefault(rozober(polozka)[1], []).append((blok, pozicia))
    return vyskyty


def bloky_s_volbou(yaml_dict: dict, nazov: str) -> list[str]:
    return [blok for blok, _ in _volby_v_blokoch(yaml_dict).get(nazov, [])]


def obsahy_volieb(yaml_dict: dict) -> dict:
    """{nazov: obsah} rovnomennych volieb - porovnava sa s nim, ktora kopia sa zmenila."""
    return {nazov: _obsah_volby(rozober(yaml_dict[b][i])[2])
            for nazov, vyskyty in _volby_v_blokoch(yaml_dict).items() if len(vyskyty) > 1
            for b, i in vyskyty[:1]}


def zjednot_volby(yaml_dict: dict, predtym: dict) -> set[str]:
    """Zmenu obsahu jednej kopie rovnomennej volby prenesie do ostatnych kopii.

    `predtym` je {nazov: obsah} z posledneho zjednotenia (aktualizuje sa). Vrati bloky,
    v ktorych sa kopia prepisala. Ked sa zmenilo viac kopii roznymi sposobmi, nerobi
    nic - to nahlasi kontrola_volieb.
    """
    prepisane = set()
    for nazov, vyskyty in _volby_v_blokoch(yaml_dict).items():
        if len(vyskyty) < 2:
            continue
        obsahy = [_obsah_volby(rozober(yaml_dict[b][i])[2]) for b, i in vyskyty]
        nove = [o for o in obsahy if o != predtym.get(nazov)]
        if nove and all(o == nove[0] for o in nove):
            for (blok, pozicia), obsah in zip(vyskyty, obsahy):
                if obsah != nove[0]:
                    udaje = rozober(yaml_dict[blok][pozicia])[2]
                    # poradie klucov kopie ostane, nech sa v subore zbytocne nepresuvaju
                    nove_udaje = {k: (copy.deepcopy(nove[0][k]) if k in UDAJE_VOLBY else v)
                                  for k, v in udaje.items() if k not in UDAJE_VOLBY or k in nove[0]}
                    nove_udaje.update({k: copy.deepcopy(v) for k, v in nove[0].items() if k not in nove_udaje})
                    yaml_dict[blok][pozicia] = {nazov: nove_udaje}
                    prepisane.add(blok)
            predtym[nazov] = copy.deepcopy(nove[0])
    return prepisane
