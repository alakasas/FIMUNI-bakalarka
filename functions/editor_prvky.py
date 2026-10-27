"""Streamlit prvky na upravu zoznamu predmetov a poloziek bloku (volba, text, odkaz).

Kazdy prvok si drzi svoj povodny stav ("zaklad") v session pod klucom a z neho a zo
stavu widgetov skladá aktualny vysledok pri kazdom behu. Strukturalna zmena (pridanie
predmetu, zmazanie polozky) zaklad nahradi aktualnym stavom a zmeni verziu klucov,
aby sa stare stavy widgetov k novym datam uz nepriradili.
"""
import copy
import re

import pandas as pd
import streamlit as st

from .editor_predmety import (STLPCE, predmety_bloku, do_riadku, zloz_blok, pridaj_predmet, presun,
                              volba_do_polozky, text_do_polozky, nepredmety, _prazdne)
from .yaml_to_json import rozober, SKIPBASE

# stlpce len na citanie, plnene z xml
XML_STLPCE = ["pravidelnosť (XML)"]
# `nobase` v YAMLe - v editore sa ukazuje ako "len do rozvrhu"
POPIS_NOBASE = ("Vkladať len do rozvrhu (v YAMLe `nobase`): položka nebude v zozname povinných predmetov, "
                "iba v pláne podľa rozvrhu `sem` — bez neho by v katalógu nebola nikde.")
# pozicia predmetu v celom zozname (od 1) - prepisanim sa predmet presunie
PORADIE = "#"


def _pridaj_predmet(kl, kluc_vyberu):
    kod = st.session_state.get(kluc_vyberu)
    if not kod:
        return
    stav = st.session_state[f"ez::{kl}"]
    stav["zaklad"] = pridaj_predmet(stav["aktualny"], str(kod).strip())
    stav["ver"] += 1
    st.session_state[kluc_vyberu] = None


def _zadane_ine_nez_xml(index, riadky, navrhy, pocet):
    """Oranzovym textom vypise predmety, ktorych kredity / ukoncenie su zadane a nie su hodnotou z xml.

    Bunky upravitelneho stlpca sa farbit nedaju, preto je to zoznam pod tabulkou.
    """
    riadky_textu = []
    for i, riadok in zip(index, riadky):
        navrh = navrhy[i] if i < pocet else ("", "", "")
        casti = [f"{nazov} {riadok[stlpec]} (doporučené {navrh[poradie] or '—'})"
                 for stlpec, nazov, poradie in (("credits", "kredity", 0), ("completion", "ukončenie", 1))
                 if riadok[stlpec]]
        if casti:
            kod = re.sub(r"([*_\\[\]`])", r"\\\1", str(riadok["kod"]))
            popis = ", ".join(casti).replace("[", "\\[").replace("]", "\\]")
            riadky_textu.append(f"- :orange[**{kod}**: {popis}]")
    if riadky_textu:
        st.markdown("\n".join([":orange[**Iné než doporučené:**]", *riadky_textu]))


def _markdown_kod(kod) -> str:
    return re.sub(r"([*_\\[\]`])", r"\\\1", str(kod))


def _problemy_semestrov(riadky, kontrola_sem):
    """Cerveny zoznam predmetov, ktorych `sem` nesedi s pravidelnostou (vazny problem)."""
    problemy = [(riadok["kod"], kontrola_sem(riadok["kod"], riadok["sem"]))
                for riadok in riadky if riadok["sem"] and str(riadok["kod"]).strip()]
    problemy = [f"- :red[**{_markdown_kod(kod)}**: {text}]" for kod, text in problemy if text]
    if problemy:
        st.markdown("\n".join([":red[**Semester nesedí s pravidelnosťou:**]", *problemy]))


