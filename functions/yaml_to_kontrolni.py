import csv
from pathlib import Path
from typing import *
from datetime import datetime
import itertools
import yaml
from .header import header
from .codes_of_facults import codes_of_facults, rozloz_kod
from .pars_semester import pars_semester


def semester_do_sablony(polozka, specialization: str, zapisovat: bool) -> str:
    """Semester polozky pre kontrolnu sablonu.

    Referencne KS26.csv ma stlpec SEMESTR vyplneny **len v bakalarskych** sablonach
    (v magisterskych je prazdny pri vsetkych 1425 predmetoch), preto `zapisovat`.
    Ked je polozka vo viacerych semestroch, referencia uvadza ten prvy.
    """
    if not zapisovat or not isinstance(polozka, dict) or "semester" not in polozka:
        return ""
    text = str(polozka["semester"])
    if ":" in text:
        for kus in text.split(" "):
            meno, cislo = kus.split(":")
            if meno == specialization:
                return pars_semester(cislo)[0][0]
        return ""
    return pars_semester(text)[0][0]


def yaml_to_kontrolni_csv(
        input_path: Path,
        specialization) -> List[List[str]]:

    today = datetime.now()

    counter = itertools.count(start=1)
    uroven_zanoreni = 1
    posledne_id_urovne = {0: 0, -1: -1}
    result = []

    choices_to_skip = set()

    with open(input_path, "r", encoding="utf-8") as file:
        data = yaml.safe_load(file)

    nazov_sablony = (data.get("spec") or {}).get(specialization, {}).get("name_sablona_kontrolni")
    if not nazov_sablony:
        raise ValueError(
            f"{Path(input_path).name}: specializacia {specialization!r} nema name_sablona_kontrolni"
        )

    zapisovat_semester = data.get("type") == "bc"
    info_specializacie = (data.get("spec") or {}).get(specialization) or {}
    nazov_sekcie_programu = info_specializacie.get(
        "name_sekce_program", "Povinné a povinně volitelné předměty"
    )
    # ked sablona nema samostatnu sekciu specializacie, predmety specializacie
    # patria priamo do sekcie programu
    nazov_sekcie_specializace = info_specializacie.get("name_sekce_specializace")

    posledne_id_urovne[uroven_zanoreni] = next(counter)

    #prvy riadok
    result.append(
        [
            str(posledne_id_urovne[uroven_zanoreni]),
            str(posledne_id_urovne[uroven_zanoreni - 1]),
            str(uroven_zanoreni),
            nazov_sablony,
            "",
            data["faculty_code"],
            "a",
            "",
            "",
            "",
            "vše",
            "",
            "a",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            today.strftime("%d. %m. %Y %H:%M:%S"),
            "lukas",
        ]
    )
    
    uroven_zanoreni += 1
    posledne_id_urovne[uroven_zanoreni] = next(counter)
    # druhy riadok
    result.append(
        [
            str(posledne_id_urovne[uroven_zanoreni]),
            str(posledne_id_urovne[uroven_zanoreni - 1]),
            str(uroven_zanoreni),
            nazov_sekcie_programu,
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
    List_of_subjects: List[Dict] = data["base"]

    #vsetky povynne predmety a choices
    for dict in List_of_subjects:
        posledne_id_urovne[uroven_zanoreni] = next(counter)
        if "code" in dict and ("omit" not in dict or dict["omit"] is False) \
                and "kontrolni" not in dict.get("skip", []):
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
                    "",
                    "1",
                    "" if "min_kredit" not in dict else dict["min_kredit"],
                    "",
                    "" if "ukonceni" not in dict else dict["ukonceni"],
                    semester_do_sablony(dict, specialization, zapisovat_semester),
                    "",
                    "",
                    "",
                    "",
                    "",
                    today.strftime("%d. %m. %Y %H.%M.%S"),
                    "lukas",
                ]
            )
        elif "code" not in dict:
            name_of_choice, info = next(iter(dict.items()))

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
                            rozloz_kod(code_of_subject, data["faculty_code"])[0],
                            rozloz_kod(code_of_subject, data["faculty_code"])[1],
                            "",
                            "1",
                            "",
                            "",
                            # kontrolna sablona neuvadza ukoncenie tam, kde je poziadavka na kredity
                            "" if min_credits or type(code_of_subject) == str
                            else code_of_subject.get("ukonceni", ""),
                            semester_do_sablony(code_of_subject, specialization, zapisovat_semester),
                            "",
                            "",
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
                                rozloz_kod(code_of_subject, data["faculty_code"])[0],
                                rozloz_kod(code_of_subject, data["faculty_code"])[1],
                                "",
                                "1",
                                "",
                                "",
                                # kontrolna sablona neuvadza ukoncenie tam, kde je poziadavka na kredity
                                "" if min_credits or type(code_of_subject) == str
                                else code_of_subject.get("ukonceni", ""),
                                semester_do_sablony(code_of_subject, specialization, zapisovat_semester),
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

    if specialization != "" and specialization != "single":
        uroven_zanoreni = 2
        if nazov_sekcie_specializace:
            posledne_id_urovne[uroven_zanoreni] = next(counter)
            #prvy riadok specializacie
            result.append(
                [
                    str(posledne_id_urovne[uroven_zanoreni]),
                    str(posledne_id_urovne[uroven_zanoreni - 1]),
                    str(uroven_zanoreni),
                    nazov_sekcie_specializace,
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
                    "",
                    "",
                    "",
                    "",
                    today.strftime("%d. %m. %Y %H.%M.%S"),
                    "lukas",
                ]
            )
        uroven_zanoreni += 1

        List_of_spec_subjects: List[Dict[str, str]] = data[specialization]
        #povinne predmety a zamerania specializacie
        for dict in List_of_spec_subjects:
            posledne_id_urovne[uroven_zanoreni] = next(counter)
            if "code" in dict and ("omit" not in dict or dict["omit"] is False) \
                and "kontrolni" not in dict.get("skip", []):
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
                        "",
                        "1",
                        "" if "min_kredit" not in dict else dict["min_kredit"],
                        "",
                        "" if "ukonceni" not in dict else dict["ukonceni"],
                        semester_do_sablony(dict, specialization, zapisovat_semester),
                        "",
                        "",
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
                            rozloz_kod(code_of_subject, data["faculty_code"])[0],
                            rozloz_kod(code_of_subject, data["faculty_code"])[1],
                            "",
                            "1",
                            "",
                            "",
                            # kontrolna sablona neuvadza ukoncenie tam, kde je poziadavka na kredity
                            "" if min_credits or type(code_of_subject) == str
                            else code_of_subject.get("ukonceni", ""),
                            semester_do_sablony(code_of_subject, specialization, zapisovat_semester),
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
# INPUT_PATH = BASE_DIR / "yamls" / "nmgr_swing_cz.yaml"

# specialization = "dev"



# with open(OUTPUT_PATH, "w", newline="", encoding="utf-8") as file:
#     writer = csv.writer(file, delimiter=";")

#     writer.writerow(header)

#     writer.writerows(yaml_to_kontrolni_csv(
#         INPUT_PATH,
#         specialization,
#     ))

