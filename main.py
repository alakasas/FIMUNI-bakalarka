import sys
import yaml
from pathlib import Path
import logging
import tkinter as tk
from tkinter import filedialog
import streamlit as st
from streamlit.web import cli
import io
from contextlib import redirect_stdout
from datetime import datetime

from functions.porovnanie import nacitaj_studia, popis_studia, porovnaj as porovnaj_studia
from functions.yaml_to_json import yaml_to_json, preskakuje_base, SKIPBASE

logging.getLogger("streamlit.runtime.scriptrunner_utils.script_run_context").setLevel(logging.ERROR)

yaml_path = Path(__file__).resolve().parent / "yamls"
json_path = Path(__file__).resolve().parent / "generated_jsons"

json_path.mkdir(parents=True, exist_ok=True)

def obsahuje(zoznam, string):
    return any(x == string or (isinstance(x, dict) and string in x) for x in zoznam)

def find_subject():

    subject = str(st.session_state["subject_find"]).strip()
    result = []
    #(nameCZ, nameZameranieCZ, volba, type, SKIPBASE, bc/nmgr)


    yaml_dir = Path(__file__).resolve().parent / "yamls"
    # yaml_dir = Path(st.session_state["yaml_path_pole"])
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



def porovnaj():
    studia = {popis_studia(s): s for s in nacitaj_studia(Path(st.session_state["yaml_path_pole"]))}
    a, b = st.session_state.get("studium_a"), st.session_state.get("studium_b")
    if not a or not b or a == b:
        print("Vyber dve rozne studia")
        return
    print("\n".join(porovnaj_studia(studia[a], studia[b])))


def convert():
    yaml_dir = Path(st.session_state["yaml_path_pole"])
    json_dir = Path(st.session_state["json_path_pole"])
    json_dir.mkdir(parents=True, exist_ok=True)
    
    for yaml_subor in yaml_dir.rglob("*"):
        if yaml_subor.is_file() and yaml_subor.suffix.lower() in {".yaml", ".yml"}:
            ciel = json_dir / yaml_subor.with_suffix(".json").name
            if not ciel.exists() or st.session_state["prepisat"]:
                try:
                    yaml_to_json(yaml_subor, ciel)
                except Exception as chyba:
                    st.toast(f"Chyba pri {yaml_subor.name}: {chyba}")


def vyber_priecinok(kluc):
    root = tk.Tk()
    root.withdraw()
    root.wm_attributes("-topmost", 1)
    cesta = filedialog.askdirectory(master=root, initialdir=st.session_state[kluc])
    root.destroy()
    if cesta:
        st.session_state[kluc] = cesta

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

def zobraz_vystup(kluc):
    vystup = st.session_state.get(kluc)
    if vystup:
        st.code(vystup, language=None)

def main():
    st.set_page_config(layout="wide")
    st.session_state.setdefault("yaml_path_pole", str(yaml_path))
    st.session_state.setdefault("json_path_pole", str(json_path))
    st.session_state.setdefault("subject_find", "")
    st.session_state.setdefault("vypis", [])

    with st.sidebar:
        st.header("Nastavenia")
        st.text_input("Cesta k yaml suborom", key="yaml_path_pole")
        st.button("Zmeniť", key="change_yaml", on_click=spusti,
                  args=(None, vyber_priecinok, "yaml_path_pole"), use_container_width=True)
        st.text_input("Cesta k json suborom", key="json_path_pole")
        st.button("Zmeniť", key="change_json", on_click=spusti,
                  args=(None, vyber_priecinok, "json_path_pole"), use_container_width=True)
        st.checkbox("Prepísať existujúce JSON súbory", value=False, key="prepisat")

    zalozka_convert, zalozka_hladanie, zalozka_porovnanie = st.tabs(
        ["Konverzia", "Hľadanie predmetu", "Porovnanie štúdií"])

    with zalozka_convert:
        st.button("CONVERT", key="convert_to_json", on_click=spusti,
                  args=("vystup_convert", convert))

    with zalozka_hladanie:
        st.text_input("subor na vyhladanie", key="subject_find", on_change=spusti,
                      args=("vystup_hladanie", find_subject))

    with zalozka_porovnanie:
        studia = nacitaj_studia(Path(st.session_state["yaml_path_pole"]))
        nazvy = [popis_studia(s) for s in studia]
        sa, sb, tlacidlo = st.columns([3, 3, 1], vertical_alignment="bottom")
        sa.selectbox("Štúdium 1", nazvy, index=None, key="studium_a")
        sb.selectbox("Štúdium 2", nazvy, index=None, key="studium_b")
        tlacidlo.button("POROVNAJ", key="porovnaj_studia", on_click=spusti,
                        args=("vystup_porovnanie", porovnaj), use_container_width=True)
        with st.expander("Zoznam všetkých štúdií"):
            st.dataframe([{"program": s["program"], "zameranie": s["zameranie"], "subor": s["subor"]}
                          for s in studia], use_container_width=True, height=250)

    hlavicka, vymaz = st.columns([3, 1], vertical_alignment="bottom")
    hlavicka.subheader("Výpis")
    if vymaz.button("Vymazať", key="vymaz_historiu", use_container_width=True):
        st.session_state.vypis = []
    with st.container(border=True, height=500):
        for riadok in reversed(st.session_state.vypis):
            st.text(riadok)


if st.runtime.exists():
    
    main()
else:
    sys.argv = ["streamlit", "run", sys.argv[0], "--server.headless=false"]
    sys.exit(cli.main())