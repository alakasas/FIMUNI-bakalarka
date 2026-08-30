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
    
    #base and specs
    for spec_name in (["base"] + list(yaml_dict["spec"].keys()) ):
        if spec_name == "single":
            continue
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
                    some_list = []
                    if ":" in semester:
                        
                        for zameranie in semester.split(" "):
                            semester_spec_name, spec_number = zameranie.split(":")
                            semesters, kredits = pars_semester(spec_number)
                            some_list.append((semester_spec_name, semesters, kredits))
                            
                    else:
                        semesters, kredits = pars_semester(semester)
                        some_list.append((spec_name,semesters, kredits))

                    for spec_name_in_list, semesters, kredits in some_list:
                        for i in range(len(semesters)):
                            json_subject_in_spec = {"code": key["code"]}
                            if kredits[i] is not None:
                                json_subject_in_spec["credits"] = kredits[i]
                            if spec_name_in_list == "base":
                                for one_spec_name in yaml_dict["spec"].keys():
                                    if one_spec_name in specialization_list:
                                        json_dict["spec"][one_spec_name]["plan"][semesters[i]].append(json_subject_in_spec)
                            elif spec_name_in_list in specialization_list:
                                json_dict["spec"][spec_name_in_list]["plan"][semesters[i]].append(json_subject_in_spec)

            elif "textCZ" in key:
                subjects_and_choices.append(key)

            else: 
                choice, yaml_choice = next(iter(key.items()))

                if "skip" not in yaml_choice or "json_base" not in yaml_choice["skip"]:
                    subjects_and_choices.append({"choice": choice})

                #choices
                json_choice = {}
                for name in ["type","list","refnCZ","refnEN"]:
                    try:
                        json_choice[name] = yaml_choice[name]
                    except:
                        continue
                
                if "list" in json_choice:
                    for subject in json_choice["list"]:
                        if isinstance(subject, dict):
                            subject.pop("semester", None)

                json_dict["choices"][choice] = json_choice

                #plan in specs
                if "semester" in yaml_choice:
                    semester = str(yaml_choice["semester"])
                    some_list = []
                    if ":" in semester:
                        
                        for zameranie in semester.split(" "):
                            semester_spec_name, spec_number = zameranie.split(":")
                            semesters, kredits = pars_semester(spec_number)
                            some_list.append((semester_spec_name, semesters, kredits))
                            
                    else:
                        semesters, kredits = pars_semester(semester)
                        some_list.append((spec_name,semesters, kredits))
                    for spec_name_in_list, semesters, kredits in some_list:
                        for i in range(len(semesters)):
                            json_choice_in_spec = {"choice": choice}
                            if kredits[i] is not None:
                                json_choice_in_spec["credits"] = kredits[i]
                            if spec_name_in_list == "base":
                                for one_spec_name in yaml_dict["spec"].keys():
                                    if one_spec_name in specialization_list:
                                        json_dict["spec"][one_spec_name]["plan"][semesters[i]].append(json_choice_in_spec)
                            elif spec_name_in_list in specialization_list:
                                json_dict["spec"][spec_name_in_list]["plan"][semesters[i]].append(json_choice_in_spec)
        

    with open(output, "w", encoding="utf-8") as file:
        json.dump(json_dict, file, indent=4, ensure_ascii=False)
        
    
