from pathlib import Path
import copy
import json
import yaml
import streamlit as st

from .editor_predmety import (nepredmety, nazvy_volieb, nova_polozka, moznosti_predmetov, z_xml, udaje_xml, presun,
                              bloky_s_volbou, obsahy_volieb, zjednot_volby)
from .editor_prvky import edituj_zoznam, edituj_polozku
from .jazyk import preloz, preloz_vsetky, t
from .kontroly import (yaml_subory, nacitaj_xml, kontrola_struktury, kontrola_obsahu, semester_nesedi, ukoncenie_nesedi, chyba_kodu,
                       garant_nesedi, nazov_predmetu,
                       nevypisuje_sa, zoznam_obdobi, only_warning_struktury, only_warning_obsahu, ine_programy,
                       only_warning_programu, studia_v_hlavicke, DRUHY_OBSAHU, PROGRAMOVE, PLANOVE)
from .porovnanie import studia_programu
from .ulozenie import HLAVICKA, uprav_text, rozdiel, zapis, NepodporovanaZmena
from .yaml_to_json import rozober, preskakuje_base, SKIPBASE
from .editor_prvky import zdroj_v_bubline
from . import editor_spec
from .editor_spec import KLUCE_SPECIALIZACII, kluc_specializacii
# stlpce tabulky predmetov (kluce udajov polozky v YAMLe)
UDAJE = ["p", "sem", "credits", "completion", "nobase", "only_warning"]
# dlhe texty programu / specializacie - zobrazuju sa ako odstavce, nie v tabulke
DLHE_TEXTY = ["descCZ", "descEN", "gradCZ", "gradEN"]


def _riadok(druh, nazov, udaje, volba=""):
    riadok = {"druh": druh, "kod": nazov, "volba": volba}
    for kluc in UDAJE:
        hodnota = udaje.get(kluc)
        # `sem: 3` a `sem: "5,6"` v jednom stlpci - Arrow chce jeden typ
        riadok[kluc] = hodnota if hodnota is None or isinstance(hodnota, bool) else str(hodnota)
    return riadok


def riadky_bloku(zoznam) -> list[dict]:
    """Zoznam `base:` / bloku specializacie -> ploche riadky tabulky.

    Predmety vo volbe maju v stlpci `volba` nazov volby, ktorej patria.
    Text ma v `kod` slovensky/cesky text a v `text_en` anglicky.
    """
    riadky = []
    for polozka in zoznam or []:
        if polozka == SKIPBASE:
            riadky.append(_riadok("skipbase", SKIPBASE, {}))
            continue
        druh, nazov, udaje = rozober(polozka)
        if druh == "text":
            riadok = _riadok("text", udaje.get("textCZ"), udaje)
            riadok["text_en"] = udaje.get("textEN")
            riadky.append(riadok)
        elif druh == "volba":
            riadok = _riadok("volba", nazov, udaje)
            riadok["typ_volby"] = udaje.get("type")
            riadky.append(riadok)
            for v_zozname in udaje.get("list") or []:
                druh_p, nazov_p, udaje_p = rozober(v_zozname)
                riadky.append(_riadok(druh_p, nazov_p, udaje_p, volba=nazov))
        else:
            riadky.append(_riadok(druh, nazov, udaje))
    return riadky


def rodicia_focs(yaml_dict) -> dict[str, str]:
    """{podriadene focs: specializacia, pod ktorou je} podla `focs:` v `spec:`."""
    return {podriadene: blok
            for blok, spec in (yaml_dict.get("spec") or {}).items()
            for podriadene in (spec.get("focs") or [])}


def _hlavicka(yaml_dict, bloky, kluc_zoznamu):
    """Kluce programu, ktore nie su bloky predmetov ani zoznam specializacii."""
    nie_hlavicka = {"base", "spec", kluc_zoznamu, *bloky}
    return {k: v for k, v in yaml_dict.items() if k not in nie_hlavicka}


def _text(hodnota) -> str:
    if isinstance(hodnota, list):
        return ", ".join(str(h) for h in hodnota)
    return "" if hodnota is None else str(hodnota)


def _hodnota_hlavicky(kluc, text, povodna):
    """Text z widgetu -> hodnota kluca (povodny typ a `None` ostanu, ked sa nic nezmenilo)."""
    if kluc == "reqs":
        nova = [r.strip() for r in text.split(",") if r.strip()]
        return povodna if nova == _text(povodna).split(", ") or (not nova and not povodna) else nova
    if text == _text(povodna):
        return povodna
    return text


