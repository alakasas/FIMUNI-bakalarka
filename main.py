import sys
import yaml
from pathlib import Path
import logging
import streamlit as st
from streamlit.web import cli
import io
from contextlib import redirect_stdout
from datetime import datetime

from functions.editor_yaml import zalozka_editor, moznosti_vyberu, novy_beh
from functions.zalozka_kontrola import zalozka_kontrola, KLUC_DRUHU
from functions.zalozka_novy import zalozka_novy, prepni_na_editor, ZALOZKY, KLUC_ZALOZIEK
from functions.porovnanie import nacitaj_studia, popis_studia, porovnaj as porovnaj_studia, najpodobnejsi_priechod
from functions.yaml_to_json import yaml_to_json, preskakuje_base, SKIPBASE

logging.getLogger("streamlit.runtime.scriptrunner_utils.script_run_context").setLevel(logging.ERROR)

yaml_path = Path(__file__).resolve().parent / "yamls"
json_path = Path(__file__).resolve().parent / "generated_jsons"
sablony_path = Path(__file__).resolve().parent / "sablony_yaml"

json_path.mkdir(parents=True, exist_ok=True)

def obsahuje(zoznam, string):
    return any(x == string or (isinstance(x, dict) and string in x) for x in zoznam)

def find_subject():

    if not st.session_state.get("subject_find"):
        return
    subject = str(st.session_state["subject_find"]).strip()
    result = []
    #(nameCZ, nameZameranieCZ, volba, type, SKIPBASE, bc/nmgr)


    yaml_dir = Path(__file__).resolve().parent / "yamls"
    # yaml_dir = yaml_path
    for yaml_subor in yaml_dir.rglob("*"):
        if yaml_subor.is_file() and yaml_subor.suffix.lower() in {".yaml", ".yml"}:
            with open(yaml_subor, "r", encoding="utf-8") as file:
                yaml_dict = yaml.safe_load(file)

            # zamerania so SKIPBASE nepocitaju base - predmety z base v nich neplatia
            bez_base = [yaml_dict["spec"][nazov]["nameCZ"] for nazov in yaml_dict["spec"]
                        if preskakuje_base(yaml_dict, nazov)]
            okrem = ", ".join(bez_base)

            for line in yaml_dict["base"]:
                if isinstance(line, str): # po normalizaci odstranit
                    if line == subject:
                        result.append((yaml_dict["nameCZ"], "", "", "", okrem, yaml_dict["type"]))

                else:        
                    for key, value in line.items():
                        if key == subject:
                            result.append((yaml_dict["nameCZ"], "", "", "", okrem, yaml_dict["type"]))
                        if key[0].islower() and isinstance(value, dict) and obsahuje(value["list"], subject):
                            result.append((yaml_dict["nameCZ"], "", value["list"], value["type"], okrem, yaml_dict["type"]))


            specializations = []

            if "specializations" in yaml_dict:
                specializations = specializations + yaml_dict["specializations"]

            if "focs" in yaml_dict:
                specializations = specializations + yaml_dict["focs"]

            if "variants" in yaml_dict:
                specializations = specializations + yaml_dict["variants"]


            for info in yaml_dict["spec"].values():
                if "focs" in info:
                    specializations = specializations + info["focs"]

            for specialization in specializations:
                for line in (yaml_dict.get(specialization) or []):
                    if line == SKIPBASE:
                        continue
                    if isinstance(line, str): # po normalizaci odstranit
                        if line == subject:
                            result.append((yaml_dict["nameCZ"], yaml_dict["spec"][specialization]["nameCZ"], "", "", "", yaml_dict["type"]))

                    else:
                        for key, value in line.items():
                            if key == subject:
                                result.append((yaml_dict["nameCZ"], yaml_dict["spec"][specialization]["nameCZ"], "", "", "", yaml_dict["type"]))
                            if key[0].islower() and isinstance(value, dict) and obsahuje(value["list"], subject):
                                result.append((yaml_dict["nameCZ"], yaml_dict["spec"][specialization]["nameCZ"], value["list"], value["type"], "", yaml_dict["type"]))



    #vypis
    if result == []:
        print(f"Predmet {subject} sa nenasiel v ziadnom zamerani")
    else:
        print(f"Predmet {subject} je v zameraniach:")
        for nameCZ, nameZameranieCZ, volba, type, okrem, bc_or_nmgr in result:
            if okrem:
                nameCZ = f"{nameCZ} (okrem {okrem}, ktore base nepocita)"
            if nameZameranieCZ == "" and volba == "" and type == "":
                print(f"({bc_or_nmgr}) povinny v {nameCZ} ")
            elif volba == "" and type == "":
                print(f"({bc_or_nmgr}) povinny v {nameCZ} - {nameZameranieCZ}")
            elif volba != "" and type != "":
                nazvy = []
                for prvok in volba:
                    if isinstance(prvok, dict):
                        nazvy.extend(prvok.keys())
                    else:
                        nazvy.append(prvok)

                type_split = type.split(":",1)
                if type_split[0] != "0":
                    vyber_str = f"povinne {type_split[0]} predmetov zo zoznamu"
                else:
                    vyber_str = f"povinne {type_split[1]} kreditov zo zoznamu"

                if nameZameranieCZ == "":
                    print(f"({bc_or_nmgr}) volitelny v {nameCZ}, na vyber z {nazvy}, {vyber_str}")
                else:
                    print(f"({bc_or_nmgr}) volitelny v {nameCZ} - {nameZameranieCZ}, na vyber z {nazvy}, {vyber_str}")



