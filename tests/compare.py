"""Pomocne funkcie na porovnavanie vygenerovanych suborov s referencnymi.

Na poradi polozok pod tym istym uzlom nezalezi, preto sa zoznamy porovnavaju
ako multimnoziny.
"""

import csv
import json
from typing import Any, Dict, List

# stlpce, ktore sa v CSV neporovnavaju:
# ID/RODIC_ID su v referencii absolutne ID z ISu, u nas to su poradove cisla,
# UROVEN_ZANORENI je dane hlbkou v strome,
# PLANY nas generator zatial nevyplna,
# ZMENENO/ZMENIL su datum a autor posledinej zmeny
IGNOROVANE_STLPCE = {"ID", "RODIC_ID", "UROVEN_ZANORENI", "PLANY", "ZMENENO", "ZMENIL"}


def kluc(hodnota: Any) -> str:
    return json.dumps(hodnota, sort_keys=True, ensure_ascii=False)


def normalizuj(hodnota: Any) -> Any:
    """Zahodi prazdne hodnoty, aby chybajuci a prazdny kluc boli to iste."""
    if isinstance(hodnota, dict):
        return {k: normalizuj(v) for k, v in sorted(hodnota.items()) if v not in ({}, [], "", None)}
    if isinstance(hodnota, list):
        return [normalizuj(x) for x in hodnota]
    return hodnota


def rozdiely(referencia: Any, vygenerovane: Any, cesta: str = "") -> List[str]:
    """Porovna dve JSON struktury. Zoznamy porovnava bez ohladu na poradie."""
    vysledok = []

    if type(referencia) is not type(vygenerovane):
        return [f"{cesta}: typ {type(referencia).__name__} vs {type(vygenerovane).__name__}"]

    if isinstance(referencia, dict):
        for k in sorted(set(referencia) | set(vygenerovane)):
            if k not in vygenerovane:
                vysledok.append(f"{cesta}/{k}: CHYBA  {skrat(referencia[k])}")
            elif k not in referencia:
                vysledok.append(f"{cesta}/{k}: NAVYSE {skrat(vygenerovane[k])}")
            else:
                vysledok += rozdiely(referencia[k], vygenerovane[k], f"{cesta}/{k}")

    elif isinstance(referencia, list):
        v_referencii = pocty(referencia)
        v_vygenerovanom = pocty(vygenerovane)
        for polozka in sorted(v_referencii):
            chyba = v_referencii[polozka] - v_vygenerovanom.get(polozka, 0)
            if chyba > 0:
                vysledok.append(f"{cesta}: CHYBA  {nasobok(chyba)}{polozka[:100]}")
        for polozka in sorted(v_vygenerovanom):
            navyse = v_vygenerovanom[polozka] - v_referencii.get(polozka, 0)
            if navyse > 0:
                vysledok.append(f"{cesta}: NAVYSE {nasobok(navyse)}{polozka[:100]}")

    elif referencia != vygenerovane:
        vysledok.append(f"{cesta}: {referencia!r} vs {vygenerovane!r}")

    return vysledok


def pocty(zoznam: List[Any]) -> Dict[str, int]:
    vysledok: Dict[str, int] = {}
    for polozka in zoznam:
        k = kluc(polozka)
        vysledok[k] = vysledok.get(k, 0) + 1
    return vysledok


def nasobok(pocet: int) -> str:
    return f"{pocet}x " if pocet > 1 else ""


def skrat(hodnota: Any, dlzka: int = 100) -> str:
    text = kluc(hodnota)
    return text if len(text) <= dlzka else text[:dlzka] + "..."


# ---------------------------------------------------------------- CSV -> strom

def nacitaj_csv(cesta) -> List[Dict[str, str]]:
    with open(cesta, "r", encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file, delimiter=";"))