def _uprav_hlavicku(subor, stav, hlavicka):
    """Polia hlavicky; zmeny idu priamo do `stav["dict"]`."""
    for kluc, povodna in hlavicka.items():
        kl = f"hl::{subor}::{stav['gen']}::{kluc}"
        if kluc in DLHE_TEXTY:
            text = st.text_area(kluc, _text(povodna), key=kl, height=150)
        else:
            text = st.text_input(kluc + (t(" (zoznam oddeleny ciarkami)") if kluc == "reqs" else ""),
                                 _text(povodna), key=kl)
        stav["dict"][kluc] = _hodnota_hlavicky(kluc, text, stav["povodny"][kluc])
    _uprav_only_warning(subor, stav)


def _uprav_only_warning(subor, stav):
    """`only_warning:` v hlavicke: checkbox pre chyby celeho programu (`PROGRAMOVE` okrem `PLANOVE`) a pre chyby planov vyber
    studii, v ktorych sa hlasia len ako upozornenie (`kredity_planu:uni+fundmat`); zmeny idu priamo do `stav["dict"]`."""
    st.markdown(t("**only warning** — tieto chyby sa vypíšu len ako upozornenie a nezhodia pipeline (v YAMLe "
                  "`only_warning: [...]` v hlavičke); chyby plánov pre každé štúdium zvlášť"))
    program = stav["dict"]
    aktualne = only_warning_programu(program)
    kl = f"hl::{subor}::{stav['gen']}::only_warning::"
    zapnute = []
    for druh in PROGRAMOVE:
        popis = DRUHY_OBSAHU[druh]
        if druh not in PLANOVE and st.checkbox(t(popis), value=druh in aktualne, key=kl + druh):
            zapnute.append(druh)
    nazvy = {"+".join(s["bloky"]): s["zameranie"] for s in studia_programu(program)}
    studia = studia_v_hlavicke(program)
    for druh, stlpec in zip(PLANOVE, st.columns(len(PLANOVE))):
        popis = DRUHY_OBSAHU[druh]
        oznacene = [d.partition(":")[2] for d in aktualne if d.partition(":")[0] == druh]
        moznosti = studia + [s for s in oznacene if s not in studia]  # studium uz mimo zoznamu ostane vidiet
        vybrane = stlpec.multiselect(t(popis), moznosti, default=oznacene, key=kl + druh,
                                     placeholder=t("Vyber možnosti"),
                                     format_func=lambda s: f"{s} ({nazvy[s]})" if s in nazvy else s)
        zapnute += [f"{druh}:{s}" for s in vybrane]
    povodny = stav["povodny"]
    if "only_warning" in povodny and set(zapnute) == set(only_warning_programu(povodny)):
        stav["dict"]["only_warning"] = povodny["only_warning"]  # nezmenene - aj s povodnym poradim
    elif zapnute:
        stav["dict"]["only_warning"] = zapnute
    else:
        stav["dict"].pop("only_warning", None)


@st.cache_resource
def _slovniky():
    """Slovniky predmetov z xml v `subjects/` (`najdi_xml`); None, ked sa xml neda nacitat.

    `cache_resource`, nie `cache_data`: ta by pri kazdom volani (kazdy otvoreny blok) vracala kopiu
    ~2,6 MB slovnikov (~25 ms). Vysledok sa preto nesmie menit - nikto do neho nezapisuje.
    """
    try:
        return nacitaj_xml()
    except (OSError, json.JSONDecodeError):
        return None


# fakulty, ktorych predmety sa ponukaju pri pridavani (v YAMLoch sa pouzivaju len tieto);
# ostatne sa daju napisat rucne - kazdy otvoreny blok posiela cely zoznam do prehliadaca
PONUKANE_SLOVNIKY = ["fi", "přf", "prf", "fsps", "fss", "ff", "esf"]


def moznosti_vyberu():
    """{kod: popis} pre vyber predmetu; len vypisane predmety, prazdne, ked sa xml neda nacitat."""
    return _moznosti_vyberu(t("kr."))


@st.cache_data
def _moznosti_vyberu(kreditov):  # skratka kreditov je v argumente, nech sa vysledok pamata pre kazdy jazyk zvlast
    slovniky = _slovniky()
    if not slovniky:
        return {}
    obdobia = zoznam_obdobi()
    return moznosti_predmetov({
        # predmety, ktore sa nevypisuju podla svojej pravidelnosti, sa neponukaju (rovnako ako v kontrole)
        nazov: {kod: u for kod, u in slovniky[nazov].items() if not nevypisuje_sa(u, obdobia)}
        for nazov in PONUKANE_SLOVNIKY if nazov in slovniky}, kreditov)


