"""Zalozka Konverzia: oba smery prevodu, YAML -> JSON a JSON -> YAML.

Vysledok sa neukazuje ako vypis riadkov, ale ako **pocty suborov** (`st.metric`):
kolko katalogov vzniklo, kolko sa zmenilo a kolko zostalo rovnakych - pri 21
programoch je na prvy pohlad zaujimave len to, ci sa nieco zmenilo. **Ktore to boli**,
povie tlacidlo pod cislom (`st.popover`): vysledok drzi ku kazdemu poctu zoznam nazvov
(`nove`, `zmenene`, `nezmenene`, `preskocene` su zoznamy, pocet je ich dlzka). Co by sa
inak stratilo, ma vlastne miesto: chyby (subor sa nepreviedol) a poznamky prevodu
(zaznam, ktory sa do YAMLu zapisat nedal) sa vypisuju pod poctami.

Co sa ma stat so suborom, ktory v cielovom priecinku uz je, si clovek vyberie nad
tlacidlami (preskocit / premenovat - cislo na konci nazvu / prepisat).

Ktore subory sa prevadzaju, sa vybera pod tlacidlom prislusneho smeru (vlastny vyber
pre kazdy smer, nic nevybrane = vsetky subory zdrojoveho priecinka).
"""

from datetime import datetime
from pathlib import Path
import streamlit as st

from .jazyk import preloz_vsetky, sprava, t
from .yaml_to_json import yaml_to_json
from .json_to_yaml import json_to_yaml

# vysledok poslednej konverzie (jeden pre oba smery, ukazuje sa pod tlacidlami)
KLUC_VYSLEDKU = "vysledok_konverzie"
# co so suborom, ktory uz existuje (jedno nastavenie pre oba smery; main.py ho zachovava pri prepnuti zalozky)
KLUC_ZHODY = "pri_zhode"
PRESKOCIT, PREMENOVAT, PREPISAT = "preskocit", "premenovat", "prepisat"

SMERY = {
    "yaml_json": {"popis": "YAML → JSON", "vstup": "YAML", "zdroj": "yaml", "ciel": "json",
                  "pripony": {".yaml", ".yml"}, "vystup": ".json", "funkcia": yaml_to_json,
                  "kluc": "convert_to_json", "vyber": "konverzia_vyber_yaml"},
    "json_yaml": {"popis": "JSON → YAML", "vstup": "JSON", "zdroj": "json", "ciel": "yaml",
                  "pripony": {".json"}, "vystup": ".yaml", "funkcia": json_to_yaml,
                  "kluc": "convert_to_yaml", "vyber": "konverzia_vyber_json"},
}
# vyber suborov kazdeho smeru (main.py ich zachovava pri prepnuti zalozky)
KLUCE_VYBERU = {nastavenie["vyber"] for nastavenie in SMERY.values()}
# tenka svisla ciara medzi stlpcami smerov, aby bolo vidiet, ze su oddelene
CIARA = '<div style="border-left: 1px solid rgba(128, 128, 128, .4); height: 100%; min-height: 6.5rem; width: 0; margin: 0 auto"></div>'


def zdrojove_subory(smer: str, koren: Path) -> list[Path]:
    """Subory zdrojoveho priecinka, ktore sa daju previest tymto smerom (ponuka vyberu = co prevedie `konvertuj`)."""
    zdroj = koren / SMERY[smer]["zdroj"]
    if not zdroj.is_dir():
        return []
    return [subor for subor in sorted(zdroj.rglob("*"))
            if subor.is_file() and subor.suffix.lower() in SMERY[smer]["pripony"]]


def volny_nazov(subor: Path) -> Path:
    """Prva cesta `nazov_1`, `nazov_2`, ..., ktora este neexistuje."""
    cislo = 1
    while (novy := subor.with_name(f"{subor.stem}_{cislo}{subor.suffix}")).exists():
        cislo += 1
    return novy


def konvertuj(smer: str, koren: Path) -> None:
    """Prevedie vybrane subory jednym smerom (nic nevybrane = vsetky); vysledok ulozi do session
    (vykresli ho zalozka)."""
    nastavenie = SMERY[smer]
    zdroj, ciel_adresar = koren / nastavenie["zdroj"], koren / nastavenie["ciel"]
    pri_zhode = st.session_state.get(KLUC_ZHODY, PRESKOCIT)
    vybrane = sorted(st.session_state.get(nastavenie["vyber"]) or [])
    # nove / zmenene / nezmenene / preskocene su zoznamy nazvov vystupov, nie pocty - pocet je ich dlzka
    vysledok = {"smer": smer, "cas": datetime.now().strftime("%H:%M:%S"), "vybrane": len(vybrane), "nove": [],
                "zmenene": [], "nezmenene": [], "preskocene": [], "premenovane": [], "chyby": [], "poznamky": []}
    st.session_state[KLUC_VYSLEDKU] = vysledok

    if not zdroj.is_dir():
        vysledok["chyby"].append(sprava("priečinok {priecinok} neexistuje", priecinok=f"{nastavenie['zdroj']}/"))
        return
    ciel_adresar.mkdir(parents=True, exist_ok=True)

    ciele = {}  # vystup -> subor, z ktoreho vznikol; podpriecinky zdroja sa do ciela neprenasaju
    for subor in vybrane or zdrojove_subory(smer, koren):
        ciel = ciel_adresar / subor.with_suffix(nastavenie["vystup"]).name
        premenovany = False
        if ciel.exists() and pri_zhode == PREMENOVAT:
            ciel, premenovany = volny_nazov(ciel), True
        elif ciel in ciele:  # inak by druhy subor prveho ticho prepisal (alebo sa ticho preskocil)
            vysledok["chyby"].append(sprava("{subor}: {vystup} už vzniká z {iny}", subor=str(subor.relative_to(zdroj)),
                                            vystup=ciel.name, iny=str(ciele[ciel].relative_to(zdroj))))
            continue
        ciele[ciel] = subor
        if ciel.exists() and pri_zhode != PREPISAT:
            vysledok["preskocene"].append(ciel.name)
            continue
        predtym = ciel.read_bytes() if ciel.exists() else None
        try:
            # jeden pokazeny subor nesmie zhodit cely beh
            poznamky = nastavenie["funkcia"](subor, ciel) or []
        except Exception as chyba:
            vysledok["chyby"].append(f"{subor.name}: {type(chyba).__name__}: {chyba}")
            continue
        vysledok["poznamky"] += [sprava("{subor}: {poznamka}", subor=subor.name, poznamka=poznamka)
                                 for poznamka in poznamky]
        if premenovany:
            vysledok["premenovane"].append(ciel.name)
        if predtym is None:
            vysledok["nove"].append(ciel.name)
        elif ciel.read_bytes() != predtym:
            vysledok["zmenene"].append(ciel.name)
        else:
            vysledok["nezmenene"].append(ciel.name)


