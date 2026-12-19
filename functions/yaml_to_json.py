from pathlib import Path
from .pars_semester import pars_semester
import yaml
import json

# `planId` = uzol akreditacnej sablony studijneho planu v IS MU (v katalogu text). Plan so specializaciou,
# hlavny a vedlajsi ho ma v popise svojho planu (`POPIS_SPEC`); program, ktory je sam jedinym studijnym
# planom (zamerania `focs`), ho ma v hlavicke
PLAN_ID = "planId"
# hlavicka programu - kopiruje sa do katalogu v tomto poradi
HLAVICKA = ["nameCZ", "nameEN", "trace_status", "type", "garantuco", "garant",
            "lang", "descCZ", "gradCZ", "descEN", "gradEN", "reqs", PLAN_ID]
# popis specializacie - kopiruje sa do katalogu v tomto poradi
POPIS_SPEC = ["nameCZ", "nameEN", "planId", "descCZ", "recoCZ", "descEN", "recoEN", "focs"]
# udaje volby - kopiruju sa do katalogu v tomto poradi
UDAJE_VOLBY = ["type", "credits", "list", "refnCZ", "refnEN",
               "add_to_kontrolni_sablona"]
# kratky kluc v YAMLe -> kluc v katalogu; poradie je poradie v referencnych
# katalogoch ({"code","completion","credits","profile"} pri predmete,
# {"code","nazevCZ","nazevEN","credits"} pri zastupnom kode)
UDAJE_PREDMETU = {"completion": "completion", "nazevCZ": "nazevCZ",
                  "nazevEN": "nazevEN", "credits": "credits", "p": "profile"}
# polozka zoznamu je volba, nie predmet, ked ma niektory z tychto klucov
ZNAKY_VOLBY = ("list", "type", "refnCZ", "refnEN", "add_to_kontrolni_sablona")
# ak je prva polozka bloku specializacie tento retazec, specializacia
# do planu nedostane polozky z `base:` (znacka sama nie je predmet)
SKIPBASE = "SKIPBASE"


def preskakuje_base(yaml_dict, spec_name) -> bool:
    blok = yaml_dict.get(spec_name)
    return isinstance(blok, list) and bool(blok) and blok[0] == SKIPBASE


def rozober(polozka):
    """Polozka zoznamu v YAMLe -> (druh, nazov, udaje).

    Druh je "predmet" (`IB002: {p: Z, sem: 1}` alebo holy `IB002`),
    "volba" (`lang: {list: [...], ...}`), "text" (`textCZ:` + `textEN:`)
    alebo "odkaz" na inu volbu (`{choice: naval_bio}`).
    """
    if not isinstance(polozka, dict):
        return "predmet", polozka, {}
    if "textCZ" in polozka:
        return "text", None, polozka
    if list(polozka) == ["choice"]:
        return "odkaz", polozka["choice"], {}

    nazov, udaje = next(iter(polozka.items()))
    udaje = udaje or {}
    if any(znak in udaje for znak in ZNAKY_VOLBY):
        return "volba", nazov, udaje
    return "predmet", nazov, udaje


def predmet_do_katalogu(kod, udaje: dict) -> dict:
    """`IB002: {p: Z, sem: 1}` -> `{"code": "IB002", "profile": "Z"}`.

    `sem:` a `nobase:` su pokyny pre generator, do katalogu nepatria. Rovnako
    sa prehliadnu aj kluce, ktore katalog nepozna (poznamky typu `todo-profile`).
    """
    json_predmet = {"code": kod}
    for kluc, kluc_v_katalogu in UDAJE_PREDMETU.items():
        if kluc in udaje:
            json_predmet[kluc_v_katalogu] = udaje[kluc]
    return json_predmet


