"""Prepinac jazyka v aplikacii (streamlitova cast, pozri `jazyk.py`).

`KLUC_VYBERU` je volba cloveka, `KLUC_JAZYKA` jazyk, v ktorom sa prave kresli. Novy jazyk zacne platit az na
konci behu (`prepni`): popis prvku je sucastou jeho identity, takze prvky s novymi popismi su pre Streamlit ine
prvky a prisli by o hodnoty. Beh v starom jazyku este zachyti upravy, ktore prisli spolu s kliknutim.
"""
import streamlit as st
from streamlit.runtime.scriptrunner import get_script_run_ctx

from .jazyk import JAZYKY, PREDVOLENY, ZDROJOVY, nastav_zdroj

KLUC_VYBERU = "jazyk_vyber"
KLUC_JAZYKA = "jazyk"
PARAMETER_URL = "lang"  # jazyk prezije obnovenie stranky


def _jazyk_relacie() -> str:
    if get_script_run_ctx(suppress_warning=True) is None:  # mimo aplikacie (testy funkcii, skripty)
        return ZDROJOVY
    return st.session_state.get(KLUC_JAZYKA, PREDVOLENY)


def priprav_jazyk() -> None:
    """Na zaciatku kazdeho behu: jazyk z predosleho behu, pri prvom z adresy stranky."""
    nastav_zdroj(_jazyk_relacie)
    if KLUC_JAZYKA not in st.session_state:
        z_adresy = st.query_params.get(PARAMETER_URL)
        st.session_state[KLUC_JAZYKA] = z_adresy if z_adresy in JAZYKY else PREDVOLENY
    st.session_state.setdefault(KLUC_VYBERU, st.session_state[KLUC_JAZYKA])


def zobraz_prepinac() -> None:
    _, prepinac = st.columns([6, 1])
    prepinac.segmented_control("Jazyk / Language", list(JAZYKY), format_func=JAZYKY.get, key=KLUC_VYBERU,
                               required=True, label_visibility="collapsed", width="stretch")


def prepni(nova_generacia) -> None:
    """Na konci behu: ked si clovek vybral iny jazyk, zacne platit a aplikacia sa vykresli znova.

    `nova_generacia(stav)` zmeni kluce prvkov otvoreneho YAMLu v editore - nacitaju sa zo `stav["dict"]`,
    v ktorom su vsetky upravy.
    """
    vybrany = st.session_state[KLUC_VYBERU]
    if vybrany == st.session_state[KLUC_JAZYKA] or vybrany not in JAZYKY:
        return
    st.session_state[KLUC_JAZYKA] = vybrany
    st.query_params[PARAMETER_URL] = vybrany
    for kluc in list(st.session_state):
        if str(kluc).startswith("editor_stav::"):
            nova_generacia(st.session_state[kluc])
    st.rerun()
