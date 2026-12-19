"""Zalozka Kontrola: tie iste kontroly ako pri ulozeni, pre vybrane (alebo vsetky) YAMLy bez zmien.

Ktore druhy zisteni sa ukazuju, sa vybera checkboxmi; varovania (zistenia s `only_warning` a upozornenia) sa ukazu,
len ked je zapnuty aj ich druh, aj globalny prepinac `VAROVANIA`. Kontroluje sa vzdy vsetko, filtruje sa az vypis -
prepnutie checkboxu netreba kontrolu spustat znova. Kazde zistenie polozky, chyby celeho programu (garant) alebo
jedneho planu (kredity, SUZ) sa da tlacidlom pri nom hned prepnut na only warning a spat (zapise sa do suboru a subor
sa skontroluje znova); chyby planu sa oznacuju pre kazde studium zvlast.
"""
from pathlib import Path
import yaml
import streamlit as st

from .editor_prvky import zdroj_v_bubline
from .editor_yaml import _slovniky
from .jazyk import preloz, preloz_vsetky, t
from .kontroly import (yaml_subory, kontrola_nazvov, ine_programy, suhrny_garantov, kontrola_struktury, kontrola_obsahu, kontrola_upozorneni,
                       only_warning_struktury, only_warning_obsahu, DRUHY_STRUKTURY, DRUHY_OBSAHU,
                       DRUHY_UPOZORNENI)
from .oznacenie import oznac_chyby, odznac_vsetko, novy_text, oznacitelne, prepni
from .ulozenie import rozdiel, zapis, NepodporovanaZmena

# predpona klucov checkboxov (main.py ich zachovava pri prepnuti zalozky)
KLUC_DRUHU = "kontrola_druh::"
# globalny prepinac: ukazat aj varovania (only warning a upozornenia) zapnutych druhov
VAROVANIA = KLUC_DRUHU + "varovania"
KLUC_PREPNUTIA = "kontrola_prepnutie"


def skontroluj_subor(subor: Path, slovniky, ine_chyby=(), ine=None) -> dict:
    """{"struktura": [...], "obsah": [...], "upozornenia": [...], "only_warning": [...], "xml": bool, "text": str} -
    ako ukladanie suboru bez zmien, navyse upozornenia a zistenia poloziek s `only_warning`; `text` je obsah
    suboru, ktory sa kontroloval (prepnutie only warning ho zmeni, len ked sa subor medzitym nezmenil).

    `ine_chyby` = chyby suboru, ktore nevyplyvaju z jeho textu (rovnaky nazov ako iny subor); ako v CI
    (`viable_yaml.py`) patria k strukture, obsah sa potom nekontroluje. `ine` = garanti ostatnych programov
    (`ine_programy`), ako v CI (`obsah.py`)."""
    text = subor.read_text(encoding="utf-8")
    vysledok = {"struktura": [], "obsah": [], "upozornenia": [], "only_warning": [], "xml": True, "text": text}
    vysledok["struktura"] = list(ine_chyby) + kontrola_struktury(text)
    if vysledok["struktura"]:  # obsah sa kontroluje az nad platnou strukturou
        return vysledok
    vysledok["only_warning"] = only_warning_struktury(text)
    if not slovniky:
        return {**vysledok, "xml": False}
    program = yaml.safe_load(text)
    vysledok["obsah"] = kontrola_obsahu(program, slovniky, ine)
    vysledok["upozornenia"] = kontrola_upozorneni(program, slovniky)
    vysledok["only_warning"] += only_warning_obsahu(program, slovniky, ine)
    return vysledok


def _skontroluj_jeden(yaml_dir: Path, subor: Path) -> dict:
    subory = yaml_subory(yaml_dir)
    rovnake_nazvy = kontrola_nazvov(subory, yaml_dir)
    return skontroluj_subor(subor, _slovniky(), rovnake_nazvy.get(subor, ()), ine_programy(subory, okrem=subor))


def _skontroluj(yaml_dir: Path, vybrane: list[Path]):
    slovniky = _slovniky()
    subory = vybrane or yaml_subory(yaml_dir)
    vsetky = yaml_subory(yaml_dir)
    rovnake_nazvy = kontrola_nazvov(vsetky, yaml_dir)  # aj voci suborom, ktore nie su vybrane
    suhrny = suhrny_garantov(vsetky)
    vysledky = {}
    postup = st.progress(0.0)
    for i, subor in enumerate(subory, 1):
        postup.progress(i / len(subory), text=subor.name)
        vysledky[str(subor.relative_to(yaml_dir))] = skontroluj_subor(
            subor, slovniky, rovnake_nazvy.get(subor, ()), ine_programy(vsetky, okrem=subor, suhrny=suhrny))
    postup.empty()
    st.session_state["kontrola_vysledky"] = vysledky


