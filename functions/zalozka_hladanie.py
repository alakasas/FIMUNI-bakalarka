"""Zalozka Hladanie predmetu: v ktorych programoch (a ako) sa predmet nachadza.

Najdolezitejsi je nazov programu - kazdy ma vlastnu kartu a nazov ako nadpis, zameranie je
mensi nadpis pod nim. Ako je v nich predmet (povinny, volitelny, volba) je malym pismom, pri volbe je v dalsom riadku
zoznam jej predmetov.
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
    """Kde v programe je predmet `kod`: [{"zameranie": nazov | None, "okrem": [...], "volby": [volba | None]}].

    Bez zamerania = plati pre cely program okrem zamerani `okrem` (SKIPBASE - `base` nepocitaju). `volby` su sposoby,
    ako tam predmet je: None = povinny, inak volba, v ktorej zozname je.
    """
    spec = program.get("spec") or {}
    miesta = []

    def nazov_spec(kluc):
        return (spec.get(kluc) or {}).get("nameCZ") or kluc

    def prejdi(zoznam, zameranie, okrem):
        volby = []
        for polozka in zoznam or []:
            if polozka == SKIPBASE:
                continue
            druh, nazov, udaje = rozober(polozka)
            if druh == "predmet" and nazov == kod:
                volba = None
            elif druh == "volba" and ("predmet", kod) in (volba := _volba(nazov, udaje))["predmety"]:
                pass
            else:
                continue
            if volba not in volby:
                volby.append(volba)
        if volby:
            miesta.append({"zameranie": zameranie, "okrem": okrem, "volby": volby})

    prejdi(program.get("base"), None, [nazov_spec(kluc) for kluc in spec if preskakuje_base(program, kluc)])
    zoznamy = [kluc for kluc in ("specializations", "focs", "variants") if kluc in program]
    bloky = [blok for kluc in zoznamy for blok in program[kluc] or []] if zoznamy else ["single"]
    bloky += [blok for popis in spec.values() for blok in (popis or {}).get("focs") or []]
    for blok in dict.fromkeys(bloky):  # blok, ktory je v dvoch zoznamoch, len raz
        prejdi(program.get(blok), nazov_spec(blok), [])
    return miesta


@st.cache_resource(max_entries=200, show_spinner=False)
def _nacitaj(cesta: str, zmeneny: int):
    """Program zo suboru; `zmeneny` (cas zmeny) je v argumente, nech sa po uprave nacita znova. Nesmie sa menit."""
    return yaml.safe_load(Path(cesta).read_text(encoding="utf-8")) or {}


def hladaj(yaml_dir: Path, kod: str) -> tuple[list[dict], list[str]]:
    """([{"nazov", "lang", "typ", "miesta"}] programov s predmetom, chyby suborov, ktore sa nedali prejst)."""
    programy, chyby = [], []
    for subor in yaml_subory(yaml_dir):
        # jeden pokazeny / rozpracovany YAML (napr. novy zo sablony s prazdnym `base:`) nesmie zhodit hladanie
        try:
            program = _nacitaj(str(subor), subor.stat().st_mtime_ns)
            if not isinstance(program, dict):
                raise ValueError(t("YAML nie je mapa (jeden program)"))
            miesta = najdi_v_programe(program, kod)
        except Exception as chyba:
            chyby.append(t("CHYBA v {subor}: {typ}: {chyba}", subor=subor.name, typ=type(chyba).__name__, chyba=str(chyba)))
            continue
        if miesta:
            programy.append({"nazov": program.get("nameCZ") or subor.name, "lang": program.get("lang"),
                             "typ": program.get("type"), "miesta": miesta})
    return programy, chyby


def _markdown(text) -> str:
    """Text z YAMLu ako obycajny text (`*`, `_`, `[`... nie su formatovanie)."""
    return re.sub(r"([\\`*_\[\]$:#~<>|])", r"\\\1", str(text))


def _popis(volba: dict | None, okrem: list[str]) -> tuple[str, str | None]:
    """(riadok pod nazvom programu / zamerania, riadok so zoznamom predmetov volby)."""
    casti, predmety = [t("povinny") if volba is None else t("volitelny")], None
    if okrem:
        casti.append(t("okrem zamerania: {nazvy}", nazvy=_markdown(", ".join(okrem))))
    if volba:
        casti.append(t("volba {nazov}", nazov=_markdown(volba["nazov"])))
        pocet, _, kredity = volba["type"].partition(":")
        if pocet and pocet != "0":
            casti.append(t("predmetov zo zoznamu: {pocet}", pocet=_markdown(pocet)))
        elif kredity:
            casti.append(t("kreditov zo zoznamu: {pocet}", pocet=_markdown(kredity)))
        predmety = ", ".join(t("volba {nazov}", nazov=_markdown(nazov)) if druh == "odkaz" else _markdown(nazov)
                             for druh, nazov in volba["predmety"])
    return " · ".join(casti), predmety


def _zobraz_program(program: dict) -> None:
    # anglicka verzia programu ma rovnaky nazov ako ceska
    jazyk = f" :gray-badge[{_markdown(program['lang'])}]" if program["lang"] not in (None, "", "CZ") else ""
    with st.container(border=True, gap="xsmall"):
        st.subheader(_markdown(program["nazov"]) + jazyk, anchor=False)
        for miesto in program["miesta"]:
            if miesto["zameranie"]:
                st.markdown(f"##### {_markdown(miesto['zameranie'])}")
            for volba in miesto["volby"]:
                popis, predmety = _popis(volba, miesto["okrem"])
                # dve medzery pred koncom riadka = zalomenie v markdowne (riadok so zoznamom patri k popisu)
                st.caption(f"{popis}  \n{predmety}" if predmety else popis)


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
