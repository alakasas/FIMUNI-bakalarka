"""Zalozka Hladanie predmetu: v ktorych programoch (a ako) sa predmet nachadza.

Najdolezitejsi je nazov programu - kazdy ma vlastnu kartu a nazov ako nadpis. Ako je v nom predmet (povinny,
volitelny, zameranie, volba) je pod nim malym pismom, zoznam predmetov volby az v napovede.
"""
from pathlib import Path
import re

import yaml
import streamlit as st

from .editor_yaml import moznosti_vyberu
from .jazyk import t
from .kontroly import yaml_subory
from .yaml_to_json import rozober, preskakuje_base, SKIPBASE

KLUC_PREDMETU = "subject_find"


def _volba(nazov, udaje: dict) -> dict:
    """Co o volbe ukazat: nazov, poziadavka a predmety / odkazy v jej zozname."""
    predmety = [(druh, nazov_p) for druh, nazov_p, _ in map(rozober, udaje.get("list") or [])]
    return {"nazov": udaje.get("refnCZ") or nazov, "type": str(udaje.get("type") or ""), "predmety": predmety}


def najdi_v_programe(program: dict, kod: str) -> list[dict]:
    """Vyskyty predmetu `kod`: [{"zamerania": [...], "okrem": [...], "volba": volba | None}].

    Bez zamerani = plati pre cely program okrem zamerani `okrem` (SKIPBASE - `base` nepocitaju). Rovnaky vyskyt vo
    viacerych zameraniach je jeden zaznam.
    """
    spec = program.get("spec") or {}
    vyskyty = []

    def nazov_spec(kluc):
        return (spec.get(kluc) or {}).get("nameCZ") or kluc

    def pridaj(zameranie, okrem, volba):
        for vyskyt in vyskyty:
            if zameranie and vyskyt["zamerania"] and vyskyt["volba"] == volba:
                if zameranie not in vyskyt["zamerania"]:
                    vyskyt["zamerania"].append(zameranie)
                return
        vyskyty.append({"zamerania": [zameranie] if zameranie else [], "okrem": okrem, "volba": volba})

    def prejdi(zoznam, zameranie, okrem):
        for polozka in zoznam or []:
            if polozka == SKIPBASE:
                continue
            druh, nazov, udaje = rozober(polozka)
            if druh == "predmet" and nazov == kod:
                pridaj(zameranie, okrem, None)
            elif druh == "volba":
                volba = _volba(nazov, udaje)
                if ("predmet", kod) in volba["predmety"]:
                    pridaj(zameranie, okrem, volba)

    prejdi(program.get("base"), None, [nazov_spec(kluc) for kluc in spec if preskakuje_base(program, kluc)])
    zoznamy = [kluc for kluc in ("specializations", "focs", "variants") if kluc in program]
    bloky = [blok for kluc in zoznamy for blok in program[kluc] or []] if zoznamy else ["single"]
    bloky += [blok for popis in spec.values() for blok in (popis or {}).get("focs") or []]
    for blok in dict.fromkeys(bloky):  # blok, ktory je v dvoch zoznamoch, len raz
        prejdi(program.get(blok), nazov_spec(blok), [])
    return vyskyty


@st.cache_resource(max_entries=200, show_spinner=False)
def _nacitaj(cesta: str, zmeneny: int):
    """Program zo suboru; `zmeneny` (cas zmeny) je v argumente, nech sa po uprave nacita znova. Nesmie sa menit."""
    return yaml.safe_load(Path(cesta).read_text(encoding="utf-8")) or {}