def _vyber_druhov() -> set[str]:
    """Prepinac varovani a checkboxy pre kazdy druh zistenia; chyby su predvolene zapnute, upozornenia vypnute."""
    st.session_state.setdefault(VAROVANIA, True)
    st.toggle(t("Hľadať aj varovania"), key=VAROVANIA,
              help=t("Platí pre všetky druhy: varovanie (only warning alebo upozornenie) sa vypíše, len keď je "
                     "zapnutý aj jeho druh v „Čo kontrolovať“."))
    skupiny = [(t("Štruktúra"), DRUHY_STRUKTURY, True), (t("Obsah"), DRUHY_OBSAHU, True),
               (t("Upozornenia"), DRUHY_UPOZORNENI, False)]
    with st.expander(t("Čo kontrolovať")):
        for (nazov, druhy, predvolene), stlpec in zip(skupiny, st.columns(len(skupiny))):
            stlpec.markdown(f"**{nazov}**")
            for druh, popis in druhy.items():
                # predvolena hodnota cez session, nie `value=` - kluc sa do session zapisuje aj v main.py
                st.session_state.setdefault(KLUC_DRUHU + druh, predvolene)
                stlpec.checkbox(t(popis), key=KLUC_DRUHU + druh)
    return {druh for _, druhy, _ in skupiny for druh in druhy if st.session_state[KLUC_DRUHU + druh]}


def _obnov_editor(subor: Path):
    """Neupraveny stav suboru v editore sa nacita znova; rozpracovany ostane (editor pri ulozeni ohlasi zmenu
    na disku)."""
    kluc_stavu = f"editor_stav::{subor}"
    stav = st.session_state.get(kluc_stavu)
    if stav and stav["dict"] == stav["povodny"]:
        st.session_state[f"editor_gen::{subor}"] = stav["gen"] + 1
        del st.session_state[kluc_stavu]


def _prepni(yaml_dir: Path, nazov: str, zistenie, na_upozornenie: bool):
    """Prepne jedno zistenie na only warning (alebo spat na chybu), zapise subor a skontroluje ho znova."""
    vysledky = st.session_state["kontrola_vysledky"]
    subor = yaml_dir / nazov
    text = subor.read_text(encoding="utf-8")
    if text != vysledky[nazov]["text"]:  # cesta k polozke by mohla ukazovat inam
        vysledky[nazov] = _skontroluj_jeden(yaml_dir, subor)
        st.session_state[KLUC_PREPNUTIA] = ("error", t("{subor}: súbor sa od kontroly zmenil na disku, nič sa "
                                                       "nezapísalo - skontrolovaný znova", subor=nazov))
        return
    try:
        novy = prepni(text, zistenie, na_upozornenie)
    except (NepodporovanaZmena, AssertionError, yaml.YAMLError) as chyba:
        st.session_state[KLUC_PREPNUTIA] = ("error", t("{subor}: nedá sa zapísať: {chyba}", subor=nazov,
                                                       chyba=str(chyba)))
        return
    if novy is None:
        st.session_state[KLUC_PREPNUTIA] = ("info", t("{subor}: nie je čo zmeniť", subor=nazov))
        return
    zapis(subor, novy)
    _obnov_editor(subor)
    vysledky[nazov] = v = _skontroluj_jeden(yaml_dir, subor)
    ostala = na_upozornenie and any(str(z) == str(zistenie) for z in v["struktura"] + v["obsah"])
    if ostala:  # napr. generator na nej pada - `only_warning` to nezachrani
        st.session_state[KLUC_PREPNUTIA] = ("warning", t("{subor}: only warning zapísané, chyba ale ostala (generátor "
                                                         "na nej padá alebo ju hlási aj iná položka)", subor=nazov))
    else:
        st.session_state[KLUC_PREPNUTIA] = ("success", (t("{subor}: zapísané only warning", subor=nazov)
                                                        if na_upozornenie else
                                                        t("{subor}: only warning zrušené, je to znova chyba",
                                                          subor=nazov)))


def _riadky(yaml_dir: Path, nazov: str, skupina: str, zistenia: list, na_upozornenie: bool | None):
    """Zistenia pod sebou, pri kazdom znacka so zdrojom pravidla; pri tych, ktore sa daju oznacit, aj tlacidlo
    na prepnutie (`na_upozornenie` None = bez neho)."""
    for i, (zistenie, text) in enumerate(zistenia):
        prepnutelne = na_upozornenie is not None and oznacitelne(zistenie)
        stlpce = st.columns([5, 0.35, 1.1] if prepnutelne else [5, 0.35], vertical_alignment="center")
        stlpce[0].code(text, language=None, wrap_lines=True)
        zdroj_v_bubline(stlpce[1], zistenie)
        if not prepnutelne:
            continue
        tlacidlo = stlpce[2]
        if na_upozornenie:
            popis, napoveda = t("→ only warning"), t("Zapíše `only_warning` k tejto položke (chyby celého programu "
                                                    "a plánu do hlavičky, pri pláne len pre toto štúdium) - chyba "
                                                    "sa bude hlásiť len ako upozornenie.")
        else:
            popis, napoveda = t("→ chyba"), t("Odstráni `only_warning`, ktoré túto chybu umlčuje (pri voľbe aj "
                                             "z jej rovnomenných kópií) - znova zhodí CI.")
        if tlacidlo.button(popis, key=f"kontrola_prepni::{nazov}::{skupina}::{i}", help=napoveda, width="stretch"):
            _prepni(yaml_dir, nazov, zistenie, na_upozornenie)
            st.rerun()


