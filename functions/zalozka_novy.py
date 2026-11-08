"""Zalozka Vytvor novy: z vybranej sablony vznikne novy YAML pod zadanym nazvom, upravuje sa v Editore YAML."""
from pathlib import Path
import yaml
import streamlit as st

from .kontroly import yaml_subory
from .ulozenie import zapis

ZALOZKY = ["Konverzia", "Hľadanie predmetu", "Porovnanie štúdií", "Editor YAML", "Kontrola", "Vytvor nový"]
KLUC_ZALOZIEK = "hlavne_zalozky"
KLUC_EDITORA = "editor_subor"


def prepni_na_editor():
    """Po vytvoreni noveho YAMLu: predvybere ho v editore a prepne na jeho zalozku.

    Vola sa na zaciatku behu, pred vytvorenim widgetov `editor_subor` a zaloziek.
    """
    if "novy_subor" in st.session_state:
        st.session_state[KLUC_EDITORA] = st.session_state.pop("novy_subor")
        st.session_state[KLUC_ZALOZIEK] = "Editor YAML"


def _ciel(subor: Path, yaml_dir: Path) -> Path | None:
    """Cesta noveho suboru podla vyberu priecinka a nazvu (None, ked nazov chyba)."""
    # yaml_dir nemusi existovat (zmazany / presunuty) - `_vytvor` si ho vytvori
    priecinky = [yaml_dir] + (sorted(p for p in yaml_dir.iterdir() if p.is_dir()) if yaml_dir.is_dir() else [])
    typ = (yaml.safe_load(subor.read_text(encoding="utf-8")) or {}).get("type")  # `bc` / `nmgr` sedi s podpriecinkom
    predvolba = next((i for i, p in enumerate(priecinky) if p.name == typ), 0)
    stlpec_priecinok, stlpec_nazov = st.columns([1, 2])
    priecinok = stlpec_priecinok.selectbox("Priečinok", priecinky, index=predvolba,
                                           key=f"novy_priecinok::{subor}",
                                           format_func=lambda p: p.name if p != yaml_dir else "(koreň)")
    nazov = stlpec_nazov.text_input("Názov nového súboru", key=f"novy_nazov::{subor}",
                                    placeholder="napr. bc_nazov_cz").strip()
    nazov = Path(nazov).name  # bez cesty
    if not nazov:
        return None
    return priecinok / (nazov if nazov.lower().endswith((".yaml", ".yml")) else nazov + ".yaml")


def _vytvor(subor: Path, ciel: Path, yaml_dir: Path):
    if ciel.exists():
        st.error(f"Súbor {ciel.name} už existuje, nový ho neprepíše.")
        return
    # katalog sa vola podla nazvu suboru (`generated_jsons/<nazov>.json`) - rovnaky nazov v inom priecinku
    # by pri CONVERT ticho prepisal katalog toho druheho
    rovnaky = next((s for s in yaml_subory(yaml_dir) if s.stem == ciel.stem), None) if yaml_dir.is_dir() else None
    if rovnaky:
        st.error(f"Súbor s názvom {ciel.stem} už je v {rovnaky.parent.name}/ — katalógy by mali rovnaký názov.")
        return
    ciel.parent.mkdir(parents=True, exist_ok=True)
    zapis(ciel, subor.read_text(encoding="utf-8"))
    # widgety editora a zaloziek uz existuju, nastavia sa az na zaciatku dalsieho behu (`prepni_na_editor`)
    st.session_state["novy_subor"] = ciel
    st.toast(f"Vytvorené: {ciel.name}")
    st.rerun()


def zalozka_novy(sablony_dir: Path, yaml_dir: Path):
    subory = yaml_subory(sablony_dir)
    if not subory:
        st.info(f"V priečinku `{sablony_dir.name}` zatiaľ nie sú žiadne šablóny.")
        return
    subor = st.selectbox("Šablóna", subory, index=None, key="novy_sablona",
                         format_func=lambda s: str(s.relative_to(sablony_dir)))
    if subor is None:
        return
    ciel = _ciel(subor, yaml_dir)
    if st.button("Vytvoriť nový YAML", key=f"novy_vytvor::{subor}", type="primary", disabled=ciel is None):
        _vytvor(subor, ciel, yaml_dir)
    st.caption("Súbor je kópia šablóny; všetky úpravy sa robia po vytvorení v záložke Editor YAML.")
