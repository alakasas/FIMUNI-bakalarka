"""Zalozka Kontrola: tie iste kontroly ako pri ulozeni, pre vybrane (alebo vsetky) YAMLy bez zmien."""
from pathlib import Path
import yaml
import streamlit as st

from .editor_yaml import _slovniky
from .kontroly import yaml_subory, kontrola_struktury, kontrola_obsahu


def skontroluj_subor(subor: Path, slovniky) -> dict:
    """{"struktura": [...], "obsah": [...], "xml": bool} - rovnako ako ukladanie suboru bez zmien."""
    text = subor.read_text(encoding="utf-8")
    struktura = kontrola_struktury(text)
    if struktura:
        return {"struktura": struktura, "obsah": [], "xml": True}  # obsah sa kontroluje az nad platnou strukturou
    if not slovniky:
        return {"struktura": [], "obsah": [], "xml": False}
    return {"struktura": [], "obsah": kontrola_obsahu(yaml.safe_load(text), slovniky), "xml": True}


def _skontroluj(yaml_dir: Path, vybrane: list[Path]):
    slovniky = _slovniky()
    subory = vybrane or yaml_subory(yaml_dir)
    vysledky = {}
    postup = st.progress(0.0)
    for i, subor in enumerate(subory, 1):
        postup.progress(i / len(subory), text=subor.name)
        vysledky[str(subor.relative_to(yaml_dir))] = skontroluj_subor(subor, slovniky)
    postup.empty()
    st.session_state["kontrola_vysledky"] = vysledky


def _zobraz(vysledky: dict):
    problemove = sum(1 for v in vysledky.values() if v["struktura"] or v["obsah"])
    pocet = sum(len(v["struktura"]) + len(v["obsah"]) for v in vysledky.values())
    (st.error if problemove else st.success)(
        f"Skontrolované: {len(vysledky)} · so zisteniami: {problemove} · zistení spolu: {pocet}")
    if vysledky and not all(v["xml"] for v in vysledky.values()):
        st.warning("XML so zoznamom predmetov sa nepodarilo načítať — obsah sa nekontroloval.")
    for nazov, v in vysledky.items():
        chyby = len(v["struktura"]) + len(v["obsah"])
        with st.expander(f"{'❌' if chyby else '✅'} {nazov}" + (f" ({chyby})" if chyby else ""), expanded=bool(chyby)):
            if v["struktura"]:
                st.error("**Štruktúra:** YAML nie je v poriadku (obsah sa preto nekontroloval)")
                st.code("\n".join(v["struktura"]), language=None)
            if v["obsah"]:
                st.warning(f"**Obsah** ({len(v['obsah'])})")
                st.code("\n".join(v["obsah"]), language=None)
            if not chyby:
                st.caption("Bez zistení.")


def zalozka_kontrola(yaml_dir: Path):
    subory = yaml_subory(yaml_dir)
    vybrane = st.multiselect("YAML na kontrolu (nič nevybrané = všetky)", subory, key="kontrola_subory",
                             format_func=lambda s: str(s.relative_to(yaml_dir)))
    popis = f"Skontrolovať vybrané ({len(vybrane)})" if vybrane else "Skontrolovať všetky"
    if st.button(popis, key="kontrola_spusti", type="primary"):
        _skontroluj(yaml_dir, vybrane)
    if "kontrola_vysledky" in st.session_state:
        _zobraz(st.session_state["kontrola_vysledky"])
