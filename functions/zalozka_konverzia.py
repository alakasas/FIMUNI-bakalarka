"""Zalozka Konverzia: oba smery prevodu, YAML -> JSON a JSON -> YAML.

Vysledok sa neukazuje ako vypis riadkov, ale ako **pocty suborov** (`st.metric`):
kolko katalogov vzniklo, kolko sa zmenilo a kolko zostalo rovnakych. Zoznam
suborov tu nie je zamerne - pri 21 programoch je zaujimave len to, ci sa nieco
zmenilo. Co by sa inak stratilo, ma vlastne miesto: chyby (subor sa nepreviedol)
a poznamky prevodu (zaznam, ktory sa do YAMLu zapisat nedal) sa vypisuju pod
poctami.
"""

from datetime import datetime
from pathlib import Path
import streamlit as st

from .yaml_to_json import yaml_to_json
from .json_to_yaml import json_to_yaml

# vysledok poslednej konverzie (jeden pre oba smery, ukazuje sa pod tlacidlami)
KLUC_VYSLEDKU = "vysledok_konverzie"
KLUC_PREPISAT = "prepisat"

SMERY = {
    "yaml_json": {"popis": "YAML → JSON", "zdroj": "yamls", "ciel": "generated_jsons",
                  "pripony": {".yaml", ".yml"}, "vystup": ".json", "funkcia": yaml_to_json,
                  "kluc": "convert_to_json"},
    "json_yaml": {"popis": "JSON → YAML", "zdroj": "jsons", "ciel": "generated_yamls",
                  "pripony": {".json"}, "vystup": ".yaml", "funkcia": json_to_yaml,
                  "kluc": "convert_to_yaml"},
}


def konvertuj(smer: str, koren: Path) -> None:
    """Prevedie vsetky subory jednym smerom; vysledok ulozi do session (vykresli ho zalozka)."""
    nastavenie = SMERY[smer]
    zdroj, ciel_adresar = koren / nastavenie["zdroj"], koren / nastavenie["ciel"]
    prepisat = bool(st.session_state.get(KLUC_PREPISAT))
    vysledok = {"smer": smer, "cas": datetime.now().strftime("%H:%M:%S"), "nove": 0, "zmenene": 0,
                "nezmenene": 0, "preskocene": 0, "chyby": [], "poznamky": []}
    st.session_state[KLUC_VYSLEDKU] = vysledok

    if not zdroj.is_dir():
        vysledok["chyby"].append(f"priecinok {nastavenie['zdroj']}/ neexistuje")
        return
    ciel_adresar.mkdir(parents=True, exist_ok=True)

    for subor in sorted(zdroj.rglob("*")):
        if not subor.is_file() or subor.suffix.lower() not in nastavenie["pripony"]:
            continue
        ciel = ciel_adresar / subor.with_suffix(nastavenie["vystup"]).name
        if ciel.exists() and not prepisat:
            vysledok["preskocene"] += 1
            continue
        predtym = ciel.read_bytes() if ciel.exists() else None
        try:
            # jeden pokazeny subor nesmie zhodit cely beh
            poznamky = nastavenie["funkcia"](subor, ciel) or []
        except Exception as chyba:
            vysledok["chyby"].append(f"{subor.name}: {type(chyba).__name__}: {chyba}")
            continue
        vysledok["poznamky"] += [f"{subor.name}: {poznamka}" for poznamka in poznamky]
        if predtym is None:
            vysledok["nove"] += 1
        elif ciel.read_bytes() != predtym:
            vysledok["zmenene"] += 1
        else:
            vysledok["nezmenene"] += 1


def _zobraz_vysledok(vysledok: dict) -> None:
    nastavenie = SMERY[vysledok["smer"]]
    bez_zmeny = vysledok["nezmenene"] + vysledok["preskocene"]
    spolu = vysledok["nove"] + vysledok["zmenene"] + bez_zmeny + len(vysledok["chyby"])

    with st.container(border=True):
        st.caption(f"**{nastavenie['popis']}** · {nastavenie['zdroj']}/ → {nastavenie['ciel']}/ "
                   f"· {spolu} súborov · {vysledok['cas']}")
        for stlpec, (nazov, hodnota) in zip(st.columns(4), [
                ("Nové", vysledok["nove"]), ("Zmenené", vysledok["zmenene"]),
                ("Bez zmeny", bez_zmeny), ("Chyby", len(vysledok["chyby"]))]):
            stlpec.metric(nazov, hodnota)

        if vysledok["preskocene"] and not vysledok["chyby"]:
            st.caption(f"{vysledok['preskocene']} existujúcich súborov sa preskočilo — "
                       "prepísať ich dá zaškrtnutie nad tlačidlami.")
        if vysledok["chyby"]:
            st.error("Nepreviedlo sa:\n" + "\n".join(f"- {chyba}" for chyba in vysledok["chyby"]))
        if vysledok["poznamky"]:
            st.warning("Do YAMLu sa nedalo zapísať:\n"
                       + "\n".join(f"- {poznamka}" for poznamka in vysledok["poznamky"]))


def zalozka_konverzia(koren: Path) -> None:
    st.checkbox("Prepísať existujúce súbory", value=False, key=KLUC_PREPISAT)
    for stlpec, (smer, nastavenie) in zip(st.columns(len(SMERY)), SMERY.items()):
        stlpec.button(nastavenie["popis"], key=nastavenie["kluc"], on_click=konvertuj,
                      args=(smer, koren), width="stretch",
                      help=f"{nastavenie['zdroj']}/ → {nastavenie['ciel']}/")
    vysledok = st.session_state.get(KLUC_VYSLEDKU)
    if vysledok:
        _zobraz_vysledok(vysledok)