def strom(riadky: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    """Postavi z riadkov CSV les uzlov {"udaje": ..., "deti": [...]}.

    Referencne subory (ASB/ASN) nie su v hlbkovom poradi, zato maju unikatne ID,
    tak sa stavaju cez RODIC_ID. Nase generovane akreditacne CSV je naopak
    v hlbkovom poradi, ale ID sa v nom opakuju pre kazdy program, tak sa stava
    cez zasobnik urovni zanorenia.
    """
    identifikatory = [r["ID"] for r in riadky]
    if len(set(identifikatory)) == len(identifikatory):
        return strom_podla_rodica(riadky)
    return strom_podla_urovne(riadky)


def strom_podla_rodica(riadky: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    uzly = {r["ID"]: {"udaje": r, "deti": []} for r in riadky}
    korene = []
    for riadok in riadky:
        rodic = uzly.get(riadok["RODIC_ID"])
        if rodic is None:
            korene.append(uzly[riadok["ID"]])
        else:
            rodic["deti"].append(uzly[riadok["ID"]])
    return korene


def strom_podla_urovne(riadky: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    korene = []
    posledny_na_urovni: Dict[int, Dict[str, Any]] = {}
    for riadok in riadky:
        uroven = int(riadok["UROVEN_ZANORENI"])
        uzol = {"udaje": riadok, "deti": []}
        rodic = posledny_na_urovni.get(uroven - 1)
        if rodic is None:
            korene.append(uzol)
        else:
            rodic["deti"].append(uzol)
        posledny_na_urovni[uroven] = uzol
        for hlbsia in [u for u in posledny_na_urovni if u > uroven]:
            posledny_na_urovni.pop(hlbsia)
    return korene


def popis(uzol: Dict[str, Any]) -> str:
    """Kratky popis uzla do vypisu rozdielov."""
    udaje = uzol["udaje"]
    nazov = udaje.get("KOD_PREDMETU") or udaje.get("NAZEV") or "(bez nazvu)"
    poduzly = pocet_poduzlov(uzol)
    return f"{nazov[:70]}" + (f" (+{poduzly} poduzlov)" if poduzly else "")


def pocet_poduzlov(uzol: Dict[str, Any]) -> int:
    return sum(1 + pocet_poduzlov(dieta) for dieta in uzol["deti"])


# Sekcie akreditacnej sablony, ktore maju tu istu ulohu, len ine meno.
# Referencia pise kazdemu programu trochu ine (dvojjazycne v N-PSKB, `Povinne`
# miesto `Povinné` v N-SWE a N-ŘSSS, `Volitelné předměty` v bakalarskych),
# generator pouziva jeden kanonicky tvar — ten najcastejsi. Nazov sekcie je
# popis, nie udaj o programe; parovat podla neho by znamenalo nevidet, ci
# v sekcii sedia predmety, o ktore ide.
ROVNAKE_SEKCIE: Dict[str, str] = {
    "Obligatory courses of the programme / Povinné předměty studijního programu":
        "Povinné předměty studijního programu",
    "Povinné předměty": "Povinné předměty studijního programu",
    "Obligatory courses for specialization / Povinné předměty specializace":
        "Povinné předměty specializace",
    "Povinne předměty specializace": "Povinné předměty specializace",
    "Free credits / Volné kredity": "Volitelné kredity",
    "Volitelné předměty": "Volitelné kredity",
}


def kluc_uzla(uzol: Dict[str, Any]) -> str:
    udaje = uzol["udaje"]
    if udaje.get("KOD_PREDMETU"):
        return udaje["KOD_PREDMETU"]
    nazov = (udaje.get("NAZEV") or "").strip()
    return ROVNAKE_SEKCIE.get(nazov, nazov)


def rozdiely_stromov(referencia: Dict[str, Any], vygenerovane: Dict[str, Any], cesta: str = "") -> List[str]:
    """Porovna dva uzly CSV stromu vratane potomkov, bez ohladu na ich poradie."""
    vysledok = []

    for stlpec in sorted(set(referencia["udaje"]) | set(vygenerovane["udaje"])):
        if stlpec in IGNOROVANE_STLPCE:
            continue
        hodnota_ref = (referencia["udaje"].get(stlpec) or "").strip()
        hodnota_gen = (vygenerovane["udaje"].get(stlpec) or "").strip()
        if hodnota_ref != hodnota_gen:
            vysledok.append(f"{cesta}/{stlpec}: {hodnota_ref!r} vs {hodnota_gen!r}")

    # deti sparujeme podla kodu predmetu / nazvu, na ich poradi nezalezi
    podla_kluca_ref: Dict[str, List[Dict[str, Any]]] = {}
    podla_kluca_gen: Dict[str, List[Dict[str, Any]]] = {}
    for dieta in referencia["deti"]:
        podla_kluca_ref.setdefault(kluc_uzla(dieta), []).append(dieta)
    for dieta in vygenerovane["deti"]:
        podla_kluca_gen.setdefault(kluc_uzla(dieta), []).append(dieta)

    for k in sorted(set(podla_kluca_ref) | set(podla_kluca_gen)):
        v_referencii = podla_kluca_ref.get(k, [])
        v_vygenerovanom = podla_kluca_gen.get(k, [])
        for chybajuce in v_referencii[len(v_vygenerovanom):]:
            vysledok.append(f"{cesta}: CHYBA  {popis(chybajuce)}")
        for navyse in v_vygenerovanom[len(v_referencii):]:
            vysledok.append(f"{cesta}: NAVYSE {popis(navyse)}")
        for dieta_ref, dieta_gen in zip(v_referencii, v_vygenerovanom):
            vysledok += rozdiely_stromov(dieta_ref, dieta_gen, f"{cesta}/{k[:40]}")

    return vysledok
