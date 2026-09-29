from pathlib import Path
from .pars_semester import pars_semester
import yaml
import json

def yaml_to_json(input: Path, output: Path) -> None:
    json_dict = {}

    with open(input, "r", encoding="utf-8") as file:
        yaml_dict = yaml.safe_load(file)

    #copypaste start
    for key in ["nameCZ","nameEN","trace_status","type","garantuco","garant","lang","descCZ","gradCZ","descEN","gradEN","reqs"]:
        try:
            json_dict[key] = yaml_dict[key]
        except:
            continue

    #add empty key to fill
    json_dict["base"] = []
    json_dict["choices"] = {}


    if "focs" in yaml_dict:
        json_dict["focs"] = yaml_dict["focs"]
        specialization_list = yaml_dict["focs"]
    elif "variants" in yaml_dict:
        json_dict["variants"] = yaml_dict["variants"]
        specialization_list = yaml_dict["variants"]
    elif "specializations" in yaml_dict:
        json_dict["specializations"] = yaml_dict["specializations"]
        specialization_list = yaml_dict["specializations"]
    else:
        specialization_list = ["single"]

    json_dict["spec"] = {}


    #copypasete and prepare specs
    for spec_name, yaml_spec in yaml_dict["spec"].items():
        json_spec = {}
        for key in ["nameCZ","nameEN","descCZ","recoCZ","descEN","recoEN", "focs"]:
            try: 
                json_spec[key] = yaml_spec[key]
            except:
                continue
        json_spec["base"] = []
        if spec_name in specialization_list:

            json_spec["plan"] = {"1":[],"2":[],"3":[],"4":[],"5":[],"6":[]}
            if yaml_dict["type"] != "bc":
                json_spec["plan"].pop("5")
                json_spec["plan"].pop("6")
        json_dict["spec"][spec_name] = json_spec
    
    def add_to_plan(entry, semester, spec_name):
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

            for i in range(len(semesters)):
                for one_spec_name in target_specs:
                    entry_in_spec = dict(entry)
                    if kredits[i] is not None:
                        entry_in_spec["credits"] = kredits[i]
                    json_dict["spec"][one_spec_name]["plan"][semesters[i]].append(entry_in_spec)

    #base and specs
    for spec_name in (["base"] + list(yaml_dict["spec"].keys()) ):
        if spec_name == "single":
            continue
        subjects_and_choices = json_dict["base"] if spec_name == "base" else json_dict["spec"][spec_name]["base"]

        for key in yaml_dict[spec_name]:
            if "code" in key:
                json_subject = {}
                json_subject["code"] = key["code"]
                for extra in ["completion", "credits", "profile"]:
                    if extra in key:
                        json_subject[extra] = key[extra]
                if "skip" not in key or "json_base" not in key["skip"]:
                    subjects_and_choices.append(json_subject)

                #plan in specs
                if "semester" in key:
                    add_to_plan({"code": key["code"]}, key["semester"], spec_name)

            elif "textCZ" in key:
                json_text = {k: v for k, v in key.items() if k not in ["semester", "skip"]}
                if "skip" not in key or "json_base" not in key["skip"]:
                    subjects_and_choices.append(json_text)

                #plan in specs
                if "semester" in key:
                    add_to_plan(json_text, key["semester"], spec_name)

            else: 
                choice, yaml_choice = next(iter(key.items()))

                if "skip" not in yaml_choice or "json_base" not in yaml_choice["skip"]:
                    subjects_and_choices.append({"choice": choice})

                #choices
                json_choice = {}
                for name in ["type","credits","list","refnCZ","refnEN","add_to_kontrolni_sablona"]:
                    try:
                        json_choice[name] = yaml_choice[name]
                    except:
                        continue

                if "list" in json_choice:
                    json_list = []
                    for subject in json_choice["list"]:
                        if isinstance(subject, dict):
                            #ukonceni je udaj len pre kontrolne a akreditacne sablony
                            subject = {k: v for k, v in subject.items() if k not in ("ukonceni", "min_kredit")}
                            #predmet moze mat vlastny semester - patri do planu, ale nie do zoznamu volby
                            if "semester" in subject:
                                v_plane = {"code": subject["code"]}
                                for extra in ["completion", "credits"]:
                                    if extra in subject:
                                        v_plane[extra] = subject[extra]
                                add_to_plan(v_plane, subject.pop("semester"), spec_name)
                            #{code: X} bez dalsich udajov sa zapisuje len ako "X"
                            if list(subject) == ["code"]:
                                subject = subject["code"]
                        json_list.append(subject)
                    json_choice["list"] = json_list

                json_dict["choices"][choice] = json_choice

                #plan in specs
                if "semester" in yaml_choice:
                    add_to_plan({"choice": choice}, yaml_choice["semester"], spec_name)


    with open(output, "w", encoding="utf-8") as file:
        json.dump(json_dict, file, indent=4, ensure_ascii=False)
        
    
