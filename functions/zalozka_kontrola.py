"""Zalozka Kontrola: tie iste kontroly ako pri ulozeni, pre vybrane (alebo vsetky) YAMLy bez zmien.

Ktore druhy zisteni sa ukazuju, sa vybera checkboxmi; kontroluje sa vzdy vsetko, filtruje sa
az vypis - prepnutie checkboxu netreba kontrolu spustat znova.
"""
from pathlib import Path
import yaml
import streamlit as st

from .editor_yaml import _slovniky
from .kontroly import (yaml_subory, kontrola_struktury, kontrola_obsahu, kontrola_upozorneni,
                       DRUHY_STRUKTURY, DRUHY_OBSAHU, DRUHY_UPOZORNENI)

# predpona klucov checkboxov (main.py ich zachovava pri prepnuti zalozky)
KLUC_DRUHU = "kontrola_druh::"


def skontroluj_subor(subor: Path, slovniky) -> dict:
    """{"struktura": [...], "obsah": [...], "upozornenia": [...], "xml": bool} - ako ukladanie suboru bez zmien,
    navyse upozornenia."""
    text = subor.read_text(encoding="utf-8")
    struktura = kontrola_struktury(text)
    if struktura:  # obsah sa kontroluje az nad platnou strukturou
        return {"struktura": struktura, "obsah": [], "upozornenia": [], "xml": True}
    if not slovniky:
        return {"struktura": [], "obsah": [], "upozornenia": [], "xml": False}
    program = yaml.safe_load(text)
    return {"struktura": [], "obsah": kontrola_obsahu(program, slovniky),
            "upozornenia": kontrola_upozorneni(program, slovniky), "xml": True}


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


def _vyber_druhov() -> set[str]:
    """Checkboxy pre kazdy druh zistenia; chyby su predvolene zapnute, upozornenia vypnute."""
    skupiny = [("Štruktúra", DRUHY_STRUKTURY, True), ("Obsah", DRUHY_OBSAHU, True),
               ("Upozornenia", DRUHY_UPOZORNENI, False)]
    with st.expander("Čo kontrolovať"):
        for (nazov, druhy, predvolene), stlpec in zip(skupiny, st.columns(len(skupiny))):
            stlpec.markdown(f"**{nazov}**")
            for druh, popis in druhy.items():
                # predvolena hodnota cez session, nie `value=` - kluc sa do session zapisuje aj v main.py
                st.session_state.setdefault(KLUC_DRUHU + druh, predvolene)
                stlpec.checkbox(popis, key=KLUC_DRUHU + druh)
    return {druh for _, druhy, _ in skupiny for druh in druhy if st.session_state[KLUC_DRUHU + druh]}


def _zobraz(vysledky: dict, zapnute: set[str]):
    def viditelne(zoznam):
        return [z for z in zoznam if getattr(z, "druh", None) in zapnute]

    vsetky = sum(len(v[k]) for v in vysledky.values() for k in ("struktura", "obsah", "upozornenia"))
    pocty = {nazov: (len(viditelne(v["struktura"])) + len(viditelne(v["obsah"])), len(viditelne(v["upozornenia"])))
             for nazov, v in vysledky.items()}
    chyby = sum(c for c, _ in pocty.values())
    upozornenia = sum(u for _, u in pocty.values())
    problemove = sum(1 for c, _ in pocty.values() if c)
    skryte = vsetky - chyby - upozornenia
    (st.error if problemove else st.success)(
        f"Skontrolované: {len(vysledky)} · s chybami: {problemove} · chýb spolu: {chyby}"
        + (f" · upozornení: {upozornenia}" if upozornenia else "") + (f" · skrytých: {skryte}" if skryte else ""))
    if vysledky and not all(v["xml"] for v in vysledky.values()):
        st.warning("XML so zoznamom predmetov sa nepodarilo načítať — obsah sa nekontroloval.")
    for nazov, v in vysledky.items():
        pocet_chyb, pocet_upozorneni = pocty[nazov]
        ikona = "❌" if pocet_chyb else "⚠️" if pocet_upozorneni else "✅"
        spolu = pocet_chyb + pocet_upozorneni
        with st.expander(f"{ikona} {nazov}" + (f" ({spolu})" if spolu else ""), expanded=bool(spolu)):
            struktura, obsah, upozornenia_suboru = (viditelne(v[k]) for k in ("struktura", "obsah", "upozornenia"))
            if struktura:
                st.error("**Štruktúra:** YAML nie je v poriadku (obsah sa preto nekontroloval)")
                st.code("\n".join(struktura), language=None)
            elif v["struktura"]:
                st.caption("Štruktúra má skryté chyby, obsah sa preto nekontroloval.")
            if obsah:
                st.warning(f"**Obsah** ({len(obsah)})")
                st.code("\n".join(obsah), language=None)
            if upozornenia_suboru:
                st.info(f"**Upozornenia** ({len(upozornenia_suboru)})")
                st.code("\n".join(upozornenia_suboru), language=None)
            if not spolu and not v["struktura"]:
                st.caption("Bez zistení.")


def zalozka_kontrola(yaml_dir: Path):
    subory = yaml_subory(yaml_dir)
    vybrane = st.multiselect("YAML na kontrolu (nič nevybrané = všetky)", subory, key="kontrola_subory",
                             format_func=lambda s: str(s.relative_to(yaml_dir)))
    zapnute = _vyber_druhov()
    popis = f"Skontrolovať vybrané ({len(vybrane)})" if vybrane else "Skontrolovať všetky"
    if st.button(popis, key="kontrola_spusti", type="primary"):
        _skontroluj(yaml_dir, vybrane)
    if "kontrola_vysledky" in st.session_state:
        _zobraz(st.session_state["kontrola_vysledky"], zapnute)