def edituj_zoznam(kl, zaklad, moznosti, z_xml=None, kontrola_sem=None, kl_vyberu=None):
    """Tabulka predmetov zoznamu + vyber predmetu na pridanie; vrati upraveny zoznam.

    Polozky, ktore nie su predmety (volby, texty, odkazy), v nom ostavaju, kde su.
    `z_xml(kod)` dava (doporucene kredity, doporucene ukoncenie, pravidelnost) z xml: prve dve sa
    ukazu v prazdnych bunkach `credits` / `completion` (da sa prepisat; nezmenene sa nezapisu),
    pravidelnost je stlpec len na citanie. `kontrola_sem(kod, sem)` dava text problemu, ked `sem`
    nesedi s pravidelnostou predmetu (cerveny zoznam pod tabulkou).
    `kl_vyberu` je kluc vyberu predmetu na pridanie, ktory sa pri strukturalnej zmene bloku nemeni
    (bez neho `kl`): vyber nesie vsetky predmety z xml (~1 MB) a s novym klucom by ho Streamlit
    poslal a prehliadac vykreslil znova - pri kazdom pridani volby ci textu za kazdy zoznam v bloku.
    """
    stav = st.session_state.setdefault(f"ez::{kl}", {"zaklad": copy.deepcopy(list(zaklad or [])), "ver": 0})
    zaklad = stav["zaklad"]
    pocet = len(predmety_bloku(zaklad))
    df = pd.DataFrame([do_riadku(p) for _, p in predmety_bloku(zaklad)], columns=STLPCE)
    # prazdna bunka je prazdny retazec, nie None - po napisani a zmazani textu by sa inak lisila od povodnej
    textove = [s for s in STLPCE if s != "nobase"]
    df[textove] = df[textove].astype(object).where(df[textove].notna(), "")

    # prazdne `credits` a `completion` ukazu doporucenu hodnotu z xml; kym ju clovek nezmeni, v YAMLi ostanu prazdne
    navrhy = [z_xml(kod) if z_xml else ("", "", "") for kod in df["kod"]]
    zobrazene = df.copy()
    for stlpec, poradie in (("credits", 0), ("completion", 1)):
        zobrazene[stlpec] = [navrh[poradie] if not hodnota else hodnota
                             for navrh, hodnota in zip(navrhy, df[stlpec])]
    if z_xml:
        zobrazene["pravidelnosť (XML)"] = [navrh[2] for navrh in navrhy]
    zobrazene.insert(0, PORADIE, [i + 1 for i, _ in predmety_bloku(zaklad)])
    upravene = st.data_editor(
        zobrazene, num_rows="delete", hide_index=True, width="stretch",
        key=f"tabulka::{kl}::{stav['ver']}",
        disabled=XML_STLPCE if z_xml else False,
        column_config={
            PORADIE: st.column_config.NumberColumn(PORADIE, min_value=1, max_value=max(len(zaklad), 1), step=1,
                                                   format="%d", help="Pozícia v zozname; prepíš ju a predmet sa presunie"),
            "kod": st.column_config.TextColumn("kód", required=True),
            "p": st.column_config.SelectboxColumn("p", options=["Z", "P"]),
            "nobase": st.column_config.CheckboxColumn("len do rozvrhu", help=POPIS_NOBASE),
        })
    riadky = upravene.to_dict("records")
    for i, riadok in zip(upravene.index, riadky):
        if i < pocet:
            for stlpec, poradie in (("credits", 0), ("completion", 1)):
                if not df[stlpec][i] and str(riadok[stlpec]) == navrhy[i][poradie]:
                    riadok[stlpec] = ""  # nezmenena doporucena hodnota sa nezapisuje
    if z_xml:
        _zadane_ine_nez_xml(upravene.index, riadky, navrhy, pocet)
    if kontrola_sem:
        _problemy_semestrov(riadky, kontrola_sem)
    nove = [(i if i < pocet else None, riadok) for i, riadok in zip(upravene.index, riadky)]
    novy = zloz_blok(zaklad, nove)
    stav["aktualny"] = novy  # rovnaky objekt ako vysledok - dopisu sa don aj upravy poloziek

    # presun alebo zmazanie predmetu zmeni cisla v stlpci `#` - tabulka sa nacita znova
    pozicie = iter(i for i, _ in predmety_bloku(novy))
    ciele = {}
    for i, riadok in zip(upravene.index, riadky):
        if _prazdne(riadok.get("kod")):
            continue  # z prazdneho riadku polozka nevznikla
        pozicia = next(pozicie)
        if i < pocet and not _prazdne(riadok[PORADIE]) and int(riadok[PORADIE]) != zobrazene[PORADIE][i]:
            ciele[pozicia] = int(riadok[PORADIE]) - 1
    if ciele or len(upravene) < pocet:
        stav["zaklad"] = presun(novy, ciele)
        stav["ver"] += 1
        st.rerun()

    kluc_vyberu = f"pridaj::{kl_vyberu or kl}"
    stav["kluc_vyberu"] = kluc_vyberu
    vyber, tlacidlo = st.columns([5, 1], vertical_alignment="bottom")
    vyber.selectbox("Pridať predmet (kód alebo názov)", list(moznosti), index=None, key=kluc_vyberu,
                    accept_new_options=True, format_func=lambda k: moznosti.get(k, k))
    tlacidlo.button("Pridať", key=f"tlacidlo::{kl}", width="stretch",
                    on_click=_pridaj_predmet, args=(kl, kluc_vyberu))
    return novy