def _problemy_riadku(kod, riadok, slovniky, typ) -> list[str]:
    """Co v riadku tabulky predmetov nesedi s xml (to iste hlasi `kontrola_obsahu` pri ulozeni)."""
    kod = str(kod).strip()
    chyba = chyba_kodu(kod, slovniky)  # text zacina kodom, ten zoznam pod tabulkou uz ukazuje
    problemy = [preloz(chyba).removeprefix(f"{nazov_predmetu(kod, slovniky)}: ") if chyba else None,
                semester_nesedi(kod, riadok["sem"], slovniky) if riadok["sem"] else None,
                ukoncenie_nesedi(kod, riadok["completion"], slovniky),
                garant_nesedi(kod, riadok.get("p"), typ, slovniky)]
    return [p for p in problemy if p]


KLUC_BEHU = "editor_beh"


def novy_beh():
    """Cislo behu aplikacie (vola sa na zaciatku kazdeho behu); podla neho editor pozna blok,
    ktory sa v predoslom behu nevykreslil."""
    st.session_state[KLUC_BEHU] = st.session_state.get(KLUC_BEHU, 0) + 1


def _novy_zaklad(stav, blok):
    """Strukturalna zmena bloku: zaklad = aktualny stav, nove kluce widgetov."""
    stav["zaklad"][blok] = copy.deepcopy(stav["dict"].get(blok) or [])
    stav["ver"][blok] = stav["ver"].get(blok, 0) + 1


def _zmaz_polozku(stav, blok, poradie):
    zoznam = stav["dict"][blok]
    del zoznam[nepredmety(zoznam)[poradie][0]]
    _novy_zaklad(stav, blok)


def _pridaj_polozku(stav, blok, druh):
    zoznam = stav["dict"].get(blok) or []
    stav["dict"][blok] = zoznam
    if druh == SKIPBASE:
        zoznam.insert(0, SKIPBASE)
    else:
        zoznam.append(nova_polozka(druh, nazvy_volieb(stav["dict"])))
    _novy_zaklad(stav, blok)


def _uprav_blok(subor, stav, blok):
    """Predmety, volby a texty bloku; zmeny sa zapisu do `stav["dict"]`."""
    beh = st.session_state.get(KLUC_BEHU, 0)
    vykreslene = stav.setdefault("vykreslene", {})
    if blok in stav["zaklad"] and vykreslene.get(blok) != beh - 1:
        # blok sa v predoslom behu nevykreslil (zatvoreny, ina zalozka, iny subor) a Streamlit zahodil
        # stav jeho tabuliek - aktualny obsah je v `stav["dict"]`, stane sa zakladom s novymi klucmi widgetov
        _novy_zaklad(stav, blok)
    vykreslene[blok] = beh
    zaklad = stav["zaklad"].setdefault(blok, copy.deepcopy(stav["dict"].get(blok) or []))
    kl = f"{subor}::{stav['gen']}::{blok}::{stav['ver'].get(blok, 0)}"
    kl_vyberu = f"{subor}::{stav['gen']}::{blok}"  # bez verzie bloku - pozri `edituj_zoznam`
    moznosti = moznosti_vyberu()
    slovniky = _slovniky()
    z_xml_kod = (lambda kod: z_xml(kod, slovniky)) if slovniky else None
    udaje_predmetu = (lambda kod: udaje_xml(kod, slovniky)) if slovniky else None
    kontrola_riadku = ((lambda kod, riadok: _problemy_riadku(kod, riadok, slovniky, stav["dict"].get("type")))
                       if slovniky else None)

    novy = edituj_zoznam(f"{kl}::predmety", zaklad, moznosti, z_xml_kod, kontrola_riadku, f"{kl_vyberu}::predmety",
                         udaje_predmetu=udaje_predmetu)
    ciele = {}  # presuny volieb, textov a odkazov: {pozicia v bloku: nova pozicia}
    for poradie, (pozicia, polozka) in enumerate(nepredmety(novy)):
        with st.container(border=True):
            obsah, ovladanie = st.columns([12, 1])
            nova_pozicia = ovladanie.number_input("#", min_value=1, max_value=len(novy), value=pozicia + 1, step=1,
                                                  # pozicia v kluci: po presune predmetu sa polozka posunie
                                                  # a stara hodnota pola by sa brala ako dalsi presun
                                                  key=f"poradie::{kl}::{poradie}::{pozicia}",
                                                  help=t("Pozícia v zozname bloku (rovnaké číslovanie ako stĺpec # "
                                                         "v tabuľke predmetov); prepíš ju a položka sa presunie"))
            if nova_pozicia != pozicia + 1:
                ciele[pozicia] = nova_pozicia - 1
            ovladanie.button("🗑", key=f"zmaz::{kl}::{poradie}", help=t("Zmazať položku"),
                             on_click=_zmaz_polozku, args=(stav, blok, poradie))
            with obsah:
                if polozka != SKIPBASE and rozober(polozka)[0] == "volba":
                    ine = [b for b in bloky_s_volbou(stav["dict"], rozober(polozka)[1]) if b != blok]
                    if ine:
                        st.caption(t("Voľba je aj v {bloky} — zmena obsahu (okrem rozvrhu `sem`, „len do rozvrhu“ "
                                     "a „only warning“) sa prenesie aj tam.", bloky=", ".join(f"`{b}`" for b in ine)))
                novy[pozicia] = edituj_polozku(f"{kl}::{poradie}", polozka, moznosti, z_xml_kod, kontrola_riadku,
                                               f"{kl_vyberu}::{poradie}", udaje_predmetu)
    if ciele:
        # az po editoroch poloziek, nech presun neprepise ich rozpracovane upravy
        stav["dict"][blok] = presun(novy, ciele)
        _novy_zaklad(stav, blok)
        st.rerun()

    pridaj = st.columns(4)
    for stlpec, (druh, popis) in zip(pridaj, [("volba", t("＋ Voľba")), ("text", t("＋ Text")),
                                              ("odkaz", t("＋ Odkaz na voľbu")), (SKIPBASE, "＋ SKIPBASE")]):
        stlpec.button(popis, key=f"nova::{druh}::{kl}", width="stretch",
                      disabled=druh == SKIPBASE and SKIPBASE in novy,
                      on_click=_pridaj_polozku, args=(stav, blok, druh))

    # blok, ktory v YAMLe nie je (napr. `single`), sa nezaklada, kym nema polozky
    if novy or blok in stav["povodny"] or blok in (stav.get("premenovania") or {}).values():
        stav["dict"][blok] = novy
    else:
        # blok, ktory v subore nebol, po zmazani poslednej polozky zmizne (prazdny by sa nedal zapisat)
        stav["dict"].pop(blok, None)


