from pathlib import Path
from typing import *
from datetime import datetime
import itertools
import yaml
from .header import header
from .codes_of_facults import codes_of_facults


def yaml_to_akreditace(input_path: Path) -> List[List[str]]:

    today = datetime.now()

    counter = itertools.count(start=2)
    uroven_zanoreni = 2
    posledne_id_urovne = {0: 0, 1 : 1}
    result = []

    choices_to_skip = set()

    print(input_path)
    with open(input_path, "r", encoding="utf-8") as file:
        data = yaml.safe_load(file)

    print("xdxd")
    posledne_id_urovne[uroven_zanoreni] = next(counter)

    #prvy riadok
    result.append(
        [
            str(posledne_id_urovne[uroven_zanoreni]),
            str(posledne_id_urovne[uroven_zanoreni - 1]),
            str(uroven_zanoreni),
            data["name_sablona_akreditace"],
            "",
            data["faculty_code"],
            "",
            "",
            "",
            "",
            "vše",
            "",
            "a",
            "",
            "",
            "P",
            "a",
            "",
            "",
            "",
            today.strftime("%d. %m. %Y %H:%M:%S"),
            "lukas",
        ]
    )


    for spec_name, spec_dict in data["spec"].items():
        uroven_zanoreni = 3
        posledne_id_urovne[uroven_zanoreni] = next(counter)
        result.append(
            [
                str(posledne_id_urovne[uroven_zanoreni]),
                str(posledne_id_urovne[uroven_zanoreni - 1]),
                str(uroven_zanoreni),
                spec_dict["akreditCZ"] if "akreditCZ" in spec_dict else "",
                spec_dict["akreditEN"] if "akreditEN" in spec_dict else "",
                data["faculty_code"],
                "a",
                "",
                "",
                "",
                "vše",
                "",
                "",
                "",
                "",
                "",
                "a",
                "",
                "",
                "",
                today.strftime("%d. %m. %Y %H.%M.%S"),
                "lukas",
            ]
        )
        uroven_zanoreni += 1
        posledne_id_urovne[uroven_zanoreni] = next(counter)

        result.append(
            [
                str(posledne_id_urovne[uroven_zanoreni]),
                str(posledne_id_urovne[uroven_zanoreni - 1]),
                str(uroven_zanoreni),
                "Povinné a povinně volitelné předměty",
                "",
                data["faculty_code"],
                "a",
                "",
                "",
                "",
                "vše",
                "",
                "",
                "",
                "",
                "",
                "a",
                "",
                "",
                "",
                today.strftime("%d. %m. %Y %H.%M.%S"),
                "lukas",
            ]
        )

        uroven_zanoreni += 1
        posledne_id_urovne[uroven_zanoreni] = next(counter)
        List_of_subjects: List[Dict] = data["base"]

        #vsetky povynne predmety a choices
        for dict in List_of_subjects:
            posledne_id_urovne[uroven_zanoreni] = next(counter)
            if "code" in dict and ("omit" not in dict or dict["omit"] is False):
                code_of_subject = dict["code"]

                if ":" in code_of_subject:
                    parts = code_of_subject.split(":")
                    code_of_subject_faculty = codes_of_facults[parts[0]]
                    code_of_subject = parts[1]
                else:
                    code_of_subject_faculty = data["faculty_code"]

                result.append(
                    [
                        str(posledne_id_urovne[uroven_zanoreni]),
                        str(posledne_id_urovne[uroven_zanoreni - 1]),
                        str(uroven_zanoreni),
                        "",
                        "",
                        data["faculty_code"],
                        "",
                        code_of_subject,
                        code_of_subject_faculty,
                        "" if "profile" not in dict else dict["profile"],
                        "1",
                        "" if "min_kredit" not in dict else dict["min_kredit"],
                        "",
                        "" if "ukonceni" not in dict else dict["ukonceni"],
                        "",
                        "",
                        "a",
                        "",
                        "",
                        "",
                        today.strftime("%d. %m. %Y %H.%M.%S"),
                        "lukas",
                    ]
                )

            elif "textCZ" in dict or "textEN" in dict:
                continue
            
            elif "code" not in dict:
                name_of_choice, info = next(iter(dict.items()))
                if name_of_choice == "tv":
                    continue
                parts = info["type"].split(":")
                if parts[0] == "0":
                    min_count = ""
                    min_credits = parts[1]
                else:
                    min_count = parts[0]
                    min_credits = ""
                result.append(
                    [
                        str(posledne_id_urovne[uroven_zanoreni]),
                        str(posledne_id_urovne[uroven_zanoreni - 1]),
                        str(uroven_zanoreni),
                        info["refnCZ"],
                        "",
                        data["faculty_code"],
                        "",
                        "",
                        "",
                        "",
                        "vše",
                        "",
                        "",
                        "",
                        "",
                        "",
                        "a",
                        "",
                        "" if "pokiny" not in info else info["pokiny"],
                        "",
                        today.strftime("%d. %m. %Y %H.%M.%S"),
                        "lukas",
                    ]
                )
                uroven_zanoreni += 1
                posledne_id_urovne[uroven_zanoreni] = next(counter)
                for code_of_subject in info["list"]:
                    if "choice" not in code_of_subject:

                        posledne_id_urovne[uroven_zanoreni] = next(counter)
                        result.append(
                            [
                                str(posledne_id_urovne[uroven_zanoreni]),
                                str(posledne_id_urovne[uroven_zanoreni - 1]),
                                str(uroven_zanoreni),
                                "",
                                "",
                                data["faculty_code"],
                                "",
                                code_of_subject if type(code_of_subject) == str else code_of_subject["code"],
                                data["faculty_code"],
                                "" if "profile" not in dict else dict["profile"],
                                "1",
                                "",
                                "",
                                "" if "ukonceni" not in dict else dict["ukonceni"],
                                "",
                                "",
                                "a",
                                "",
                                "",
                                "",
                                today.strftime("%d. %m. %Y %H.%M.%S"),
                                "lukas",
                            ]
                        )

                    else:
                        name_of_sub_choice, sub_info = next(iter(next((d for d in data["base"] if code_of_subject["choice"] in d), None).items()))

                        choices_to_skip.add(name_of_sub_choice)

                        parts = sub_info["type"].split(":")
                        if parts[0] == "0":
                            min_count = ""
                            min_credits = parts[1]
                        else:
                            min_count = parts[0]
                            min_credits = ""

                        posledne_id_urovne[uroven_zanoreni] = next(counter)
                        result.append(
                            [
                                str(posledne_id_urovne[uroven_zanoreni]),
                                str(posledne_id_urovne[uroven_zanoreni - 1]),
                                str(uroven_zanoreni),
                                sub_info["refnCZ"],
                                "",
                                data["faculty_code"],
                                "",
                                "",
                                "",
                                "",
                                min_count,
                                min_credits,
                                "",
                                "",
                                "",
                                "",
                                "",
                                "",
                                "",
                                "",
                                today.strftime("%d. %m. %Y %H.%M.%S"),
                                "lukas",
                            ]
                        )
                        uroven_zanoreni += 1
                        posledne_id_urovne[uroven_zanoreni] = next(counter)
                        
                        for code_of_subject in sub_info["list"]:
                        
                            posledne_id_urovne[uroven_zanoreni] = next(counter)
                            result.append(
                                [
                                    str(posledne_id_urovne[uroven_zanoreni]),
                                    str(posledne_id_urovne[uroven_zanoreni - 1]),
                                    str(uroven_zanoreni),
                                    "",
                                    "",
                                    data["faculty_code"],
                                    "",
                                    code_of_subject if type(code_of_subject) == str else code_of_subject["code"],
                                    data["faculty_code"],
                                    "",
                                    "1",
                                    "",
                                    "",
                                    "",
                                    "",
                                    "",
                                    "",
                                    "",
                                    "",
                                    "",
                                    today.strftime("%d. %m. %Y %H.%M.%S"),
                                    "lukas",
                                ]
                            )
                        uroven_zanoreni -= 1                    
                uroven_zanoreni -= 1

        if spec_name == "single":
            return result
        
        List_of_spec_subjects: List[Dict[str, str]] = data[spec_name]
        #povinne predmety a zamerania specializacie
        for dict in List_of_spec_subjects:
            posledne_id_urovne[uroven_zanoreni] = next(counter)
            if "code" in dict and ("omit" not in dict or dict["omit"] is False):
                code_of_subject = dict["code"]

                if ":" in code_of_subject:
                    parts = code_of_subject.split(":")
                    code_of_subject_faculty = codes_of_facults[parts[0]]
                    code_of_subject = parts[1]
                else:
                    code_of_subject_faculty = data["faculty_code"]

                result.append(
                    [
                        str(posledne_id_urovne[uroven_zanoreni]),
                        str(posledne_id_urovne[uroven_zanoreni - 1]),
                        str(uroven_zanoreni),
                        "",
                        "",
                        data["faculty_code"],
                        "",
                        code_of_subject if type(code_of_subject) == str else code_of_subject["code"],
                        code_of_subject_faculty,
                        "" if "profile" not in dict else dict["profile"],
                        "1",
                        "" if code_of_subject != "SBAPR" else "10",
                        "",
                        "" if "ukonceni" not in dict else dict["ukonceni"],
                        "",
                        "",
                        "a",
                        "",
                        "",
                        "",
                        today.strftime("%d. %m. %Y %H.%M.%S"),
                        "lukas",
                    ]
                )

            elif "textCZ" in dict or "textEN" in dict:
                continue
            
            elif "code" not in dict:
                name_of_choice, info = next(iter(dict.items()))
                print(name_of_choice)
                parts = info["type"].split(":")
                if parts[0] == "0":
                    min_count = ""
                    min_credits = parts[1]
                else:
                    min_count = parts[0]
                    min_credits = ""
                result.append(
                    [
                        str(posledne_id_urovne[uroven_zanoreni]),
                        str(posledne_id_urovne[uroven_zanoreni - 1]),
                        str(uroven_zanoreni),
                        info["refnCZ"],
                        "",
                        data["faculty_code"],
                        "",
                        "",
                        "",
                        "",
                        min_count,
                        min_credits,
                        "",
                        "",
                        "",
                        "",
                        "a",
                        "",
                        "" if "pokiny" not in info else info["pokiny"],
                        "",
                        today.strftime("%d. %m. %Y %H.%M.%S"),
                        "lukas",
                    ]
                )
                uroven_zanoreni += 1
                posledne_id_urovne[uroven_zanoreni] = next(counter)
                for code_of_subject in info["list"]:
                    posledne_id_urovne[uroven_zanoreni] = next(counter)
                    result.append(
                        [
                            str(posledne_id_urovne[uroven_zanoreni]),
                            str(posledne_id_urovne[uroven_zanoreni - 1]),
                            str(uroven_zanoreni),
                            "",
                            "",
                            data["faculty_code"],
                            "",
                            code_of_subject if type(code_of_subject) == str else code_of_subject["code"],
                            data["faculty_code"],
                            "" if "profile" not in dict else dict["profile"],
                            "1",
                            "",
                            "",
                            "" if "ukonceni" not in dict else dict["ukonceni"],
                            "",
                            "",
                            "a",
                            "",
                            "",
                            "",
                            today.strftime("%d. %m. %Y %H.%M.%S"),
                            "lukas",
                        ]
                    )
                uroven_zanoreni -= 1

    return result


# def align_txt(separator: str, file: Path):
#     with open(file, "r", encoding="utf-8") as f:

#         rows = [line.strip().split(separator) for line in f if line.strip()]

#     num_columns = len(rows[0])
#     col_widths = []

#     for i in range(num_columns):

#         max_len = max(len(row[i]) for row in rows)
#         col_widths.append(max_len)

#     with open(file, "w", encoding="utf-8") as f:
#         for row in rows:
#             formatted_row = []
#             for i, cell in enumerate(row):

#                 formatted_cell = f"{cell:<{col_widths[i]}}"
#                 formatted_row.append(formatted_cell)

#             f.write(separator.join(formatted_row) + "\n")


# BASE_DIR = Path(__file__).resolve().parent.parent
# OUTPUT_PATH = BASE_DIR / "tests" / "test_prog.csv"
# INPUT_PATH = BASE_DIR / "yamls" / "bc_prog_cz.yaml"




# with open(OUTPUT_PATH, "w", newline="", encoding="utf-8") as file:
#     writer = csv.writer(file, delimiter=";")

#     writer.writerow(header)

#     writer.writerows(yaml_to_akreditace(
#         INPUT_PATH
#     ))

