import sys
from pathlib import Path
import logging
import streamlit as st
from streamlit.web import cli
import io
from contextlib import redirect_stdout
from datetime import datetime

from functions.editor_yaml import zalozka_editor, nova_generacia, novy_beh
from functions.jazyk import t
from functions.prepinac_jazyka import priprav_jazyk, prepni, zobraz_prepinac
from functions.zalozka_hladanie import zalozka_hladanie as zobraz_hladanie, KLUC_PREDMETU
from functions.zalozka_kontrola import zalozka_kontrola, KLUC_DRUHU
from functions.zalozka_novy import (zalozka_novy, otvorena_zalozka, prepni_na_editor, ZALOZKY, KLUC_ZALOZIEK,
                                    KLUC_NAZVU_NOVEHO, KLUC_PRIECINKA_NOVEHO)
from functions.zalozka_konverzia import zalozka_konverzia, KLUC_ZHODY
from functions.porovnanie import (nacitaj_studia, studia_podla_suboru, porovnaj as porovnaj_studia,
                                  najpodobnejsi_priechod)

logging.getLogger("streamlit.runtime.scriptrunner_utils.script_run_context").setLevel(logging.ERROR)

yaml_path = Path(__file__).resolve().parent / "yamls"
json_path = Path(__file__).resolve().parent / "generated_jsons"
sablony_path = Path(__file__).resolve().parent / "sablony_yaml"

json_path.mkdir(parents=True, exist_ok=True)

# sposoby porovnania - hodnoty vyberu, ukazuju sa prelozene
SPOLOCNE = "Spoločné a samostatné"
NAJPODOBNEJSI = "Najpodobnejší priechod"


def vybrane_studium(podla_suboru: dict, kluc: str) -> dict | None:
    """Studium vybrane dvojicou vyberov (subor, podobor v nom)."""
    podobory = podla_suboru.get(st.session_state.get(f"subor_{kluc}")) or {}
    return podobory.get(st.session_state.get(f"studium_{kluc}"))


def vyber_studia(podla_suboru: dict, kluc: str, stlpec, popisy) -> None:
    """Dvojica vyberov jedneho studia pod sebou: najprv subor, pod nim podobor v nom (uzsi a odsadeny)."""
    kluc_suboru, kluc_podoboru = f"subor_{kluc}", f"studium_{kluc}"
    stlpec.selectbox(popisy[0], list(podla_suboru), index=None, key=kluc_suboru,
                     placeholder=t("Vyber možnosť"))
    podobory = podla_suboru.get(st.session_state.get(kluc_suboru)) or {}
    # po zmene suboru podobor z predosleho medzi moznostami nie je; jediny podobor sa vyberie sam
    if st.session_state.get(kluc_podoboru) not in podobory:
        st.session_state[kluc_podoboru] = next(iter(podobory)) if len(podobory) == 1 else None
    _, pod_suborom = stlpec.columns([2, 5])  # odsadenie: podobor patri k suboru nad nim
    pod_suborom.selectbox(popisy[1], list(podobory), index=None, key=kluc_podoboru,
                          placeholder=t("Vyber možnosť"), disabled=not podobory)


def porovnaj():
    podla_suboru = studia_podla_suboru(nacitaj_studia(yaml_path))
    a, b = (vybrane_studium(podla_suboru, kluc) for kluc in "ab")
    if a is None or b is None or a is b:
        print(t("Vyber dve rozne studia"))
        return
    if st.session_state.get("sposob_porovnania") == NAJPODOBNEJSI:
        print("\n".join(najpodobnejsi_priechod(a, b)))
    else:
        print("\n".join(porovnaj_studia(a, b)))


def log(text):
    cas = datetime.now().strftime("%H:%M:%S")
    st.session_state.vypis.append(f"[{cas}] {text}")

def spusti(kluc, nazov, funkcia, *args):
    """Zavola funkciu, jej vystup ulozi pod `kluc` (zobrazi ho zalozka) a s nadpisom `nazov` do historie."""
    buffer = io.StringIO()
    try:
        with redirect_stdout(buffer):
            funkcia(*args)
    except Exception as e:
        print(t("CHYBA: {chyba}", chyba=str(e)), file=buffer)
    vystup = buffer.getvalue().strip()
    if kluc:
        st.session_state[kluc] = vystup
    log(f"{t(nazov)}\n{vystup}")