def _zobraz(yaml_dir: Path, vysledky: dict, zapnute: set[str], varovania: bool):
    def viditelne(zoznam):
        return [z for z in zoznam if getattr(z, "druh", None) in zapnute]

    def varovania_suboru(v):
        """(only warning, ostatne upozornenia) zapnutych druhov - len pri zapnutom prepinaci varovani."""
        if not varovania:
            return [], []
        return viditelne(v.get("only_warning", [])), viditelne(v["upozornenia"])

    kluce = ("struktura", "obsah", "upozornenia", "only_warning")
    vsetky = sum(len(v.get(k, [])) for v in vysledky.values() for k in kluce)
    pocty = {nazov: (len(viditelne(v["struktura"])) + len(viditelne(v["obsah"])), sum(map(len, varovania_suboru(v))))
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
            only_warning, ostatne = varovania_suboru(v)
            if struktura:
                st.error(t("**Štruktúra:** YAML nie je v poriadku (obsah sa preto nekontroloval)"))
                _riadky(yaml_dir, nazov, "struktura", list(zip(struktura, preloz_vsetky(struktura))), True)
            elif v["struktura"]:
                st.caption(t("Štruktúra má skryté chyby, obsah sa preto nekontroloval."))
            if obsah:
                st.warning(t("**Obsah** ({pocet})", pocet=len(obsah)))
                _riadky(yaml_dir, nazov, "obsah", list(zip(obsah, preloz_vsetky(obsah))), True)
            if only_warning or ostatne:
                st.info(t("**Upozornenia** ({pocet})", pocet=len(only_warning) + len(ostatne)))
                _riadky(yaml_dir, nazov, "only_warning",
                        [(z, f"{preloz(z)} (only warning)") for z in only_warning], False)
                _riadky(yaml_dir, nazov, "upozornenia", list(zip(ostatne, preloz_vsetky(ostatne))), None)
            if not spolu and not v["struktura"]:
                st.caption(t("Bez zistení."))


KLUC_HROMADNE = "kontrola_hromadne"


def _priprav_hromadne(yaml_dir: Path, subory: list[Path], zapnute: set[str], oznacit: bool):
    """Navrh zmien pre vsetky subory (zatial sa nic nezapisuje): oznacit chyby zapnutych druhov, alebo
    zrusit vsetky `only_warning`. Ulozi ho do session, potvrdzuje sa v `_zobraz_hromadne`."""
    slovniky = _slovniky()
    druhy = zapnute & (set(DRUHY_STRUKTURY) | set(DRUHY_OBSAHU))  # upozornenia nie su chyby, nic nezastavia
    navrh, zostali, chyby = {}, {}, []
    vsetky = yaml_subory(yaml_dir)
    suhrny = suhrny_garantov(vsetky)
    for subor in subory:
        nazov = str(subor.relative_to(yaml_dir))
        text = subor.read_text(encoding="utf-8")
        try:
            program = yaml.safe_load(text)
            if not isinstance(program, dict):
                continue  # neplatny YAML - nie je v nom co oznacit, Kontrola ho hlasi
            if oznacit:
                program, pocet, ostali = oznac_chyby(program, slovniky, druhy,
                                                     ine_programy(vsetky, okrem=subor, suhrny=suhrny))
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
        _obnov_editor(subor)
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
            st.error(t("**Neoznačiteľné chyby** ({pocet}) — chyby štruktúry celého programu, odkaz alebo text "
                       "priamo v bloku, chyba, na ktorej padá generátor; ostanú chybami", pocet=spolu))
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
                           "súboroch pridá `only_warning: true`, chyby celého programu (garant programu) a plánov "
                           "(kredity, SUZ - pre každé štúdium zvlášť) zapíše do `only_warning` v hlavičke. Najprv "
                           "ukáže návrh zmien.")):
        _priprav_hromadne(yaml_dir, ciel, zapnute, True)
    if odznac.button(t("Zrušiť všetky only warning"), key="kontrola_odznac", width="stretch",
                     help=t("Vo vybraných súboroch odstráni `only_warning` zo všetkých predmetov a volieb aj z hlavičky. "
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
    prepnutie = st.session_state.pop(KLUC_PREPNUTIA, None)
    if prepnutie:
        getattr(st, prepnutie[0])(prepnutie[1])
    if "kontrola_vysledky" in st.session_state:
        _zobraz(yaml_dir, st.session_state["kontrola_vysledky"], zapnute, st.session_state[VAROVANIA])