def nova_generacia(stav):
    """Strukturalna zmena specializacii alebo iny jazyk rozhrania: vsetky widgety a tabulky sa nacitaju z `stav["dict"]` znova."""
    stav["gen"] += 1
    stav["zaklad"], stav["ver"] = {}, {}


def _premenuj_spec(stav, stare, nove):
    yaml_dict = stav["dict"]
    if stare == "single" and not kluc_specializacii(yaml_dict):
        return t("`single` bez zoznamu špecializácií sa premenovať nedá — najprv pridaj ďalšiu špecializáciu")
    chyba = editor_spec.chyba_nazvu(nove, yaml_dict)
    if chyba:
        return chyba
    stav["dict"] = editor_spec.premenuj(yaml_dict, stare, nove)
    editor_spec.zloz_premenovania(stav.setdefault("premenovania", {}), stare, nove, stav["povodny"].get("spec") or {})
    stav["otvorene"] = nove
    nova_generacia(stav)
    return None


def _zmaz_spec(stav, nazov):
    editor_spec.zmaz(stav["dict"], nazov)
    editor_spec.zabudni_premenovanie(stav.setdefault("premenovania", {}), nazov)
    nova_generacia(stav)


def _uprav_popis_spec(subor, stav, blok, kluc_zoznamu):
    """Nazov (kluc), popisy, `focs` a clenstvo v zozname specializacie; zmeny idu do `stav["dict"]`."""
    yaml_dict = stav["dict"]
    vsetky = yaml_dict["spec"]
    popis = vsetky[blok] if isinstance(vsetky[blok], dict) else {}
    kl = f"spec::{subor}::{stav['gen']}::{blok}"

    nazov, premenuj, zmaz = st.columns([4, 1, 1], vertical_alignment="bottom")
    novy_nazov = nazov.text_input(t("Kľúč špecializácie (názov v YAMLe)"), value=blok, key=f"{kl}::kluc").strip()
    if premenuj.button(t("Premenovať"), key=f"{kl}::premenuj", width="stretch", disabled=novy_nazov == blok):
        chyba = _premenuj_spec(stav, blok, novy_nazov)
        if chyba:
            st.error(chyba)
        else:
            st.rerun()
    with zmaz.popover(t("🗑 Zmazať"), width="stretch", disabled=len(vsetky) < 2):
        st.markdown(t("Zmazať špecializáciu `{blok}` aj s jej predmetmi?", blok=blok))
        if st.button(t("Áno, zmazať"), key=f"{kl}::zmaz", type="primary"):
            _zmaz_spec(stav, blok)
            st.rerun()

    c1, c2, c3 = st.columns([2, 2, 1])
    for stlpec, kluc in ((c1, "nameCZ"), (c2, "nameEN")):
        editor_spec.nastav_text(popis, kluc, stlpec.text_input(kluc, value=_text(popis.get(kluc)), key=f"{kl}::{kluc}"))
    editor_spec.nastav_text(popis, "planId", c3.text_input(
        "planId", value=_text(popis.get("planId")), key=f"{kl}::planId",
        help=t("Uzol akreditačnej šablóny tohto študijného plánu v IS MU; do katalógu ide ako `planId`.")))
    for jazyk in ("CZ", "EN"):
        c1, c2 = st.columns(2)
        for stlpec, kluc in ((c1, "desc" + jazyk), (c2, "reco" + jazyk)):
            editor_spec.nastav_text(popis, kluc, stlpec.text_area(kluc, value=_text(popis.get(kluc)),
                                                                  key=f"{kl}::{kluc}", height=100))

    ostatne = [n for n in vsetky if n != blok]
    focs = st.multiselect(t("focs — podriadené špecializácie"), ostatne, placeholder=t("Vyber možnosti"),
                          default=[n for n in popis.get("focs") or [] if n in ostatne], key=f"{kl}::focs")
    editor_spec.nastav_focs(popis, focs)
    if kluc_zoznamu:
        v_zozname = st.checkbox(t("V zozname `{zoznam}` (dostane vlastný plán)", zoznam=kluc_zoznamu),
                                value=blok in (yaml_dict.get(kluc_zoznamu) or []), key=f"{kl}::v_zozname")
        editor_spec.nastav_v_zozname(yaml_dict, blok, v_zozname)
    if popis or vsetky[blok] is not None:
        vsetky[blok] = popis


