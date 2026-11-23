"""Zalozka Kontrola: tie iste kontroly ako pri ulozeni, pre vybrane (alebo vsetky) YAMLy bez zmien.

Ktore druhy zisteni sa ukazuju, sa vybera checkboxmi; kontroluje sa vzdy vsetko, filtruje sa
az vypis - prepnutie checkboxu netreba kontrolu spustat znova.
"""
from pathlib import Path
import yaml
import streamlit as st

from .editor_yaml import _slovniky
from .jazyk import preloz, preloz_vsetky, t
from .kontroly import (yaml_subory, kontrola_nazvov, kontrola_struktury, kontrola_obsahu, kontrola_upozorneni,
                       only_warning_struktury, only_warning_obsahu, DRUHY_STRUKTURY, DRUHY_OBSAHU, DRUHY_UPOZORNENI)
from .oznacenie import oznac_chyby, odznac_vsetko, novy_text
from .ulozenie import rozdiel, zapis, NepodporovanaZmena

# predpona klucov checkboxov (main.py ich zachovava pri prepnuti zalozky)
KLUC_DRUHU = "kontrola_druh::"
# checkbox pre zistenia poloziek s `only_warning` (na rozdiel od ostatnych upozorneni predvolene zapnuty)
ONLY_WARNING = "only_warning"
POPIS_ONLY_WARNING = "položky s only warning"


def skontroluj_subor(subor: Path, slovniky, ine_chyby=()) -> dict:
    """{"struktura": [...], "obsah": [...], "upozornenia": [...], "only_warning": [...], "xml": bool} - ako
    ukladanie suboru bez zmien, navyse upozornenia a zistenia poloziek s `only_warning`.

    `ine_chyby` = chyby suboru, ktore nevyplyvaju z jeho textu (rovnaky nazov ako iny subor); ako v CI
    (`viable_yaml.py`) patria k strukture, obsah sa potom nekontroluje."""
    text = subor.read_text(encoding="utf-8")
    struktura = list(ine_chyby) + kontrola_struktury(text)
    if struktura:  # obsah sa kontroluje az nad platnou strukturou
        return {"struktura": struktura, "obsah": [], "upozornenia": [], "only_warning": [], "xml": True}
    only_warning = only_warning_struktury(text)
    if not slovniky:
        return {"struktura": [], "obsah": [], "upozornenia": [], "only_warning": only_warning, "xml": False}
    program = yaml.safe_load(text)
    return {"struktura": [], "obsah": kontrola_obsahu(program, slovniky),
            "upozornenia": kontrola_upozorneni(program, slovniky),
            "only_warning": only_warning + only_warning_obsahu(program, slovniky), "xml": True}


def _skontroluj(yaml_dir: Path, vybrane: list[Path]):
    slovniky = _slovniky()
    subory = vybrane or yaml_subory(yaml_dir)
    rovnake_nazvy = kontrola_nazvov(yaml_subory(yaml_dir), yaml_dir)  # aj voci suborom, ktore nie su vybrane
    vysledky = {}
    postup = st.progress(0.0)
    for i, subor in enumerate(subory, 1):
        postup.progress(i / len(subory), text=subor.name)
        vysledky[str(subor.relative_to(yaml_dir))] = skontroluj_subor(subor, slovniky, rovnake_nazvy.get(subor, ()))
    postup.empty()
    st.session_state["kontrola_vysledky"] = vysledky


def _vyber_druhov() -> set[str]:
    """Checkboxy pre kazdy druh zistenia; chyby a only warning su predvolene zapnute, ostatne upozornenia vypnute."""
    skupiny = [(t("Štruktúra"), DRUHY_STRUKTURY, True), (t("Obsah"), DRUHY_OBSAHU, True),
               (t("Upozornenia"), {ONLY_WARNING: POPIS_ONLY_WARNING, **DRUHY_UPOZORNENI}, False)]
    with st.expander(t("Čo kontrolovať")):
        for (nazov, druhy, predvolene), stlpec in zip(skupiny, st.columns(len(skupiny))):
            stlpec.markdown(f"**{nazov}**")
            for druh, popis in druhy.items():
                # predvolena hodnota cez session, nie `value=` - kluc sa do session zapisuje aj v main.py
                st.session_state.setdefault(KLUC_DRUHU + druh, predvolene or druh == ONLY_WARNING)
                stlpec.checkbox(t(popis), key=KLUC_DRUHU + druh)
    return {druh for _, druhy, _ in skupiny for druh in druhy if st.session_state[KLUC_DRUHU + druh]}


