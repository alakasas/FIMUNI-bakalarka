"""Hromadne `only_warning`: oznacenie poloziek, ktore maju chybu, a zrusenie vsetkych oznaceni.

Pouziva ich zalozka Kontrola. Program sa upravuje ako slovnik a zapisuje cez `uprav_text`
(ako editor), takze komentare a zalomenie v subore ostanu a zmenia sa len dotknute polozky.
"""
import copy

import yaml

from .kontroly import kontrola_struktury, kontrola_obsahu
from .ulozenie import uprav_text
from .yaml_to_json import rozober, SKIPBASE


def _udaje(zoznam: list, i: int, vytvor: bool) -> dict | None:
    """Udaje polozky `zoznam[i]` (predmet / volba); holy kod sa pri `vytvor` zmeni na `{kod: {}}`."""
    polozka = zoznam[i]
    if not isinstance(polozka, dict):  # holy kod predmetu
        if not vytvor:
            return None
        zoznam[i] = polozka = {polozka: {}}
    (kluc, hodnota), = polozka.items()
    if hodnota is None:  # `PA221:` bez udajov
        if not vytvor:
            return None
        polozka[kluc] = hodnota = {}
    return hodnota


def oznac(program: dict, cesta: tuple) -> bool:
    """Nastavi `only_warning: true` polozke na `cesta` (pozri `Zistenie.polozka`); True, ked sa nieco zmenilo."""
    zoznam = program[cesta[0]]
    for i in cesta[1:-1]:  # volby, v ktorych zoznamoch polozka je
        zoznam = _udaje(zoznam, i, False)["list"]
    udaje = _udaje(zoznam, cesta[-1], True)
    if udaje.get("only_warning") is True:
        return False
    udaje["only_warning"] = True
    return True


def _odznac_zoznam(zoznam) -> int:
    pocet = 0
    for i, polozka in enumerate(zoznam or []):
        if polozka == SKIPBASE:
            continue
        druh, nazov, udaje = rozober(polozka)
        if druh not in ("predmet", "volba"):
            continue
        if "only_warning" in udaje:
            udaje = _udaje(zoznam, i, False)
            del udaje["only_warning"]
            pocet += 1
            if druh == "predmet" and not udaje:
                zoznam[i] = nazov  # bez udajov ako holy kod, rovnako ako ho zapise editor
        if druh == "volba":
            pocet += _odznac_zoznam(udaje.get("list"))
    return pocet


def odznac_vsetko(program: dict) -> int:
    """Odstrani `only_warning` zo vsetkych predmetov a volieb (aj v zoznamoch volieb); vrati ich pocet."""
    return sum(_odznac_zoznam(program.get(blok)) for blok in ["base"] + list(program.get("spec") or {}))


def chyby_programu(program: dict, slovniky: dict | None) -> list[str]:
    """Chyby, ktore zastavia ulozenie (ako v editore): struktura, a ked je v poriadku, obsah."""
    struktura = kontrola_struktury(yaml.safe_dump(program, allow_unicode=True, sort_keys=False))
    return struktura or (kontrola_obsahu(program, slovniky) if slovniky else [])


def oznac_chyby(program: dict, slovniky: dict | None, druhy: set[str]) -> tuple[dict, int, list[str]]:
    """(upraveny program, pocet oznacenych poloziek, chyby zvolenych druhov, ktore ostali).

    Oznacuje sa opakovane: po oznaceni chyb struktury sa moze prvykrat skontrolovat obsah
    a ukazat dalsie chyby. Ostanu tie, ktore sa oznacit nedaju (chyby celeho programu, odkaz
    priamo v bloku, text v bloku) a chyby, na ktorych pada generator (`only_warning` ich nezachrani).
    """
    program = copy.deepcopy(program)
    skusene, zmenene = set(), 0
    while True:
        chyby = [z for z in chyby_programu(program, slovniky) if getattr(z, "druh", None) in druhy]
        # pri padajucom generatore su medzi chybami aj uz oznacene polozky - tie sa preskocia
        nove = {z.polozka for z in chyby if getattr(z, "polozka", None) and z.polozka not in skusene}
        if not nove:
            return program, zmenene, chyby
        zmenene += sum(oznac(program, cesta) for cesta in nove)
        skusene |= nove


def novy_text(text: str, program: dict) -> str:
    """Text suboru so zmenami programu (komentare a nezmenene polozky ostanu)."""
    return uprav_text(text, yaml.safe_load(text), program)
