"""Zalozka Porovnanie studii: vyber dvoch studii a farebny vypis toho, v com sa lisia.

**Jedno vybrane studium** (druhy vyber prazdny, alebo v oboch to iste) sa vypise samo: ten isty
vypis v jednom stlpci a bez farieb, teda prehlad studia. Kolko studii vypis ma, povie `hlavicka`.

Vypis dvoch studii ma dva stlpce - vlavo 1. studium, vpravo 2. - a dve sekcie: **Spolocne** (riadok je
jeden predmet v oboch studiach) a **Oddelene** (na riadku je polozka 1. studia aj polozka
2. studia, su to ale ine veci); za kazdou sekciou su kredity oboch stran. Spolocne je
neutralnou farbou, 1. studium oranzovou a 2. modrou - v spolocnej casti sa zvyraznia len
udaje, ktore nesedia (semester, ukoncenie, kredity, profil), v oddelenej je zafarbene vsetko.
Riadok spolocnej casti, v ktorom nieco nesedi, ma v lavom stlpci znacku - farebny udaj sa
v dlhom vypise lahko prehliadne.
Volba je oramovana sekcia s poziadavkou (`type`) a svojim semestrom v hlavicke a so zoznamom.
Polozka, ktora je len v plane (`nobase`), ma pri sebe poznamku "len do rozvrhu".

Strukturu vypisu, z ktorej sa HTML sklada, opisuje `porovnanie.py`.
"""
import html
from pathlib import Path

import streamlit as st

from .jazyk import preloz, sprava, t
from .porovnanie import (nacitaj_studia, najpodobnejsi_priechod, porovnaj, prehlad,
                         studia_podla_suboru)

# sposoby porovnania - hodnoty vyberu, ukazuju sa prelozene
SPOLOCNE = "Spoločné a samostatné"
NAJPODOBNEJSI = "Najpodobnejší priechod"

KLUC_VYSLEDKU = "vysledok_porovnania"
KLUC_SPOSOBU = "sposob_porovnania"
# vybery, ktore musia prezit beh bez vykreslenej zalozky (`ZACHOVANE` v `main.py`)
VYBERY = {KLUC_SPOSOBU, "subor_a", "studium_a", "subor_b", "studium_b"}

POMLCKA = "—"
# znacka v lavom stlpci pri riadku spolocnej casti, v ktorom nieco nesedi (`_lisi_sa`)
ZNACKA_ROZDIELU = "≠"
# riadok bez obsahu; vo volbe drzi miesto, aby jej zoznamy ostali v oboch stlpcoch zarovno
PRAZDNY = '<span class="pv-pr"><span class="pv-kod">&nbsp;</span></span>'

# farby: oranzova je 1. studium, modra 2.; obe su citatelne na svetlom aj tmavom pozadi,
# ostatne farby su zdedene z temy alebo prieshladne, takze tema sa riesit nemusi
_STYL = """<style>
.pv { font-size: .82rem; line-height: 1.6; }
.pv-m, .pv-m1 { display: grid; column-gap: .9rem; align-items: start; }
.pv-m { grid-template-columns: 4.6rem minmax(0, 1fr) minmax(0, 1fr); }
.pv-m1 { grid-template-columns: 4.6rem minmax(0, 46rem); }
.pv-pr { display: grid; grid-template-columns: minmax(0, 1fr) 4rem 4.4rem 3.4rem 3.4rem; column-gap: .4rem;
         white-space: nowrap; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }
.pv-pr > span { overflow: hidden; text-overflow: ellipsis; }
.pv-kr { text-align: right; }
.pv-sem { text-align: center; }
.pv-pf { text-align: center; }
.pv-lbl { text-align: right; opacity: .6; font-size: .72rem; }
.pv-znacka { font-size: .95rem; font-weight: 700; opacity: .9; }  /* znacka nema byt vybledla ako popis */
.pv-nadpis { grid-column: 1 / -1; margin: .7rem 0 .25rem; font-size: .7rem; letter-spacing: .09em;
             text-transform: uppercase; opacity: .55; border-bottom: 1px solid rgba(128, 128, 128, .3); }
.pv-nezname { font-weight: 400; font-size: .76rem; opacity: .75; }
.pv-nazov { font-weight: 700; font-size: .92rem; padding-bottom: .3rem; }
.pv-zahl { opacity: .45; font-size: .68rem; letter-spacing: .04em; text-transform: uppercase;
           border-bottom: 1px solid rgba(128, 128, 128, .2); padding-bottom: .15rem; }
.pv-za { opacity: .6; font-style: italic; margin-left: .5rem; }
.pv-text { display: block; opacity: .85; font-style: italic; }
.pv-nic { grid-column: 2 / -1; opacity: .5; font-style: italic; }
.pv-volba { display: block; border: 1px solid rgba(128, 128, 128, .4); border-radius: 6px;
            padding: .3rem .5rem .4rem; margin: .25rem 0; }
.pv-vhl { display: block; font-weight: 600; margin-bottom: .2rem; }
.pv-typ { font-weight: 400; opacity: .7; margin-left: .45rem; }
.pv-pozn { display: block; font-size: .74rem; font-style: italic; opacity: .7; margin-bottom: .15rem; }
.pv-sucet { font-weight: 700; font-size: .95rem; }
.pv-s1 .pv-d { color: #cf7000; background: rgba(207, 112, 0, .15); font-weight: 700; }
.pv-s2 .pv-d { color: #3273dc; background: rgba(50, 115, 220, .15); font-weight: 700; }
.pv-s1.pv-cela { color: #cf7000; }
.pv-s2.pv-cela { color: #3273dc; }
.pv-s1.pv-cela.pv-volba { border-color: rgba(207, 112, 0, .55); }
.pv-s2.pv-cela.pv-volba { border-color: rgba(50, 115, 220, .55); }
</style>"""


