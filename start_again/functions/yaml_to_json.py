from pathlib import Path
from pars_semester import pars_semester
import yaml
import json

def yaml_to_json(input: Path, output: Path) -> None:
    json_dict = {}

    with open(input, "r") as file:
        yaml_dict = yaml.safe_load(file)

    #copypaste start
    for key in ["nameCZ","nameEN","trace_status","type","garantuco","garant","lang","descCZ","gradCZ","descEN","gradEN","reqs"]:
        json_dict[key] = yaml_dict[key]

    #add empty key to fill
    json_dict["base"] = []
    json_dict["choices"] = {}
    json_dict["spec"] = {}

    #copypasete and prepare specs
    for spec_name, yaml_spec in yaml_dict["spec"].items():
        json_spec = {}
        for key in ["nameCZ","nameEN","descCZ","recoCZ","descEN","recoEN"]:
            json_spec[key] = yaml_spec[key]
        json_spec["base"] = []
        json_spec["plan"] = {"1":[],"2":[],"3":[],"4":[],"5":[],"6":[]}
        if yaml_dict["type"] != "bc":
            json_spec["plan"].pop("5")
            json_spec["plan"].pop("6")
        json_dict["spec"][spec_name] = json_spec

    
    #base and specs
    for spec_name in (["base"] + list(yaml_dict["spec"].keys())):
        subjects_and_choices = json_dict["base"] if spec_name == "base" else json_dict["spec"][spec_name]["base"]

        for key in yaml_dict[spec_name]:
            if "code" in key:
                json_subject = {}
                json_subject["code"] = key["code"]
                if "profile" in key:
                    json_subject["profile"] = key["profile"]
                subjects_and_choices.append(json_subject)

                #plan in specs
                if "semester" in key:
                    
                    semester = str(key["semester"])
                    semesters, kredits = pars_semester(semester)
                    for i in range(len(semesters)):
                        json_subject_in_spec = {"code": key["code"]}
                        if kredits[i] is not None:
                            json_subject_in_spec["credits"] = kredits[i]
                        if spec_name == "base":
                            for spec_name in yaml_dict["spec"].keys():
                                json_dict["spec"][spec_name]["plan"][semesters[i]].append(json_subject_in_spec)
                        json_dict["spec"][spec_name]["plan"][semesters[i]].append(json_subject_in_spec)

            else: 
                choice, yaml_choice = next(iter(key.items()))
                subjects_and_choices.append({"choice": choice})

                #choices
                json_choice = {}
                for name in ["type","list","refnCZ","refnEN"]:
                    json_choice[name] = yaml_choice[name]
                json_dict["choices"][choice] = json_choice

                #plan in specs
                if "semester" in yaml_choice:
                    semester = str(yaml_choice["semester"])
                    semesters, kredits = pars_semester(semester)
                    for i in range(len(semesters)):
                        json_choice_in_spec = {"choice": choice}
                        if kredits[i] is not None:
                            json_choice_in_spec["credits"] = kredits[i]
                        if spec_name == "base":
                            for spec_name in yaml_dict["spec"].keys():
                                json_dict["spec"][spec_name]["plan"][semesters[i]].append(json_choice_in_spec)
                        json_dict["spec"][spec_name]["plan"][semesters[i]].append(json_choice_in_spec)
        

    with open(output, "w", encoding="utf-8") as file:
        json.dump(json_dict, file, indent=4, ensure_ascii=False)
        
    
