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

from functions.yaml_to_json import yaml_to_json

logging.getLogger("streamlit.runtime.scriptrunner_utils.script_run_context").setLevel(logging.ERROR)

RIADKY, STLPCE = 3, 3
yaml_path = Path(__file__).resolve().parent / "yamls"
json_path = Path(__file__).resolve().parent / "generated_jsons"

json_path.mkdir(parents=True, exist_ok=True)

def obsahuje(zoznam, string):
    return any(x == string or (isinstance(x, dict) and string in x) for x in zoznam)

def find_subject():

    subject = str(st.session_state["subject_find"]).strip()
    result = []
    #(nameCZ, nameZameranieCZ, volba, type)


    yaml_dir = Path(__file__).resolve().parent / "yamls"
    # yaml_dir = Path(st.session_state["yaml_path_pole"])
    for yaml_subor in yaml_dir.rglob("*"):
        if yaml_subor.is_file() and yaml_subor.suffix.lower() in {".yaml", ".yml"}:
            with open(yaml_subor, "r", encoding="utf-8") as file:
                yaml_dict = yaml.safe_load(file)

            for line in yaml_dict["base"]:
                if isinstance(line, str): # po normalizaci odstranit
                    if line == subject:
                        result.append((yaml_dict["nameCZ"], "", "", ""))

                else:        
                    for key, value in line.items():
                        if key == subject:
                            result.append((yaml_dict["nameCZ"], "", "", ""))
                        if key[0].islower() and isinstance(value, dict) and obsahuje(value["list"], subject):
                            result.append((yaml_dict["nameCZ"], "", value["list"], value["type"]))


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
                for line in yaml_dict[specialization]:
                    if isinstance(line, str): # po normalizaci odstranit
                        if line == subject:
                            result.append((yaml_dict["nameCZ"], yaml_dict["spec"][specialization]["nameCZ"], "", ""))

                    else:
                        for key, value in line.items():
                            if key == subject:
                                result.append((yaml_dict["nameCZ"], yaml_dict["spec"][specialization]["nameCZ"], "", ""))
                            if key[0].islower() and isinstance(value, dict) and obsahuje(value["list"], subject):
                                result.append((yaml_dict["nameCZ"], yaml_dict["spec"][specialization]["nameCZ"], value["list"], value["type"]))



    #vypis
    if result == []:
        print(f"Predmet {subject} sa nenasiel v ziadnom zamerani")
    else:
        print(f"Predmet {subject} je v zameraniach:")
        for nameCZ, nameZameranieCZ, volba, type in result:
            if nameZameranieCZ == "" and volba == "" and type == "":
                print(f"povinny v {nameCZ}")
            elif volba == "" and type == "":
                print(f"povinny v {nameCZ} - {nameZameranieCZ}")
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
                    print(f"volitelny v {nameCZ}, na vyber z {nazvy}, {vyber_str}")
                else:
                    print(f"volitelny v {nameCZ} - {nameZameranieCZ}, na vyber z {nazvy}, {vyber_str}")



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

def spusti(funkcia, *args):
    buffer = io.StringIO()
    try:
        with redirect_stdout(buffer):
            funkcia(*args)
    except Exception as e:
        print(f"CHYBA: {e}", file=buffer)
    log(f"{funkcia.__name__}\n{buffer.getvalue().strip()}")

def main():
    st.set_page_config(layout="wide")
    st.session_state.setdefault("yaml_path_pole", str(yaml_path))
    st.session_state.setdefault("json_path_pole", str(json_path))
    st.session_state.setdefault("subject_find", "")
    st.session_state.setdefault("vypis", [])

    pole, tlacidlo = st.columns([5, 1], vertical_alignment="bottom")
    pole.text_input("Cesta k yaml suborom", key="yaml_path_pole")
    tlacidlo.button("Zmeniť", key="change_yaml", on_click=spusti,
                    args=(vyber_priecinok, "yaml_path_pole"), use_container_width=True)

    pole, tlacidlo = st.columns([5, 1], vertical_alignment="bottom")
    pole.text_input("Cesta k json suborom", key="json_path_pole")
    tlacidlo.button("Zmeniť", key="change_json", on_click=spusti,
                    args=(vyber_priecinok,"json_path_pole"), use_container_width=True)

    tick_box, _ = st.columns([1, 5], vertical_alignment="bottom")   
    tick_box.checkbox("Prepísať existujúce JSON súbory", value=False, key="prepisat")

    tlacidlo, _ = st.columns([1, 5], vertical_alignment="bottom")
    tlacidlo.button("CONVERT", key="convert_to_json", on_click=spusti, args=(convert,), use_container_width=True)

    pole, _ = st.columns([1, 10], vertical_alignment="bottom")
    pole.text_input("subor na vyhladanie", key="subject_find", on_change=spusti, args=(find_subject,))

    hlavicka, vymaz = st.columns([3, 1], vertical_alignment="bottom")
    hlavicka.subheader("Výpis")
    if vymaz.button("Vymazať", use_container_width=True):
        st.session_state.vypis = []
    with st.container(border=True, height=600):
        for riadok in reversed(st.session_state.vypis):
            st.text(riadok)


    for r in range(RIADKY):
        for bunka in st.columns(STLPCE):
            bunka.container(border=True, height=150)


if st.runtime.exists():
    
    main()
else:
    sys.argv = ["streamlit", "run", sys.argv[0], "--server.headless=false"]
    sys.exit(cli.main())