def _bezpecne(hodnota) -> str:
    return html.escape(str(hodnota))


def _zvyrazni(hodnota, odlisna: bool) -> str:
    """Udaj predmetu alebo volby; co sa medzi studiami lisi, dostane farbu svojej strany."""
    text = _bezpecne(POMLCKA if hodnota in (None, "") else hodnota)
    return f'<span class="pv-d">{text}</span>' if odlisna else text


def _bunka_predmetu(predmet: dict, odlisne: set, triedy: str) -> str:
    za = f'<span class="pv-za">{_bezpecne(preloz(predmet["za"]))}</span>' if predmet["za"] else ""
    za += _poznamka_planu(predmet)
    return (f'<span class="pv-pr {triedy}">'
            f'<span class="pv-kod">{_bezpecne(predmet["kod"])}{za}</span>'
            f'<span class="pv-sem">{_zvyrazni(predmet["sem"], "sem" in odlisne)}</span>'
            f'<span>{_zvyrazni(predmet["completion"], "completion" in odlisne)}</span>'
            f'<span class="pv-kr">{_zvyrazni(predmet["credits"], "credits" in odlisne)}</span>'
            f'<span class="pv-pf">{_zvyrazni(predmet["p"], "p" in odlisne)}</span></span>')


def _poznamka_planu(polozka: dict) -> str:
    """Polozka s `nobase` je len v plane - nie je medzi povinnymi predmetmi a (ked jej kredity
    nedava `sem`) nie je ani v sucte kreditov; v editore sa to nazyva rovnako."""
    return f'<span class="pv-za">{_bezpecne(t("len do rozvrhu"))}</span>' if polozka["nobase"] else ""


def _bunka_volby(riadok: dict, strana: str, triedy: str, oddelene: bool, jedno: bool) -> str:
    hlavicka = riadok[strana]
    poznamky = "".join(f'<span class="pv-pozn">{_bezpecne(preloz(p))}</span>' for p in hlavicka["poznamky"])
    # zoznam volby ma riadky v oboch stlpcoch zarovno, aj ked predmet ma len jedno studium
    zoznam = "".join(_bunka(vnoreny, strana, oddelene, jedno) for vnoreny in riadok["riadky"])
    # hodnota ide do prekladu uz ako HTML (`_zvyrazni` ju zaescapuje), aby si jazyk urcil poradie slov
    semester = (f'<span class="pv-typ">'
                f'{t("sem. {semester}", semester=_zvyrazni(hlavicka["sem"], "sem" in riadok["odlisne"]))}'
                f'</span>') if hlavicka["sem"] else ""
    return (f'<span class="pv-volba {triedy}">'
            f'<span class="pv-vhl">{_zvyrazni(hlavicka["nazov"], "nazov" in riadok["odlisne"])}'
            f'<span class="pv-typ">{_zvyrazni(hlavicka["type"], "type" in riadok["odlisne"])}</span>'
            f'{semester}{_poznamka_planu(hlavicka)}</span>'
            f'{poznamky}{zoznam}</span>')