def _text(hodnota) -> str:
    return "" if hodnota is None else str(hodnota)


def _zmen_zoznam(kl, uprava):
    """Strukturalna zmena zoznamu volby (`uprava(zoznam)`): aktualny stav sa stane zakladom."""
    stav = st.session_state[f"ez::{kl}"]
    zoznam = copy.deepcopy(stav["aktualny"])
    uprava(zoznam)
    stav["zaklad"] = zoznam
    stav["ver"] += 1


def _odkazy_v_zozname(kl, zoznam):
    """Odkazy `{choice: x}` vnutri zoznamu volby: pole na nazov, 🗑 a tlacidlo na pridanie."""
    stav = st.session_state[f"ez::{kl}"]
    for pozicia, polozka in nepredmety(zoznam):
        if rozober(polozka)[0] != "odkaz":
            continue
        pole, zmaz = st.columns([12, 1], vertical_alignment="bottom")
        nazov = pole.text_input("odkaz na voľbu", value=_text(rozober(polozka)[1]),
                                key=f"{kl}::odkaz{pozicia}::{stav['ver']}")
        zoznam[pozicia] = {"choice": nazov}
        zmaz.button("🗑", key=f"{kl}::zmaz{pozicia}::{stav['ver']}", help="Zmazať odkaz",
                    on_click=_zmen_zoznam, args=(kl, lambda z, i=pozicia: z.pop(i)))
    st.button("＋ Odkaz na voľbu", key=f"{kl}::novy_odkaz::{stav['ver']}",
              on_click=_zmen_zoznam, args=(kl, lambda z: z.append({"choice": ""})))


def edituj_polozku(kl, polozka, moznosti, z_xml=None, kontrola_sem=None, kl_vyberu=None):
    """Editor jednej polozky, ktora nie je predmet; vrati jej upravenu podobu (`kl_vyberu` ako v `edituj_zoznam`)."""
    if polozka == SKIPBASE:
        st.markdown("**SKIPBASE** — špecializácia nepoužíva predmety z `base`")
        return polozka

    druh, nazov, udaje = rozober(polozka)

    if druh == "text":
        st.markdown("**Text**")
        cz = st.text_area("textCZ", value=_text(udaje.get("textCZ")), key=f"{kl}::cz", height=68)
        en = st.text_area("textEN", value=_text(udaje.get("textEN")), key=f"{kl}::en", height=68)
        return text_do_polozky(polozka, cz, en)

    if druh == "odkaz":
        st.markdown("**Odkaz na voľbu**")
        cieľ = st.text_input("názov voľby", value=_text(nazov), key=f"{kl}::odkaz")
        return {"choice": cieľ}

    # volba
    st.markdown("**Voľba**")
    # nazov a type su kratke (`lang`, `0:3`), sem byva dlhy (`4,5,6/3,3,3`, `dev:2 ops:1`)
    c1, c2, c3, c4, c5, c6, c7 = st.columns([2, 1.5, 3, 1, 3, 3, 1], vertical_alignment="bottom")
    novy_nazov = c1.text_input("názov", value=_text(nazov), key=f"{kl}::nazov").strip() or nazov
    hodnoty = {
        "type": c2.text_input("type (počet:kredity)", value=_text(udaje.get("type")), key=f"{kl}::type"),
        "sem": c3.text_input("sem", value=_text(udaje.get("sem")), key=f"{kl}::sem"),
        "credits": c4.text_input("credits", value=_text(udaje.get("credits")), key=f"{kl}::credits"),
        "refnCZ": c5.text_input("refnCZ", value=_text(udaje.get("refnCZ")), key=f"{kl}::refncz"),
        "refnEN": c6.text_input("refnEN", value=_text(udaje.get("refnEN")), key=f"{kl}::refnen"),
        "nobase": c7.checkbox("len do rozvrhu", value=bool(udaje.get("nobase")), key=f"{kl}::nobase",
                              help=POPIS_NOBASE),
    }

    zoznam = edituj_zoznam(f"{kl}::list", udaje.get("list"), moznosti, z_xml, kontrola_sem,
                           f"{kl_vyberu}::list" if kl_vyberu else None)
    _odkazy_v_zozname(f"{kl}::list", zoznam)
    return volba_do_polozky(novy_nazov, udaje, hodnoty, zoznam)
