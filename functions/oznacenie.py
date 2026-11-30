"""`only_warning`: oznacenie jednej polozky / chyby celeho programu alebo planu, zrusenie oznacenia, a hromadne oznacenie
poloziek, ktore maju chybu, a zrusenie vsetkych oznaceni.

Pouziva ich zalozka Kontrola. Program sa upravuje ako slovnik a zapisuje cez `uprav_text`
(ako editor), takze komentare a zalomenie v subore ostanu a zmenia sa len dotknute polozky.
"""
import copy

import yaml

from .kontroly import kontrola_struktury, kontrola_obsahu, zistenie_programu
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


def oznac_program(program: dict, oznacenie: str, zapnut: bool = True) -> bool:
    """Prida (`zapnut`) alebo odoberie polozku zoznamu `only_warning:` hlavicky (`garant_programu`,
    `"kredity_planu:uni+fundmat"` - `oznacenie_programu`); nova ide na koniec, prazdny zoznam sa zmaze.
    True, ked sa nieco zmenilo."""
    zoznam = program.get("only_warning")
    zoznam = list(zoznam) if isinstance(zoznam, list) else []
    if (oznacenie in zoznam) == zapnut:
        return False
    zoznam = zoznam + [oznacenie] if zapnut else [d for d in zoznam if d != oznacenie]
    if zoznam:
        program["only_warning"] = zoznam
    else:
        program.pop("only_warning", None)
    return True


def _zrus(zoznam: list, i: int) -> bool:
    """Odstrani `only_warning` polozke `zoznam[i]` (predmet bez dalsich udajov sa vrati na holy kod)."""
    druh, nazov, udaje = rozober(zoznam[i])
    if druh not in ("predmet", "volba") or "only_warning" not in udaje:
        return False
    udaje = _udaje(zoznam, i, False)
    del udaje["only_warning"]
    if druh == "predmet" and not udaje:
        zoznam[i] = nazov
    return True


def _volby(zoznam):
    """(zoznam, index, nazov) vsetkych volieb v zozname, aj vnorenych."""
    for i, polozka in enumerate(zoznam or []):
        druh, nazov, udaje = rozober(polozka)
        if druh == "volba":
            yield zoznam, i, nazov
            yield from _volby(udaje.get("list"))


def odznac(program: dict, cesta: tuple) -> bool:
    """Zrusi `only_warning`, ktore umlcuje zistenia polozky na `cesta`, aby boli znova chybami: pri polozke samej,
    pri volbach, v ktorych zozname je (volba plati aj pre svoj zoznam), a pri ich rovnomennych kopiach (pri
    `volba_obsah` staci jedna). Chyby ostatnych poloziek tychto volieb sa tym tiez stanu chybami."""
    zmenene, volby, zoznam = False, set(), program[cesta[0]]
    for i in cesta[1:]:
        druh, nazov, udaje = rozober(zoznam[i])
        if druh == "volba":
            volby.add(nazov)
        zmenene |= _zrus(zoznam, i)
        if druh == "volba":
            zoznam = _udaje(zoznam, i, False)["list"]
    if volby:
        for blok in ["base"] + list(program.get("spec") or {}):
            for zoznam_volby, i, nazov in list(_volby(program.get(blok))):
                if nazov in volby:
                    zmenene |= _zrus(zoznam_volby, i)
    return zmenene


def _odznac_zoznam(zoznam) -> int:
    pocet = 0
    for i, polozka in enumerate(zoznam or []):
        if polozka == SKIPBASE:
            continue
        druh, nazov, udaje = rozober(polozka)
        pocet += _zrus(zoznam, i)
        if druh == "volba":
            pocet += _odznac_zoznam(udaje.get("list"))
    return pocet


def odznac_vsetko(program: dict) -> int:
    """Odstrani `only_warning` zo vsetkych predmetov a volieb (aj v zoznamoch volieb) a z hlavicky; vrati pocet
    oznaceni (predmet / volba / druh chyby celeho programu)."""
    hlavicka = program.pop("only_warning", None)
    return (len(hlavicka) if isinstance(hlavicka, list) else int(hlavicka is not None)) + sum(
        _odznac_zoznam(program.get(blok)) for blok in ["base"] + list(program.get("spec") or {}))


def chyby_programu(program: dict, slovniky: dict | None, ine=None) -> list[str]:
    """Chyby, ktore zastavia ulozenie (ako v editore): struktura, a ked je v poriadku, obsah."""
    struktura = kontrola_struktury(yaml.safe_dump(program, allow_unicode=True, sort_keys=False))
    return struktura or (kontrola_obsahu(program, slovniky, ine) if slovniky else [])


def oznac_chyby(program: dict, slovniky: dict | None, druhy: set[str], ine=None) -> tuple[dict, int, list[str]]:
    """(upraveny program, pocet oznacenych poloziek, chyby zvolenych druhov, ktore ostali).

    Oznacuje sa opakovane: po oznaceni chyb struktury sa moze prvykrat skontrolovat obsah
    a ukazat dalsie chyby. Chyby celeho programu a planov (`zistenie_programu`) idu do `only_warning:` hlavicky. Ostanu tie,
    ktore sa oznacit nedaju (ostatne chyby celeho programu, odkaz priamo v bloku, text v bloku) a chyby, na ktorych
    pada generator (`only_warning` ich nezachrani).
    """
    program = copy.deepcopy(program)
    skusene, zmenene = set(), 0
    while True:
        chyby = [z for z in chyby_programu(program, slovniky, ine) if getattr(z, "druh", None) in druhy]
        # pri padajucom generatore su medzi chybami aj uz oznacene polozky - tie sa preskocia
        nove = {z.polozka for z in chyby if getattr(z, "polozka", None) and z.polozka not in skusene}
        # do hlavicky len zistenia bez polozky - `preklad` nazvu volby sa oznaci pri volbe, nie pre cely program
        nove |= {zistenie_programu(z) for z in chyby if not getattr(z, "polozka", None)} - skusene - {None}
        if not nove:
            return program, zmenene, chyby
        zmenene += sum(oznac_program(program, ciel) if isinstance(ciel, str) else oznac(program, ciel)
                       for ciel in nove)
        skusene |= nove


def novy_text(text: str, program: dict) -> str:
    """Text suboru so zmenami programu (komentare a nezmenene polozky ostanu)."""
    return uprav_text(text, yaml.safe_load(text), program)


def oznacitelne(zistenie) -> bool:
    """Da sa zistenie prepnut na only warning a spat? Polozka s cestou alebo chyba celeho programu / planu, ktora sa
    zapisuje do hlavicky (`zistenie_programu`)."""
    return bool(getattr(zistenie, "polozka", None)) or zistenie_programu(zistenie) is not None


def prepni(text: str, zistenie, na_upozornenie: bool) -> str | None:
    """Text suboru, v ktorom je zistenie znizene na upozornenie (`na_upozornenie`), alebo znova chybou;
    None, ked sa tym nic nemeni alebo sa zistenie oznacit neda."""
    program = yaml.safe_load(text)
    if getattr(zistenie, "polozka", None):
        zmenene = (oznac if na_upozornenie else odznac)(program, zistenie.polozka)
        if not na_upozornenie and zistenie_programu(zistenie):  # `preklad` volby moze umlcat aj hlavicka
            zmenene = oznac_program(program, zistenie_programu(zistenie), False) or zmenene
    elif zistenie_programu(zistenie):
        zmenene = oznac_program(program, zistenie_programu(zistenie), na_upozornenie)
    else:
        return None
    return novy_text(text, program) if zmenene else None