def zobraz_historiu(zalozka):
    """Historia vystupov; zobrazuje sa len v zalozkach, ktore do nej pisu."""
    hlavicka, vymaz = st.columns([3, 1], vertical_alignment="bottom")
    hlavicka.subheader(t("Výpis"))
    if vymaz.button(t("Vymazať"), key=f"vymaz_historiu::{zalozka}", width="stretch"):
        st.session_state.vypis = []
    with st.container(border=True, height=500):
        for riadok in reversed(st.session_state.vypis):
            st.text(riadok)

def zobraz_zoznam_studii(studia):
    """Tabulka vsetkych studii. Zamerne sa nevola - z Porovnania studii je zatial odlozena, moze sa este pouzit."""
    with st.expander(t("Zoznam všetkých štúdií")):
        st.dataframe([{t("program"): s["program"], t("zameranie"): s["zameranie"], t("súbor"): s["subor"]}
                      for s in studia], width="stretch", height=250)

def zobraz_vystup(kluc):
    vystup = st.session_state.get(kluc)
    if vystup:
        st.code(vystup, language=None)

# vyber vo widgetoch; widgety skrytej zalozky sa nevykresluju a Streamlit by ich hodnoty zahodil
ZACHOVANE = {KLUC_ZHODY, KLUC_PREDMETU, "subor_a", "studium_a", "subor_b", "studium_b", "sposob_porovnania",
             "editor_subor", "kontrola_subory", "novy_sablona"}


def zachovaj_vyber():
    """Priradenie do session prevezme hodnotu widgetu ako vlastnu - prezije beh, v ktorom sa widget nevykreslil."""
    for kluc in list(st.session_state):
        if kluc in ZACHOVANE or str(kluc).startswith(("expander::", KLUC_DRUHU, KLUC_PRIECINKA_NOVEHO, KLUC_NAZVU_NOVEHO)):
            st.session_state[kluc] = st.session_state[kluc]


def main():

    


    st.set_page_config(layout="wide")
    st.session_state.setdefault("vypis", [])
    priprav_jazyk()
    novy_beh()

    prepni_na_editor()
    otvorena_zalozka()
    zachovaj_vyber()
    zobraz_prepinac()
    # vykresli sa len otvorena zalozka (on_change="rerun" -> `.open`); inak by kazdy beh kreslil vsetky
    zalozka_convert, zalozka_hladanie, zalozka_porovnanie, zalozka_editor_yaml, zalozka_kontrolna, zalozka_novy_yaml = st.tabs(
        [t(zalozka) for zalozka in ZALOZKY], key=KLUC_ZALOZIEK, on_change="rerun")

    if zalozka_convert.open:
        with zalozka_convert:
            zalozka_konverzia(yaml_path.parent)

    if zalozka_hladanie.open:
        with zalozka_hladanie:
            zobraz_hladanie(yaml_path)

    if zalozka_porovnanie.open:
        with zalozka_porovnanie:
            studia = nacitaj_studia(yaml_path)
            podla_suboru = studia_podla_suboru(studia)
            # studium sa vybera v dvoch krokoch (subor, podobor v nom); medzi studiami je medzera
            prve, _, druhe = st.columns([6, 1, 6])
            vyber_studia(podla_suboru, "a", prve, (t("Štúdium 1 — súbor"), t("Štúdium 1 — podobor")))
            vyber_studia(podla_suboru, "b", druhe, (t("Štúdium 2 — súbor"), t("Štúdium 2 — podobor")))
            sposoby = {sposob: t(sposob) for sposob in (SPOLOCNE, NAJPODOBNEJSI)}
            sposob, tlacidlo = st.columns([3, 1], vertical_alignment="bottom")
            sposob.radio(t("Spôsob porovnania"), list(sposoby), key="sposob_porovnania", format_func=sposoby.get,
                         horizontal=True, help=t("Najpodobnejší priechod vyberá z volieb predmety, ktoré sa dajú "
                         "zapísať v oboch štúdiách, do spoločného zoznamu a voľby o ne zníži."))
            tlacidlo.button(t("POROVNAJ"), key="porovnaj_studia", on_click=spusti,
                            args=("vystup_porovnanie", "Porovnanie štúdií", porovnaj), width="stretch")
            zobraz_historiu("porovnanie")

    if zalozka_editor_yaml.open:
        with zalozka_editor_yaml:
            zalozka_editor(yaml_path)

    if zalozka_kontrolna.open:
        with zalozka_kontrolna:
            zalozka_kontrola(yaml_path)

    if zalozka_novy_yaml.open:
        with zalozka_novy_yaml:
            zalozka_novy(sablony_path, yaml_path)

    prepni(nova_generacia)


if st.runtime.exists():
    
    main()
else:
    sys.argv = ["streamlit", "run", sys.argv[0], "--server.headless=false"]
    sys.exit(cli.main())