def _pridaj_spec(subor, stav):
    """Formular na novu specializaciu: nazov a miesto (zoznam programu alebo focs inej)."""
    yaml_dict = stav["dict"]
    kl = f"nova_spec::{subor}::{stav['gen']}"
    kluc_zoznamu = kluc_specializacii(yaml_dict)
    moznosti = ([("zoznam", kluc_zoznamu)] if kluc_zoznamu else [("zoznam", k) for k in reversed(KLUCE_SPECIALIZACII)])
    moznosti += [("focs", n) for n in (yaml_dict.get("spec") or {})]
    popisy = {("zoznam", k): (t("do zoznamu `{zoznam}`", zoznam=k) if kluc_zoznamu
                                 else t("do nového zoznamu `{zoznam}`", zoznam=k))
              for _, k in moznosti if _ == "zoznam"}
    popisy.update({m: t("focs pod `{rodic}`", rodic=m[1]) for m in moznosti if m[0] == "focs"})
    nazov, kam, tlacidlo = st.columns([2, 2, 1], vertical_alignment="bottom")
    novy = nazov.text_input(t("Kľúč novej špecializácie"), key=f"{kl}::nazov", placeholder=t("napr. sec")).strip()
    miesto = kam.selectbox(t("Umiestnenie"), moznosti, key=f"{kl}::kam", format_func=popisy.get)
    if tlacidlo.button(t("＋ Pridať"), key=f"{kl}::pridaj", width="stretch", disabled=not novy):
        chyba = editor_spec.chyba_nazvu(novy, yaml_dict)
        if chyba:
            st.error(chyba)
            return
        druh, ciel = miesto
        stav["dict"] = editor_spec.pridaj(yaml_dict, novy, rodic=ciel if druh == "focs" else None,
                                          novy_kluc=ciel if druh == "zoznam" else "specializations")
        stav["otvorene"] = novy
        nova_generacia(stav)
        st.rerun()
    if not kluc_zoznamu:
        st.caption(t("Program zatiaľ nemá zoznam špecializácií; vznikne s `single` a novou špecializáciou."))