def _zobraz_vysledok(vysledok: dict) -> None:
    nastavenie = SMERY[vysledok["smer"]]
    preskocene = set(vysledok["preskocene"])
    bez_zmeny = vysledok["nezmenene"] + vysledok["preskocene"]
    # posledny pocet su chyby: tie maju pod poctami celu hlasku, zoznam nazvov by nic nepridal
    skupiny = [(t("Nové"), vysledok["nove"], True), (t("Zmenené"), vysledok["zmenene"], True),
               (t("Bez zmeny"), bez_zmeny, True), (t("Chyby"), vysledok["chyby"], False)]
    spolu = sum(len(subory) for _, subory, _ in skupiny)

    with st.container(border=True):
        popis_poctu = (t("vybraných súborov: {pocet}", pocet=spolu) if vysledok.get("vybrane")
                       else t("súborov: {pocet}", pocet=spolu))
        st.caption(f"**{nastavenie['popis']}** · {nastavenie['zdroj']}/ → {nastavenie['ciel']}/ "
                   f"· {popis_poctu} · {vysledok['cas']}")
        for stlpec, (nazov, subory, rozpis) in zip(st.columns(4), skupiny):
            stlpec.metric(nazov, len(subory))
            if subory and rozpis:  # ktore to boli - pocet sam to nepovie
                with stlpec.popover(t("ktoré?")):
                    st.markdown("\n".join(
                        f"- `{nazov_suboru}`" + (f" — {t('preskočený')}" if nazov_suboru in preskocene else "")
                        for nazov_suboru in subory))

        if vysledok["preskocene"] and not vysledok["chyby"]:
            st.caption(t("Preskočené existujúce súbory: {pocet} — čo sa s nimi má stať, sa dá zmeniť nad tlačidlami.",
                         pocet=len(vysledok["preskocene"])))
        if vysledok.get("premenovane"):  # vysledok z predoslej verzie kodu ho nema
            st.caption(t("Uložené pod novým názvom: {subory}",
                         subory=", ".join(f"`{nazov}`" for nazov in vysledok["premenovane"])))
        if vysledok["chyby"]:
            st.error(t("Nepreviedlo sa:") + "\n" + "\n".join(f"- {x}" for x in preloz_vsetky(vysledok["chyby"])))
        if vysledok["poznamky"]:
            st.warning(t("Do YAMLu sa nedalo zapísať:") + "\n"
                       + "\n".join(f"- {x}" for x in preloz_vsetky(vysledok["poznamky"])))


def zalozka_konverzia(koren: Path) -> None:
    moznosti = {PRESKOCIT: t("Preskočiť"), PREMENOVAT: t("Premenovať"),
                PREPISAT: t("Prepísať")}
    st.radio(t("Keď súbor s rovnakým názvom už existuje"), list(moznosti), key=KLUC_ZHODY, format_func=moznosti.get,
             horizontal=True, help=t("Platí pre oba smery. Nový súbor dostane prvé voľné číslo, napr. `bc_prog_cz_1.yaml`; "
                                     "pôvodný ostane bez zmeny."))
    vlavo, stred, vpravo = st.columns([1, 0.08, 1])
    stred.html(CIARA)
    for stlpec, (smer, nastavenie) in zip((vlavo, vpravo), SMERY.items()):
        stlpec.button(nastavenie["popis"], key=nastavenie["kluc"], on_click=konvertuj,
                      args=(smer, koren), width="stretch",
                      help=f"{nastavenie['zdroj']}/ → {nastavenie['ciel']}/")
        zdroj = koren / nastavenie["zdroj"]
        stlpec.multiselect(t("Súbory {co} na prevod (nič nevybrané = všetky)", co=nastavenie["vstup"]),
                           zdrojove_subory(smer, koren), key=nastavenie["vyber"], placeholder=t("Vyber možnosti"),
                           format_func=lambda subor, zdroj=zdroj: str(subor.relative_to(zdroj)))
    vysledok = st.session_state.get(KLUC_VYSLEDKU)
    if vysledok:
        _zobraz_vysledok(vysledok)