def yaml_to_json(input: Path, output: Path) -> None:
    json_dict = {}

    with open(input, "r", encoding="utf-8") as file:
        yaml_dict = yaml.safe_load(file)

    for key in HLAVICKA:
        if key in yaml_dict:
            json_dict[key] = yaml_dict[key]

    #add empty key to fill
    json_dict["base"] = []
    json_dict["choices"] = {}

    # focs / variants / specializations su tri nazvy pre to iste
    for key in ["focs", "variants", "specializations"]:
        if key in yaml_dict:
            json_dict[key] = yaml_dict[key]
            specialization_list = yaml_dict[key]
            break
    else:
        specialization_list = ["single"]

    json_dict["spec"] = {}

    #copypasete and prepare specs
    for spec_name, yaml_spec in yaml_dict["spec"].items():
        json_spec = {}
        for key in POPIS_SPEC:
            if key in yaml_spec:
                json_spec[key] = yaml_spec[key]
        json_spec["base"] = []
        if spec_name in specialization_list:

            json_spec["plan"] = {"1": [], "2": [], "3": [], "4": [], "5": [], "6": []}
            if yaml_dict["type"] != "bc":
                json_spec["plan"].pop("5")
                json_spec["plan"].pop("6")
        json_dict["spec"][spec_name] = json_spec

    skipbase_specs = {name for name in yaml_dict["spec"] if preskakuje_base(yaml_dict, name)}

    def add_to_plan(entry, semester, spec_name, z_base=False):
        #semester je bud "1,2/5,3" (semestre/kredity), alebo "dev:2 ops:1" (iny semester pre kazdu specializaciu)
        semester = str(semester)
        if ":" in semester:
            some_list = []
            for zameranie in semester.split(" "):
                semester_spec_name, spec_number = zameranie.split(":")
                some_list.append((semester_spec_name,) + pars_semester(spec_number))
        else:
            some_list = [(spec_name,) + pars_semester(semester)]

        for spec_name_in_list, semesters, kredits in some_list:
            if spec_name_in_list == "base":
                target_specs = [name for name in yaml_dict["spec"] if name in specialization_list]
            elif spec_name_in_list in specialization_list:
                target_specs = [spec_name_in_list]
            else:
                continue

            if z_base:
                target_specs = [name for name in target_specs if name not in skipbase_specs]

            for i in range(len(semesters)):
                for one_spec_name in target_specs:
                    entry_in_spec = dict(entry)
                    if kredits[i] is not None:
                        entry_in_spec["credits"] = kredits[i]
                    json_dict["spec"][one_spec_name]["plan"][semesters[i]].append(entry_in_spec)

    #base and specs
    for spec_name in (["base"] + list(yaml_dict["spec"].keys())):
        subjects_and_choices = json_dict["base"] if spec_name == "base" else json_dict["spec"][spec_name]["base"]

        z_base = spec_name == "base"
        for polozka in (yaml_dict.get(spec_name) or []):
            if polozka == SKIPBASE:
                continue
            druh, nazov, udaje = rozober(polozka)

            if druh == "predmet":
                if not udaje.get("nobase"):
                    subjects_and_choices.append(predmet_do_katalogu(nazov, udaje))

                #plan in specs
                if "sem" in udaje:
                    add_to_plan({"code": nazov}, udaje["sem"], spec_name, z_base)

            elif druh == "text":
                json_text = {k: v for k, v in udaje.items() if k not in ["sem", "nobase"]}
                if not udaje.get("nobase"):
                    subjects_and_choices.append(json_text)

                #plan in specs
                if "sem" in udaje:
                    add_to_plan(json_text, udaje["sem"], spec_name, z_base)

            elif druh == "odkaz":
                # `{choice: X}` priamo v bloku: volba X (definovana inde) patri aj do tohto bloku
                subjects_and_choices.append({"choice": nazov})

            elif druh == "volba":
                if not udaje.get("nobase"):
                    subjects_and_choices.append({"choice": nazov})

                #choices
                json_choice = {}
                for kluc in UDAJE_VOLBY:
                    if kluc in udaje:
                        json_choice[kluc] = udaje[kluc]

                if "list" in json_choice:
                    json_list = []
                    for v_zozname in json_choice["list"]:
                        druh_p, nazov_p, udaje_p = rozober(v_zozname)
                        if druh_p == "odkaz":
                            json_list.append({"choice": nazov_p})
                            continue

                        #predmet moze mat vlastny semester - patri do planu, ale nie do zoznamu volby
                        if "sem" in udaje_p:
                            v_plane = {"code": nazov_p}
                            for udaj in ["completion", "credits"]:
                                if udaj in udaje_p:
                                    v_plane[udaj] = udaje_p[udaj]
                            add_to_plan(v_plane, udaje_p["sem"], spec_name, z_base)

                        json_predmet = predmet_do_katalogu(nazov_p, udaje_p)
                        #predmet bez dalsich udajov sa zapisuje len ako "X"
                        json_list.append(json_predmet if len(json_predmet) > 1 else nazov_p)
                    json_choice["list"] = json_list

                json_dict["choices"][nazov] = json_choice

                #plan in specs
                if "sem" in udaje:
                    add_to_plan({"choice": nazov}, udaje["sem"], spec_name, z_base)

    with open(output, "w", encoding="utf-8") as file:
        json.dump(json_dict, file, indent=4, ensure_ascii=False)