def _zobraz_blok(subor, stav, blok, kluc_zoznamu):
    """Popis specializacie (ak je to specializacia) a editor predmetov bloku."""
    yaml_dict = stav["dict"]
    if blok in (yaml_dict.get("spec") or {}):
        zoznam = yaml_dict.get(kluc_zoznamu) or ["single"]
        rodic = rodicia_focs(yaml_dict).get(blok)
        if blok in zoznam:
            popis_stavu = [t("zoznam `{zoznam}`", zoznam=kluc_zoznamu)]
        elif rodic:
            popis_stavu = [t("focs pod `{rodic}` — samostatný plán sa nevygeneruje", rodic=rodic)]
        else:
            popis_stavu = [t("mimo zoznamu — plán sa nevygeneruje")]
        if preskakuje_base(yaml_dict, blok):
            popis_stavu.append(t("{znacka} — nepoužíva `base`", znacka=SKIPBASE))
        st.caption(" · ".join(popis_stavu))
        with st.container(border=True):
            st.markdown(t("**Popis špecializácie**"))
            _uprav_popis_spec(subor, stav, blok, kluc_zoznamu)
        st.markdown(t("**Predmety a voľby**"))

    _uprav_blok(subor, stav, blok)


def _nazov_bloku(yaml_dict, blok, kluc_zoznamu):
    spec = (yaml_dict.get("spec") or {}).get(blok)
    if blok == "base":
        return t("base — spoločné pre celý program")
    popis = (spec or {}).get("nameCZ") or ""
    rodic = rodicia_focs(yaml_dict).get(blok)
    if rodic and blok not in (yaml_dict.get(kluc_zoznamu) or []):
        return t("focs pod {rodic}: {blok} — {popis}", rodic=rodic, blok=blok, popis=popis)
    return f"{kluc_zoznamu or 'spec'}: {blok} — {popis}"


@st.cache_data(show_spinner=False, max_entries=8)
def _ine_programy_cache(subor: str, subory: tuple) -> list[dict]:
    return ine_programy([Path(cesta) for cesta, _ in subory], okrem=Path(subor))


def _ine_programy(subor, yaml_dir) -> list[dict]:
    """Garanti ostatnych programov (kontrola garanta viacerych programov); nacitaju sa znova, len ked sa subor
    v `yaml_dir` zmenil (kluc cache su casy zmien)."""
    subory = tuple((str(s), s.stat().st_mtime_ns) for s in yaml_subory(yaml_dir))
    return _ine_programy_cache(str(subor), subory)


def _aktualne_zistenia(program, ine=None) -> tuple[list[str], list[str]]:
    """(chyby, only_warning) programu tak, ako je v editore (aj neulozeny) - tie iste kontroly ako pri ulozeni.

    Text sa tvori zo slovnika; chyby samotneho textu (napr. duplicitne kluce) ukaze az ulozenie.
    `ine` = garanti ostatnych programov (`_ine_programy`).
    """
    text = yaml.safe_dump(program, allow_unicode=True, sort_keys=False)
    struktura = kontrola_struktury(text)
    slovniky = _slovniky()
    # obsah sa kontroluje az nad platnou strukturou
    chyby = struktura or (kontrola_obsahu(program, slovniky, ine) if slovniky else [])
    return chyby, _only_warning(program, text, ine)


def _only_warning(program, text, ine=None) -> list[str]:
    """Zistenia poloziek s `only_warning` - nezastavia ulozenie, editor ich ukazuje ako upozornenia."""
    slovniky = _slovniky()
    return only_warning_struktury(text) + (only_warning_obsahu(program, slovniky, ine) if slovniky else [])


def _nacitaj(subor):
    text = subor.read_text(encoding="utf-8")
    povodny = yaml.safe_load(text)
    return {"text": text, "dict": copy.deepcopy(povodny), "povodny": povodny, "zaklad": {}, "ver": {},
            "gen": st.session_state.get(f"editor_gen::{subor}", 0), "cakajuce": None}


def _zahod(subor, kluc_stavu):
    # nova generacia: stare stavy tabuliek (zmenene bunky) sa k novym datam uz nepriradia
    st.session_state[f"editor_gen::{subor}"] = st.session_state[kluc_stavu]["gen"] + 1
    del st.session_state[kluc_stavu]
    st.rerun()


def _skontroluj(stav, text, ine=None):
    """(chyby struktury, nove chyby obsahu, chyby obsahu, ktore v subore uz boli, xml je k dispozicii)."""
    struktura = kontrola_struktury(text)
    if struktura:
        return struktura, [], [], True  # obsah sa kontroluje az nad platnou strukturou
    slovniky = _slovniky()
    if not slovniky:
        return [], [], [], False
    teraz = kontrola_obsahu(stav["dict"], slovniky, ine)
    predtym = set(kontrola_obsahu(stav["povodny"], slovniky, ine))
    return [], [c for c in teraz if c not in predtym], [c for c in teraz if c in predtym], True