def _zobraz(vysledky: dict, zapnute: set[str]):
    def viditelne(zoznam):
        return [z for z in zoznam if getattr(z, "druh", None) in zapnute]

    def upozornenia_suboru(v):
        """Ostatne upozornenia a zistenia poloziek s `only_warning` (tie maju vlastny checkbox, nie podla druhu)."""
        only_warning = v.get("only_warning", []) if ONLY_WARNING in zapnute else []
        return viditelne(v["upozornenia"]) + [f"{preloz(z)} (only warning)" for z in only_warning]

    kluce = ("struktura", "obsah", "upozornenia", "only_warning")
    vsetky = sum(len(v.get(k, [])) for v in vysledky.values() for k in kluce)
    pocty = {nazov: (len(viditelne(v["struktura"])) + len(viditelne(v["obsah"])), len(upozornenia_suboru(v)))
             for nazov, v in vysledky.items()}
    chyby = sum(c for c, _ in pocty.values())
    upozornenia = sum(u for _, u in pocty.values())
    problemove = sum(1 for c, _ in pocty.values() if c)
    skryte = vsetky - chyby - upozornenia
    (st.error if problemove else st.success)(
        t("Skontrolované: {pocet} · s chybami: {problemove} · chýb spolu: {chyby}", pocet=len(vysledky),
          problemove=problemove, chyby=chyby)
        + (t(" · upozornení: {pocet}", pocet=upozornenia) if upozornenia else "")
        + (t(" · skrytých: {pocet}", pocet=skryte) if skryte else ""))
    if vysledky and not all(v["xml"] for v in vysledky.values()):
        st.warning(t("XML so zoznamom predmetov sa nepodarilo načítať — obsah sa nekontroloval."))
    for nazov, v in vysledky.items():
        pocet_chyb, pocet_upozorneni = pocty[nazov]
        ikona = "❌" if pocet_chyb else "⚠️" if pocet_upozorneni else "✅"
        spolu = pocet_chyb + pocet_upozorneni
        with st.expander(f"{ikona} {nazov}" + (f" ({spolu})" if spolu else ""), expanded=bool(spolu)):
            struktura, obsah = viditelne(v["struktura"]), viditelne(v["obsah"])
            upozornenia = upozornenia_suboru(v)
            if struktura:
                st.error(t("**Štruktúra:** YAML nie je v poriadku (obsah sa preto nekontroloval)"))
                st.code("\n".join(preloz_vsetky(struktura)), language=None)
            elif v["struktura"]:
                st.caption(t("Štruktúra má skryté chyby, obsah sa preto nekontroloval."))
            if obsah:
                st.warning(t("**Obsah** ({pocet})", pocet=len(obsah)))
                st.code("\n".join(preloz_vsetky(obsah)), language=None)
            if upozornenia:
                st.info(t("**Upozornenia** ({pocet})", pocet=len(upozornenia)))
                st.code("\n".join(preloz_vsetky(upozornenia)), language=None)
            if not spolu and not v["struktura"]:
                st.caption(t("Bez zistení."))


KLUC_HROMADNE = "kontrola_hromadne"


def _priprav_hromadne(yaml_dir: Path, subory: list[Path], zapnute: set[str], oznacit: bool):
    """Navrh zmien pre vsetky subory (zatial sa nic nezapisuje): oznacit chyby zapnutych druhov, alebo
    zrusit vsetky `only_warning`. Ulozi ho do session, potvrdzuje sa v `_zobraz_hromadne`."""
    slovniky = _slovniky()
    druhy = zapnute & (set(DRUHY_STRUKTURY) | set(DRUHY_OBSAHU))  # upozornenia nie su chyby, nic nezastavia
    navrh, zostali, chyby = {}, {}, []
    for subor in subory:
        nazov = str(subor.relative_to(yaml_dir))
        text = subor.read_text(encoding="utf-8")
        try:
            program = yaml.safe_load(text)
            if not isinstance(program, dict):
                continue  # neplatny YAML - nie je v nom co oznacit, Kontrola ho hlasi
            if oznacit:
                program, pocet, ostali = oznac_chyby(program, slovniky, druhy)
                if ostali:
                    zostali[nazov] = ostali
            else:
                pocet = odznac_vsetko(program)
            if pocet:
                navrh[nazov] = {"subor": subor, "text": text, "novy": novy_text(text, program), "pocet": pocet}
        except (NepodporovanaZmena, AssertionError, yaml.YAMLError) as chyba:
            chyby.append(f"{nazov}: {chyba}")
    st.session_state[KLUC_HROMADNE] = {"oznacit": oznacit, "navrh": navrh, "zostali": zostali, "chyby": chyby,
                                       "subory": subory}