def hladaj(yaml_dir: Path, kod: str) -> tuple[list[dict], list[str]]:
    """([{"nazov", "lang", "typ", "vyskyty"}] programov s predmetom, chyby suborov, ktore sa nedali prejst)."""
    programy, chyby = [], []
    for subor in yaml_subory(yaml_dir):
        # jeden pokazeny / rozpracovany YAML (napr. novy zo sablony s prazdnym `base:`) nesmie zhodit hladanie
        try:
            program = _nacitaj(str(subor), subor.stat().st_mtime_ns)
            if not isinstance(program, dict):
                raise ValueError(t("YAML nie je mapa (jeden program)"))
            vyskyty = najdi_v_programe(program, kod)
        except Exception as chyba:
            chyby.append(t("CHYBA v {subor}: {typ}: {chyba}", subor=subor.name, typ=type(chyba).__name__, chyba=str(chyba)))
            continue
        if vyskyty:
            programy.append({"nazov": program.get("nameCZ") or subor.name, "lang": program.get("lang"),
                             "typ": program.get("type"), "vyskyty": vyskyty})
    return programy, chyby


def _markdown(text) -> str:
    """Text z YAMLu ako obycajny text (`*`, `_`, `[`... nie su formatovanie)."""
    return re.sub(r"([\\`*_\[\]$:#~<>|])", r"\\\1", str(text))


def _popis_vyskytu(vyskyt: dict) -> tuple[str, str | None]:
    """(riadok pod nazvom programu, napoveda so zoznamom predmetov volby)."""
    volba = vyskyt["volba"]
    casti, napoveda = [t("povinny") if volba is None else t("volitelny")], None
    if vyskyt["zamerania"]:
        casti.append(t("zameranie: {nazvy}", nazvy=_markdown(", ".join(vyskyt["zamerania"]))))
    if vyskyt["okrem"]:
        casti.append(t("okrem zamerania: {nazvy}", nazvy=_markdown(", ".join(vyskyt["okrem"]))))
    if volba:
        casti.append(t("volba {nazov}", nazov=_markdown(volba["nazov"])))
        pocet, _, kredity = volba["type"].partition(":")
        if pocet and pocet != "0":
            casti.append(t("predmetov zo zoznamu: {pocet}", pocet=_markdown(pocet)))
        elif kredity:
            casti.append(t("kreditov zo zoznamu: {pocet}", pocet=_markdown(kredity)))
        napoveda = ", ".join(t("volba {nazov}", nazov=_markdown(nazov)) if druh == "odkaz" else _markdown(nazov)
                             for druh, nazov in volba["predmety"])
    return " · ".join(casti), napoveda


def _zobraz_program(program: dict) -> None:
    # anglicka verzia programu ma rovnaky nazov ako ceska
    jazyk = f" :gray-badge[{_markdown(program['lang'])}]" if program["lang"] not in (None, "", "CZ") else ""
    with st.container(border=True, gap="xsmall"):
        st.subheader(_markdown(program["nazov"]) + jazyk, anchor=False)
        for vyskyt in program["vyskyty"]:
            popis, napoveda = _popis_vyskytu(vyskyt)
            st.caption(popis, help=napoveda)


def zalozka_hladanie(yaml_dir: Path) -> None:
    moznosti = moznosti_vyberu()
    # rovnaky vyber ako pri pridavani predmetu v editore YAML
    st.selectbox(t("Predmet na vyhľadanie (kód alebo názov)"), list(moznosti), index=None, key=KLUC_PREDMETU,
                 placeholder=t("Vyber alebo napíš kód"), accept_new_options=True,
                 format_func=lambda k: moznosti.get(k, k))
    kod = str(st.session_state.get(KLUC_PREDMETU) or "").strip()
    if not kod:
        return
    programy, chyby = hladaj(yaml_dir, kod)
    if not programy:
        st.info(t("Predmet {kod} sa nenasiel v ziadnom programe", kod=_markdown(kod)))
    else:
        bc = [p for p in programy if p["typ"] == "bc"]
        ostatne = [p for p in programy if p["typ"] != "bc"]
        nadpisy = (t("bakalárske programy: {pocet}", pocet=len(bc)),
                   t("nadväzujúce magisterské programy: {pocet}", pocet=len(ostatne)))
        for stlpec, nadpis, skupina in zip(st.columns(2), nadpisy, (bc, ostatne)):
            with stlpec:
                st.caption(nadpis)
                for program in skupina:
                    _zobraz_program(program)
    if chyby:
        st.warning("\n".join(f"- {_markdown(chyba)}" for chyba in chyby))