def _zapis(subor, kluc_stavu, stav, text):
    if subor.read_text(encoding="utf-8") != stav["text"]:
        st.error(t("Súbor sa na disku zmenil od načítania. Zahoď zmeny a načítaj ho znova."))
        return
    zapis(subor, text)
    st.session_state[f"editor_gen::{subor}"] = stav["gen"] + 1
    del st.session_state[kluc_stavu]
    st.toast(t("Uložené: {subor}", subor=subor.name))
    st.rerun()


def _uloz(subor, kluc_stavu, stav, ine=None):
    try:
        text = uprav_text(stav["text"], stav["povodny"], stav["dict"], stav.get("premenovania"))
    except (NepodporovanaZmena, AssertionError) as chyba:
        st.error(t("Zmenu sa nepodarilo zapísať, súbor zostal nezmenený: {chyba}", chyba=str(chyba)))
        return
    struktura, obsah, stare, xml = _skontroluj(stav, text, ine)
    if not struktura and not obsah and not stare:
        _zapis(subor, kluc_stavu, stav, text)
        return
    stav["cakajuce"] = {"dict": copy.deepcopy(stav["dict"]), "text": text, "struktura": struktura,
                        "obsah": obsah, "stare": stare, "only_warning": _only_warning(stav["dict"], text, ine)}


def _zistenia_so_zdrojom(zistenia):
    """Zistenia pod sebou, pri kazdom znacka so zdrojom pravidla (bublina s predpisom a citaciou)."""
    for zistenie, text in zip(zistenia, preloz_vsetky(zistenia)):
        riadok, znacka = st.columns([5, 0.35], vertical_alignment="center")
        riadok.code(text, language=None, wrap_lines=True)
        zdroj_v_bubline(znacka, zistenie)


def _zobraz_only_warning(zistenia):
    if zistenia:
        st.warning(t("**Upozornenia — only warning** ({pocet}): uloženie ani pipeline nezastavia", pocet=len(zistenia)))
        _zistenia_so_zdrojom(zistenia)


def _zobraz_chyby(chyby):
    if chyby:
        st.error(t("**Chyby** ({pocet}): zastavia uloženie aj pipeline", pocet=len(chyby)))
        _zistenia_so_zdrojom(chyby)


def _zobraz_cakajuce(subor, kluc_stavu, stav):
    cakajuce = stav["cakajuce"]
    if cakajuce and not isinstance(cakajuce.get("stare"), list):
        # kontrola z predoslej verzie kodu (pocet namiesto zoznamu) - po uprave kodu ostala v session
        stav["cakajuce"] = cakajuce = None
    if not cakajuce:
        return
    if cakajuce["struktura"]:
        st.error(t("**Štruktúra:** YAML po úprave nie je v poriadku"))
        st.code("\n".join(preloz_vsetky(cakajuce["struktura"])), language=None)
    if cakajuce["obsah"]:
        st.warning(t("**Obsah — nové problémy** ({pocet}): vznikli touto úpravou", pocet=len(cakajuce["obsah"])))
        st.code("\n".join(preloz_vsetky(cakajuce["obsah"])), language=None)
    if cakajuce["stare"]:
        st.warning(t("**Obsah — už existujúce problémy** ({pocet}): boli v súbore pred úpravou",
                     pocet=len(cakajuce["stare"])))
        st.code("\n".join(preloz_vsetky(cakajuce["stare"])), language=None)
    _zobraz_only_warning(cakajuce.get("only_warning"))
    with st.expander(t("Zmeny v súbore")):
        st.code(rozdiel(stav["text"], cakajuce["text"]), language="diff")
    ulozit, zrusit = st.columns(2)
    if cakajuce["struktura"]:
        # z takeho YAMLu sa neda vygenerovat katalog (alebo by v nom cast ticho chybala) - neulozi sa
        st.info(t("Štruktúru treba opraviť, inak sa súbor neuloží."))
    else:
        st.info(t("Uložiť zmeny napriek týmto problémom?"))
        if ulozit.button(t("Uložiť aj tak"), key=f"uloz_aj_tak::{subor}", width="stretch"):
            _zapis(subor, kluc_stavu, stav, cakajuce["text"])
    if zrusit.button(t("Späť k úpravám"), key=f"zrusit::{subor}", width="stretch"):
        stav["cakajuce"] = None
        st.rerun()


