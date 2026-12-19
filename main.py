import sys
from pathlib import Path
import logging
import streamlit as st
from streamlit.web import cli

from functions.editor_yaml import zalozka_editor, nova_generacia, novy_beh
from functions.jazyk import t
from functions.prepinac_jazyka import priprav_jazyk, prepni, zobraz_prepinac
from functions.zalozka_hladanie import zalozka_hladanie as zobraz_hladanie, KLUC_PREDMETU
from functions.zalozka_kontrola import zalozka_kontrola, KLUC_DRUHU
from functions.zalozka_novy import (zalozka_novy, otvorena_zalozka, prepni_na_editor, ZALOZKY, KLUC_ZALOZIEK,
                                    KLUC_NAZVU_NOVEHO, KLUC_PRIECINKA_NOVEHO)
from functions.zalozka_konverzia import zalozka_konverzia, KLUC_ZHODY, KLUCE_VYBERU
from functions.zalozka_porovnanie import zalozka_porovnanie, VYBERY as VYBERY_POROVNANIA

logging.getLogger("streamlit.runtime.scriptrunner_utils.script_run_context").setLevel(logging.ERROR)

yaml_path = Path(__file__).resolve().parent / "yaml"
sablony_path = Path(__file__).resolve().parent / "sablony_yaml"

# vyber vo widgetoch; widgety skrytej zalozky sa nevykresluju a Streamlit by ich hodnoty zahodil
ZACHOVANE = {KLUC_ZHODY, *KLUCE_VYBERU, KLUC_PREDMETU, *VYBERY_POROVNANIA,
             "editor_subor", "kontrola_subory", "novy_sablona"}


def zachovaj_vyber():
    """Priradenie do session prevezme hodnotu widgetu ako vlastnu - prezije beh, v ktorom sa widget nevykreslil."""
    for kluc in list(st.session_state):
        if kluc in ZACHOVANE or str(kluc).startswith(("expander::", KLUC_DRUHU, KLUC_PRIECINKA_NOVEHO, KLUC_NAZVU_NOVEHO)):
            st.session_state[kluc] = st.session_state[kluc]


def main():




    st.set_page_config(layout="wide")
    priprav_jazyk()
    novy_beh()

    prepni_na_editor()
    otvorena_zalozka()
    zachovaj_vyber()
    zobraz_prepinac()
    # vykresli sa len otvorena zalozka (on_change="rerun" -> `.open`); inak by kazdy beh kreslil vsetky
    zalozka_convert, zalozka_hladanie, zalozka_porovnanie_studii, zalozka_editor_yaml, zalozka_kontrolna, zalozka_novy_yaml = st.tabs(
        [t(zalozka) for zalozka in ZALOZKY], key=KLUC_ZALOZIEK, on_change="rerun")

    if zalozka_convert.open:
        with zalozka_convert:
            zalozka_konverzia(yaml_path.parent)

    if zalozka_hladanie.open:
        with zalozka_hladanie:
            zobraz_hladanie(yaml_path)

    if zalozka_porovnanie_studii.open:
        with zalozka_porovnanie_studii:
            zalozka_porovnanie(yaml_path)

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
    # len na tomto pocitaci: appka nema prihlasenie a zapisuje do YAMLov (aj `.streamlit/config.toml`)
    sys.argv = ["streamlit", "run", sys.argv[0], "--server.headless=false", "--server.address=127.0.0.1"]
    sys.exit(cli.main())