def _bunka(riadok: dict, strana: str, oddelene: bool = False, jedno: bool = False) -> str:
    """Jedna strana riadku vypisu. V sekcii `oddelene` nie su strany porovnanim, ale dvoma
    samostatnymi polozkami - vtedy je kazda zafarbena cela. Prehlad jedneho studia (`jedno`)
    nie je porovnanim vobec, takze farbu strany nedostane."""
    obsah = riadok[strana]
    if obsah is None:
        return "<span></span>" if riadok["druh"] == "volba" else PRAZDNY
    triedy = "" if jedno else f"pv-s{1 if strana == 'a' else 2}"
    if not jedno and (oddelene or riadok["b" if strana == "a" else "a"] is None):
        triedy += " pv-cela"
    if riadok["druh"] == "volba":
        return _bunka_volby(riadok, strana, triedy, oddelene, jedno)
    if riadok["druh"] == "predmet":
        return _bunka_predmetu(obsah, riadok["odlisne"], triedy)
    if riadok["druh"] == "odkaz":
        popis = _bezpecne(t("volba {nazov}", nazov=obsah))
        return f'<span class="pv-pr {triedy}"><span class="pv-kod">{popis}</span></span>'
    return f'<span class="pv-text {triedy}">{_bezpecne(obsah)}</span>'


def _riadok_html(popis: str, bunky, trieda: str = "pv-lbl") -> str:
    return f'<span class="{trieda}">{popis}</span>' + "".join(bunky)


def _lisi_sa(riadok: dict) -> bool:
    """Nesedi v tomto riadku nieco? Iny udaj, polozka len v jednom studiu, alebo taky riadok
    v zozname volby - rozdiel vo volbe sa tak ukaze na jej riadku, kde je na nu miesto."""
    if riadok["odlisne"] or riadok["a"] is None or riadok["b"] is None:
        return True
    return any(_lisi_sa(vnoreny) for vnoreny in riadok.get("riadky") or [])


def _sekcia_html(riadky: list[dict], strany=("a", "b"), oddelene: bool = False) -> str:
    """Riadky sekcie; v spolocnej casti dostane riadok s rozdielom znacku v lavom stlpci
    (v oddelenej su rozdielom vsetky riadky a prehlad jedneho studia nema s cim porovnavat)."""
    if not riadky:
        return f'<span class="pv-lbl"></span><span class="pv-nic">{_bezpecne(t("(nic)"))}</span>'
    jedno = len(strany) == 1
    znacit = not oddelene and not jedno

    def riadok_html(riadok):
        bunky = [_bunka(riadok, strana, oddelene, jedno) for strana in strany]
        if znacit and _lisi_sa(riadok):
            return _riadok_html(ZNACKA_ROZDIELU, bunky, "pv-lbl pv-znacka")
        return _riadok_html("", bunky)

    return "".join(riadok_html(riadok) for riadok in riadky)


def _sucet(kredity: tuple) -> str:
    """Za suctom su kody, ktorych kredity nepozname ani z XML, ani z YAMLu (`25+IA023`)."""
    suma, nezname = kredity
    if not nezname:
        return str(suma)
    return f'{suma}<span class="pv-nezname">+{_bezpecne("+".join(nezname))}</span>'


def _kredity_html(popis: str, kredity: tuple) -> str:
    """Kredity kazdeho studia; ked sa lisia, su zafarbene. Prehlad jedneho studia je neutralny."""
    jedno = len(kredity) == 1
    cela = "" if jedno or kredity[0] == kredity[1] else " pv-cela"
    return _riadok_html(_bezpecne(popis),
                        [f'<span class="pv-sucet{"" if jedno else f" pv-s{i}"}{cela}">{_sucet(k)}</span>'
                         for i, k in enumerate(kredity, 1)])


def _zahlavie_html() -> str:
    return (f'<span class="pv-pr pv-zahl"><span class="pv-kod">{_bezpecne(t("kód"))}</span>'
            f'<span class="pv-sem">{_bezpecne(t("semester"))}</span>'
            f'<span>{_bezpecne(t("ukončenie"))}</span>'
            f'<span class="pv-kr">{_bezpecne(t("kredity"))}</span>'
            f'<span class="pv-pf">{_bezpecne(t("profil"))}</span></span>')