def zalozka_editor(yaml_dir: Path):
    subory = yaml_subory(yaml_dir)
    subor = st.selectbox("YAML", subory, index=None, key="editor_subor", placeholder=t("Vyber možnosť"),
                         format_func=lambda s: str(s.relative_to(yaml_dir)))
    if subor is None:
        return

    # rozpracovany stav je v session; po zahodeni sa nacita zo suboru znova
    kluc_stavu = f"editor_stav::{subor}"
    stav = st.session_state.get(kluc_stavu)
    if stav and stav["dict"] == stav["povodny"] and subor.read_text(encoding="utf-8") != stav["text"]:
        # neupraveny subor sa zmenil na disku (iny program, skript) - nacita sa znova, inak by sa kontroloval stary
        st.session_state[f"editor_gen::{subor}"] = stav["gen"] + 1
        del st.session_state[kluc_stavu]
    if kluc_stavu not in st.session_state:
        st.session_state[kluc_stavu] = _nacitaj(subor)
    stav = st.session_state[kluc_stavu]
    yaml_dict = stav["dict"]

    # panel sa vyplni az po tabulkach, ktore aktualizuju `stav["dict"]`; inak by bol o jeden beh pozadu
    panel = st.container()

    kluc_zoznamu = kluc_specializacii(yaml_dict)
    spec_bloky = list((yaml_dict.get("spec") or {}))

    # obsah expanderov sa vykresli, len ked su otvorene (on_change="rerun" -> `.open`); kazdy blok ma
    # tabulky a vyber zo vsetkych predmetov, vsetky naraz by sa posielali do prehliadaca pri kazdom behu
    st.subheader(t("Hlavička"))
    hlavicka = st.expander(t("Upraviť hlavičku"), key=f"expander::{subor}::hlavicka", on_change="rerun")
    if hlavicka.open:
        with hlavicka:
            _uprav_hlavicku(subor, stav, {k: v for k, v in _hlavicka(yaml_dict, spec_bloky, kluc_zoznamu).items()
                                          if k in HLAVICKA and k != "only_warning"})

    if kluc_zoznamu:
        st.markdown(t("**Zoznam podoborov** (`{zoznam}`): {obsah}", zoznam=kluc_zoznamu,
                      obsah=_text(yaml_dict[kluc_zoznamu])))
    else:
        st.markdown(t("**Zoznam podoborov:** chýba (použije sa `single`)"))

    # predmety su v `base:` a v blokoch podla kluca `spec:`
    for blok in ["base"] + spec_bloky:
        pocet = len(riadky_bloku(yaml_dict.get(blok)))
        expander = st.expander(f"{_nazov_bloku(yaml_dict, blok, kluc_zoznamu)} ({pocet})",
                               expanded=blok in ("base", stav.get("otvorene")), key=f"expander::{subor}::{blok}",
                               on_change="rerun")
        if expander.open:
            with expander:
                _zobraz_blok(subor, stav, blok, kluc_zoznamu)

    nova_spec = st.expander(t("＋ Nová špecializácia"), key=f"expander::{subor}::nova_spec", on_change="rerun")
    if nova_spec.open:
        with nova_spec:
            _pridaj_spec(subor, stav)

    # rovnomenne volby v roznych blokoch musia mat rovnaky obsah - uprava jednej sa prenesie do ostatnych
    prepisane = zjednot_volby(stav["dict"], stav.setdefault("volby", obsahy_volieb(stav["povodny"])))
    if prepisane:
        for blok in prepisane:
            _novy_zaklad(stav, blok)
        st.rerun()

    with panel:
        if stav["cakajuce"] and stav["cakajuce"]["dict"] != yaml_dict:
            stav["cakajuce"] = None  # po dalsej uprave uz kontrola neplati
        zmenene = yaml_dict != stav["povodny"]
        hore, zahod, uloz = st.columns([4, 1, 1], vertical_alignment="center")
        hore.caption(t("Neuložené zmeny") if zmenene else t("Bez zmien"))
        if zahod.button(t("Zahodiť zmeny"), key=f"zahod::{subor}", disabled=not zmenene, width="stretch"):
            _zahod(subor, kluc_stavu)
        if uloz.button(t("Uložiť"), key=f"uloz::{subor}", disabled=not zmenene, type="primary", width="stretch"):
            _uloz(subor, kluc_stavu, stav, _ine_programy(subor, yaml_dir))
        if stav["cakajuce"]:
            _zobraz_cakajuce(subor, kluc_stavu, stav)
        else:  # priebezne: chyby aktualneho stavu (aj tie, co v subore boli uz pred upravou)
            chyby, only_warning = _aktualne_zistenia(yaml_dict, _ine_programy(subor, yaml_dir))
            _zobraz_chyby(chyby)
            _zobraz_only_warning(only_warning)