def _zapis_hromadne(yaml_dir: Path):
    hromadne = st.session_state.pop(KLUC_HROMADNE)
    zapisane, zmenene = [], []
    for nazov, zmena in hromadne["navrh"].items():
        subor = zmena["subor"]
        if subor.read_text(encoding="utf-8") != zmena["text"]:
            zmenene.append(nazov)  # medzitym ho niekto upravil - navrh by prepisal jeho zmeny
            continue
        zapis(subor, zmena["novy"])
        zapisane.append(nazov)
        # neupraveny stav v editore sa nacita znova; rozpracovany ostane (editor pri ulozeni ohlasi zmenu na disku)
        kluc_stavu = f"editor_stav::{subor}"
        stav = st.session_state.get(kluc_stavu)
        if stav and stav["dict"] == stav["povodny"]:
            st.session_state[f"editor_gen::{subor}"] = stav["gen"] + 1
            del st.session_state[kluc_stavu]
    _skontroluj(yaml_dir, hromadne["subory"])
    st.session_state["kontrola_hromadne_vysledok"] = (zapisane, zmenene)


def _zobraz_hromadne(yaml_dir: Path):
    hromadne = st.session_state[KLUC_HROMADNE]
    navrh = hromadne["navrh"]
    oznacit = hromadne["oznacit"]
    pocet = sum(z["pocet"] for z in navrh.values())
    with st.container(border=True):
        if navrh:
            nadpis = t("Návrh: označiť ako only warning") if oznacit else t("Návrh: zrušiť only warning")
            st.warning(f"**{nadpis}** — " + t("položiek: {pocet}, súborov: {subory}. Zatiaľ sa nič nezapísalo.",
                                              pocet=pocet, subory=len(navrh)))
            for nazov, zmena in navrh.items():
                with st.expander(f"{nazov} ({zmena['pocet']})"):
                    st.code(rozdiel(zmena["text"], zmena["novy"]), language="diff")
        else:
            st.info(t("Nie je čo označiť ako only warning.") if oznacit else t("Nie je čo zrušiť."))
        if hromadne["zostali"]:
            spolu = sum(len(z) for z in hromadne["zostali"].values())
            st.error(t("**Neoznačiteľné chyby** ({pocet}) — chyby celého programu, odkaz alebo text priamo v bloku, "
                       "chyba, na ktorej padá generátor; ostanú chybami", pocet=spolu))
            st.code("\n".join(f"{n}: {preloz(z)}" for n, zoznam in hromadne["zostali"].items() for z in zoznam),
                    language=None)
        if hromadne["chyby"]:
            st.error(t("Tieto súbory sa nedajú upraviť:"))
            st.code("\n".join(hromadne["chyby"]), language=None)
        potvrdit, zrusit = st.columns(2)
        if navrh and potvrdit.button(t("Zapísať (súborov: {pocet})", pocet=len(navrh)), key="kontrola_hromadne_zapis", type="primary",
                                     width="stretch"):
            _zapis_hromadne(yaml_dir)
            st.rerun()
        if zrusit.button(t("Zrušiť") if navrh else t("Zavrieť"), key="kontrola_hromadne_zrus", width="stretch"):
            del st.session_state[KLUC_HROMADNE]
            st.rerun()


def zalozka_kontrola(yaml_dir: Path):
    subory = yaml_subory(yaml_dir)
    vybrane = st.multiselect(t("YAML na kontrolu (nič nevybrané = všetky)"), subory, key="kontrola_subory",
                             placeholder=t("Vyber možnosti"),
                             format_func=lambda s: str(s.relative_to(yaml_dir)))
    zapnute = _vyber_druhov()
    popis = t("Skontrolovať vybrané ({pocet})", pocet=len(vybrane)) if vybrane else t("Skontrolovať všetky")
    spusti, oznac, odznac = st.columns([2, 2, 2])
    if spusti.button(popis, key="kontrola_spusti", type="primary", width="stretch"):
        _skontroluj(yaml_dir, vybrane)
    ciel = vybrane or subory
    if oznac.button(t("Označiť chyby ako only warning"), key="kontrola_oznac", width="stretch",
                    help=t("Každej položke s chybou zapnutého druhu (checkboxy v „Čo kontrolovať“) vo vybraných "
                           "súboroch pridá `only_warning: true`. Najprv ukáže návrh zmien.")):
        _priprav_hromadne(yaml_dir, ciel, zapnute, True)
    if odznac.button(t("Zrušiť všetky only warning"), key="kontrola_odznac", width="stretch",
                     help=t("Vo vybraných súboroch odstráni `only_warning` zo všetkých predmetov a volieb. "
                            "Najprv ukáže návrh zmien.")):
        _priprav_hromadne(yaml_dir, ciel, zapnute, False)
    vysledok = st.session_state.pop("kontrola_hromadne_vysledok", None)
    if vysledok:
        zapisane, zmenene = vysledok
        if zapisane:
            st.success(t("Zapísané: {subory}", subory=", ".join(zapisane)))
        if zmenene:
            st.error(t("Nezapísané — súbor sa medzitým zmenil na disku: {subory}", subory=", ".join(zmenene)))
    if KLUC_HROMADNE in st.session_state:
        _zobraz_hromadne(yaml_dir)
    if "kontrola_vysledky" in st.session_state:
        _zobraz(st.session_state["kontrola_vysledky"], zapnute)