NAJPODOBNEJSI = "Najpodobnejší priechod"


def porovnaj():
    studia = {popis_studia(s): s for s in nacitaj_studia(yaml_path)}
    a, b = st.session_state.get("studium_a"), st.session_state.get("studium_b")
    if not a or not b or a == b:
        print("Vyber dve rozne studia")
        return
    if st.session_state.get("sposob_porovnania") == NAJPODOBNEJSI:
        print("\n".join(najpodobnejsi_priechod(studia[a], studia[b])))
    else:
        print("\n".join(porovnaj_studia(studia[a], studia[b])))


def convert():
    yaml_dir = yaml_path
    json_dir = json_path
    prepisat = st.session_state["prepisat"]

    zmenene = []
    for yaml_subor in sorted(yaml_dir.rglob("*")):
        if yaml_subor.is_file() and yaml_subor.suffix.lower() in {".yaml", ".yml"}:
            ciel = json_dir / yaml_subor.with_suffix(".json").name
            if ciel.exists() and not prepisat:
                continue
            predtym = ciel.read_bytes() if ciel.exists() else None
            try:
                yaml_to_json(yaml_subor, ciel)
            except Exception as chyba:
                st.toast(f"Chyba pri {yaml_subor.name}: {chyba}")
                print(f"CHYBA pri {yaml_subor.name}: {chyba}")
                continue
            if ciel.read_bytes() != predtym:
                zmenene.append(ciel.name)

    if zmenene:
        st.session_state["convert_warning"] = None
        print("Zmenene alebo nove JSONy: " + ", ".join(zmenene))
    else:
        varovanie = "WARNING: ziadny JSON sa nezmenil" + (
            "" if prepisat else " (existujuce JSONy sa neprepisuju - zaskrtni Prepisat)")
        st.session_state["convert_warning"] = varovanie
        print(varovanie)


def log(text):
    cas = datetime.now().strftime("%H:%M:%S")
    st.session_state.vypis.append(f"[{cas}] {text}")

def spusti(kluc, funkcia, *args):
    """Zavola funkciu, jej vystup ulozi pod `kluc` (zobrazi ho zalozka) a do historie."""
    buffer = io.StringIO()
    try:
        with redirect_stdout(buffer):
            funkcia(*args)
    except Exception as e:
        print(f"CHYBA: {e}", file=buffer)
    vystup = buffer.getvalue().strip()
    if kluc:
        st.session_state[kluc] = vystup
    log(f"{funkcia.__name__}\n{vystup}")

def zobraz_historiu(zalozka):
    """Historia vystupov; zobrazuje sa len v zalozkach, ktore do nej pisu."""
    hlavicka, vymaz = st.columns([3, 1], vertical_alignment="bottom")
    hlavicka.subheader("Výpis")
    if vymaz.button("Vymazať", key=f"vymaz_historiu::{zalozka}", use_container_width=True):
        st.session_state.vypis = []
    with st.container(border=True, height=500):
        for riadok in reversed(st.session_state.vypis):
            st.text(riadok)