def vypis_html(vypis: dict) -> str:
    """Vypis -> HTML: dve studia su dva stlpce vedla seba, jedno studium prehlad v jednom stlpci."""
    popisy = vypis["hlavicka"]
    jedno = len(popisy) == 1
    strany = ("a",) if jedno else ("a", "b")
    zahlavie = _zahlavie_html()
    casti = [
        _STYL, f'<div class="pv"><div class="{"pv-m1" if jedno else "pv-m"}">',
        _riadok_html("", [f'<span class="pv-nazov{"" if jedno else f" pv-s{i} pv-cela"}">{_bezpecne(popis)}</span>'
                          for i, popis in enumerate(popisy, 1)]),
        _riadok_html("", [zahlavie] * len(strany)),
        f'<span class="pv-nadpis">{_bezpecne(t("Obsah štúdia") if jedno else t("Spoločné"))}</span>',
        _sekcia_html(vypis["spolocne"], strany),
        _kredity_html(t("kr. celkom") if jedno else t("kr. spolu"), vypis["kredity_spolu"])]
    if not jedno:  # samostatne casti ma len porovnanie dvoch studii
        casti += [f'<span class="pv-nadpis">{_bezpecne(t("Oddelené"))}</span>',
                  _sekcia_html(vypis["oddelene"], strany, oddelene=True),
                  _kredity_html(t("kr. oddelene"), vypis["kredity_oddelene"])]
    return "".join(casti + ["</div></div>"])


# --- zalozka ---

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


def vybrane_studia(podla_suboru: dict) -> list[dict]:
    """Vybrane studia; to iste studium v oboch vyberoch je jedno (nie je co porovnavat)."""
    vybrane = [s for s in (vybrane_studium(podla_suboru, kluc) for kluc in "ab") if s is not None]
    return vybrane[:1] if len(vybrane) == 2 and vybrane[0] is vybrane[1] else vybrane


def _porovnaj(podla_suboru: dict) -> None:
    """Tlacidlo: vysledok ide do session (`{"vypis"}` / `{"info"}` / `{"chyba"}`).

    Dve studia sa porovnaju, jedno sa vypise samo ako prehlad."""
    vybrane = vybrane_studia(podla_suboru)
    if not vybrane:
        st.session_state[KLUC_VYSLEDKU] = {"info": sprava("Vyber studium")}
        return
    porovnanie = najpodobnejsi_priechod if st.session_state.get(KLUC_SPOSOBU) == NAJPODOBNEJSI else porovnaj
    try:
        vypis = prehlad(vybrane[0]) if len(vybrane) == 1 else porovnanie(*vybrane)
        st.session_state[KLUC_VYSLEDKU] = {"vypis": vypis}
    except Exception as chyba:
        st.session_state[KLUC_VYSLEDKU] = {"chyba": sprava("CHYBA: {chyba}", chyba=str(chyba))}


def zalozka_porovnanie(yaml_dir: Path) -> None:
    podla_suboru = studia_podla_suboru(nacitaj_studia(yaml_dir))
    # studium sa vybera v dvoch krokoch (subor, podobor v nom); medzi studiami je medzera
    prve, _, druhe = st.columns([6, 1, 6])
    vyber_studia(podla_suboru, "a", prve, (t("Štúdium 1 — súbor"), t("Štúdium 1 — podobor")))
    vyber_studia(podla_suboru, "b", druhe, (t("Štúdium 2 — súbor"), t("Štúdium 2 — podobor")))
    sposoby = {sposob: t(sposob) for sposob in (SPOLOCNE, NAJPODOBNEJSI)}
    sposob, tlacidlo = st.columns([3, 1], vertical_alignment="bottom")
    sposob.radio(t("Spôsob porovnania"), list(sposoby), key=KLUC_SPOSOBU, format_func=sposoby.get,
                 horizontal=True, help=t("Najpodobnejší priechod vyberá z volieb predmety, ktoré sa dajú "
                 "zapísať v oboch štúdiách, do spoločného zoznamu a voľby o ne zníži."))
    # pri jednom vybranom studiu nie je co porovnavat - tlacidlo ho vypise ako prehlad
    jedno = len(vybrane_studia(podla_suboru)) == 1
    tlacidlo.button(t("ZOBRAZIŤ") if jedno else t("POROVNAJ"), key="porovnaj_studia", on_click=_porovnaj,
                    args=(podla_suboru,), width="stretch",
                    help=t("Jedno vybrané štúdium sa vypíše samo ako prehľad."))

    vysledok = st.session_state.get(KLUC_VYSLEDKU) or {}
    if vysledok.get("chyba"):
        st.error(preloz(vysledok["chyba"]))
    elif vysledok.get("info"):
        st.info(preloz(vysledok["info"]))
    elif vysledok.get("vypis"):
        st.caption(t("Prehľad jedného štúdia: predmety, texty a voľby, ktoré doň patria.")
                   if len(vysledok["vypis"]["hlavicka"]) == 1 else
                   t("Riadok, v ktorom niečo nesedí, je označený ≠. Spoločné je neutrálnou farbou, "
                     "rozdiely v 1. štúdiu oranžovou a v 2. modrou. Predmet bez poznámky je v štúdiu povinný."))
        st.html(vypis_html(vysledok["vypis"]))
