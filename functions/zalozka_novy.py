"""Zalozka Vytvor novy: z vybranej sablony vznikne novy YAML pod zadanym nazvom, upravuje sa v Editore YAML."""
from pathlib import Path
import yaml
import streamlit as st

from .jazyk import t
from .kontroly import yaml_subory
from .preklady import PREKLADY
from .ulozenie import zapis

# nazvy zaloziek; v session (`KLUC_ZALOZIEK`) je otvorena zalozka pod nazvom v jazyku rozhrania
ZALOZKY = ["Konverzia", "Hľadanie predmetu", "Porovnanie štúdií", "Editor YAML", "Kontrola", "Vytvor nový"]
KLUC_ZALOZIEK = "hlavne_zalozky"
KLUC_EDITORA = "editor_subor"
KLUC_PRIECINKA_NOVEHO = "novy_priecinok::"
KLUC_NAZVU_NOVEHO = "novy_nazov::"


def otvorena_zalozka():
    """Zalozka zapamatana pod nazvom v inom jazyku (po prepnuti) -> nazov v aktualnom; pred vytvorenim zaloziek."""
    otvorena = st.session_state.get(KLUC_ZALOZIEK)
    if otvorena is None or otvorena in [t(zalozka) for zalozka in ZALOZKY]:
        return
    for zalozka in ZALOZKY:
        if otvorena == zalozka or otvorena in PREKLADY[zalozka].values():
            st.session_state[KLUC_ZALOZIEK] = t(zalozka)


def prepni_na_editor():
    """Po vytvoreni noveho YAMLu: predvybere ho v editore a prepne na jeho zalozku.

    Vola sa na zaciatku behu, pred vytvorenim widgetov `editor_subor` a zaloziek.
    """
    if "novy_subor" in st.session_state:
        st.session_state[KLUC_EDITORA] = st.session_state.pop("novy_subor")
        st.session_state[KLUC_ZALOZIEK] = t("Editor YAML")


def _ciel(subor: Path, yaml_dir: Path) -> Path | None:
    """Cesta noveho suboru podla vyberu priecinka a nazvu (None, ked nazov chyba)."""
    # yaml_dir nemusi existovat (zmazany / presunuty) - `_vytvor` si ho vytvori
    priecinky = [yaml_dir] + (sorted(p for p in yaml_dir.iterdir() if p.is_dir()) if yaml_dir.is_dir() else [])
    typ = (yaml.safe_load(subor.read_text(encoding="utf-8")) or {}).get("type")  # `bc` / `nmgr` sedi s podpriecinkom
    kluc_priecinka = f"{KLUC_PRIECINKA_NOVEHO}{subor}"
    if st.session_state.get(kluc_priecinka) not in priecinky:
        st.session_state[kluc_priecinka] = next((p for p in priecinky if p.name == typ), yaml_dir)
    koren = t("(koreň)")
    stlpec_priecinok, stlpec_nazov = st.columns([1, 2])
    priecinok = stlpec_priecinok.selectbox(t("Priečinok"), priecinky, key=kluc_priecinka,
                                           format_func=lambda p: p.name if p != yaml_dir else koren)
    nazov = stlpec_nazov.text_input(t("Názov nového súboru"), key=f"{KLUC_NAZVU_NOVEHO}{subor}",
                                    placeholder=t("napr. bc_nazov_cz")).strip()
    nazov = Path(nazov).name  # bez cesty
    if not nazov:
        return None
    return priecinok / (nazov if nazov.lower().endswith((".yaml", ".yml")) else nazov + ".yaml")


def _vytvor(subor: Path, ciel: Path, yaml_dir: Path):
    if ciel.exists():
        st.error(t("Súbor {subor} už existuje, nový ho neprepíše.", subor=ciel.name))
        return
    # katalog sa vola podla nazvu suboru (`generated_jsons/<nazov>.json`) - rovnaky nazov v inom priecinku
    # by pri CONVERT ticho prepisal katalog toho druheho
    rovnaky = next((s for s in yaml_subory(yaml_dir) if s.stem == ciel.stem), None) if yaml_dir.is_dir() else None
    if rovnaky:
        st.error(t("Súbor s názvom {nazov} už je v {priecinok}/ — katalógy by mali rovnaký názov.",
                   nazov=ciel.stem, priecinok=rovnaky.parent.name))
        return
    ciel.parent.mkdir(parents=True, exist_ok=True)
    zapis(ciel, subor.read_text(encoding="utf-8"))
    # widgety editora a zaloziek uz existuju, nastavia sa az na zaciatku dalsieho behu (`prepni_na_editor`)
    st.session_state["novy_subor"] = ciel
    st.toast(t("Vytvorené: {subor}", subor=ciel.name))
    st.rerun()


def zalozka_novy(sablony_dir: Path, yaml_dir: Path):
    subory = yaml_subory(sablony_dir)
    if not subory:
        st.info(t("V priečinku `{priecinok}` zatiaľ nie sú žiadne šablóny.", priecinok=sablony_dir.name))
        return
    subor = st.selectbox(t("Šablóna"), subory, index=None, key="novy_sablona", placeholder=t("Vyber možnosť"),
                         format_func=lambda s: str(s.relative_to(sablony_dir)))
    if subor is None:
        return
    ciel = _ciel(subor, yaml_dir)
    if st.button(t("Vytvoriť nový YAML"), key=f"novy_vytvor::{subor}", type="primary", disabled=ciel is None):
        _vytvor(subor, ciel, yaml_dir)
    st.caption(t("Súbor je kópia šablóny; všetky úpravy sa robia po vytvorení v záložke Editor YAML."))