def zobraz_vystup(kluc):
    vystup = st.session_state.get(kluc)
    if vystup:
        st.code(vystup, language=None)

# vyber vo widgetoch; widgety skrytej zalozky sa nevykresluju a Streamlit by ich hodnoty zahodil
ZACHOVANE = {"prepisat", "subject_find", "studium_a", "studium_b", "sposob_porovnania", "editor_subor",
             "kontrola_subory", "novy_sablona"}


def zachovaj_vyber():
    """Priradenie do session prevezme hodnotu widgetu ako vlastnu - prezije beh, v ktorom sa widget nevykreslil."""
    for kluc in list(st.session_state):
        if kluc in ZACHOVANE or str(kluc).startswith(("expander::", KLUC_DRUHU)):
            st.session_state[kluc] = st.session_state[kluc]


def main():
    st.set_page_config(layout="wide")
    st.session_state.setdefault("vypis", [])
    novy_beh()

    prepni_na_editor()
    zachovaj_vyber()
    # vykresli sa len otvorena zalozka (on_change="rerun" -> `.open`); inak by kazdy beh kreslil vsetky
    zalozka_convert, zalozka_hladanie, zalozka_porovnanie, zalozka_editor_yaml, zalozka_kontrolna, zalozka_novy_yaml = st.tabs(
        ZALOZKY, key=KLUC_ZALOZIEK, on_change="rerun")

    if zalozka_convert.open:
        with zalozka_convert:
            st.checkbox("Prepísať existujúce JSON súbory", value=False, key="prepisat")
            st.button("CONVERT", key="convert_to_json", on_click=spusti,
                      args=("vystup_convert", convert))
            if st.session_state.get("convert_warning"):
                st.warning(st.session_state["convert_warning"])
            zobraz_historiu("convert")

    if zalozka_hladanie.open:
        with zalozka_hladanie:
            moznosti = moznosti_vyberu()
            # rovnaky vyber ako pri pridavani predmetu v editore YAML
            st.selectbox("Predmet na vyhľadanie (kód alebo názov)", list(moznosti), index=None, key="subject_find",
                         accept_new_options=True, format_func=lambda k: moznosti.get(k, k),
                         on_change=spusti, args=("vystup_hladanie", find_subject))
            zobraz_historiu("hladanie")

    if zalozka_porovnanie.open:
        with zalozka_porovnanie:
            studia = nacitaj_studia(yaml_path)
            nazvy = [popis_studia(s) for s in studia]
            sa, sb, tlacidlo = st.columns([3, 3, 1], vertical_alignment="bottom")
            sa.selectbox("Štúdium 1", nazvy, index=None, key="studium_a")
            sb.selectbox("Štúdium 2", nazvy, index=None, key="studium_b")
            st.radio("Spôsob porovnania", ["Spoločné a samostatné", NAJPODOBNEJSI], key="sposob_porovnania",
                     horizontal=True, help="Najpodobnejší priechod vyberá z volieb predmety, ktoré sa dajú "
                     "zapísať v oboch štúdiách, do spoločného zoznamu a voľby o ne zníži.")
            tlacidlo.button("POROVNAJ", key="porovnaj_studia", on_click=spusti,
                            args=("vystup_porovnanie", porovnaj), use_container_width=True)
            with st.expander("Zoznam všetkých štúdií"):
                st.dataframe([{"program": s["program"], "zameranie": s["zameranie"], "subor": s["subor"]}
                              for s in studia], use_container_width=True, height=250)
            zobraz_historiu("porovnanie")

    if zalozka_editor_yaml.open:
        with zalozka_editor_yaml:
            zalozka_editor(yaml_path)

    if zalozka_kontrolna.open:
        with zalozka_kontrolna:
            zalozka_kontrola(yaml_path)

    if zalozka_novy_yaml.open:
        with zalozka_novy_yaml:
            zalozka_novy(sablony_path, yaml_path)


if st.runtime.exists():
    
    main()
else:
    sys.argv = ["streamlit", "run", sys.argv[0], "--server.headless=false"]
    sys.exit(cli.main())