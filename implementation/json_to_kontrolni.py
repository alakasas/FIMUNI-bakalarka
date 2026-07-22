import csv
from pathlib import Path
import json
from typing import *
from datetime import datetime
import itertools
from start_again.functions.header import header
from start_again.functions.codes_of_facults import codes_of_facults


def json_to_kontrolni_csv(
        file: Path,
        choices_to_omit,
        subjects_to_omit,
        FAKULTA_SABLONY,
        specialization,
        specific_credits) -> List[List[str]]:

    today = datetime.now()

    counter = itertools.count(start=1)
    uroven_zanoreni = 1
    posledne_id_urovne = {0: 0}
    result = []

    with open(file, "r", encoding="utf-8") as file:
        data = json.load(file)
        posledne_id_urovne[uroven_zanoreni] = next(counter)

        #prvy riadok
        result.append(
            [
                str(posledne_id_urovne[uroven_zanoreni]),
                str(posledne_id_urovne[uroven_zanoreni - 1]),
                str(uroven_zanoreni),
                "DOPLNIT",
                "",
                FAKULTA_SABLONY,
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
                "a",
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
                "Povinné a povinně volitelné předměty",
                "",
                FAKULTA_SABLONY,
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
        List_of_subjects: List[Dict[str, str]] = data["base"]

        #vsetky povynne predmety a choices
        for dict in List_of_subjects:
            posledne_id_urovne[uroven_zanoreni] = next(counter)
            if "code" in dict and dict["code"] not in subjects_to_omit:
                code_of_subject = dict["code"]

                if ":" in code_of_subject:
                    parts = code_of_subject.split(":")
                    code_of_subject_faculty = codes_of_facults[parts[0]]
                    code_of_subject = parts[1]
                else:
                    code_of_subject_faculty = FAKULTA_SABLONY

                result.append(
                    [
                        str(posledne_id_urovne[uroven_zanoreni]),
                        str(posledne_id_urovne[uroven_zanoreni - 1]),
                        str(uroven_zanoreni),
                        "",
                        "",
                        FAKULTA_SABLONY,
                        "",
                        code_of_subject,
                        code_of_subject_faculty,
                        "",
                        "1",
                        "" if code_of_subject not in specific_credits else specific_credits[code_of_subject],
                        "",
                        "" if "pozadovane ukonceni" not in dict else dict["pozadovane ukonceni"],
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
            elif "choice" in dict and dict["choice"] not in choices_to_omit:
                choices = data["choices"]
                info = choices[dict["choice"]]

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
                        FAKULTA_SABLONY,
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
                            FAKULTA_SABLONY,
                            "",
                            code_of_subject,
                            FAKULTA_SABLONY,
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

        if specialization != "":
            uroven_zanoreni = 2
            posledne_id_urovne[uroven_zanoreni] = next(counter)
            #prvy riadok specializacie
            result.append(
                [
                    str(posledne_id_urovne[uroven_zanoreni]),
                    str(posledne_id_urovne[uroven_zanoreni - 1]),
                    str(uroven_zanoreni),
                    "Povinné a povinně volitelné zamerania",
                    "",
                    FAKULTA_SABLONY,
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

            List_of_spec_subjects: List[Dict] = data[specialization]
            #povinne predmety a zamerania specializacie
            for dict in List_of_spec_subjects:
                posledne_id_urovne[uroven_zanoreni] = next(counter)
                if "code" in dict and dict["code"] not in subjects_to_omit:
                    code_of_subject = dict["code"]

                    if ":" in code_of_subject:
                        parts = code_of_subject.split(":")
                        code_of_subject_faculty = codes_of_facults[parts[0]]
                        code_of_subject = parts[1]
                    else:
                        code_of_subject_faculty = FAKULTA_SABLONY

                    result.append(
                        [
                            str(posledne_id_urovne[uroven_zanoreni]),
                            str(posledne_id_urovne[uroven_zanoreni - 1]),
                            str(uroven_zanoreni),
                            "",
                            "",
                            FAKULTA_SABLONY,
                            "",
                            code_of_subject,
                            code_of_subject_faculty,
                            "",
                            "1",
                            "" if code_of_subject != "SBAPR" else "10",
                            "",
                            "" if "pozadovane ukonceni" not in dict else dict["pozadovane ukonceni"],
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
                elif "choice" in dict and dict["choice"] not in choices_to_omit:
                    choices = data["choices"]
                    info = choices[dict["choice"]]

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
                            FAKULTA_SABLONY,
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
                                FAKULTA_SABLONY,
                                "",
                                code_of_subject,
                                FAKULTA_SABLONY,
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


BASE_DIR = Path(__file__).resolve().parent
OUTPUT_PATH = BASE_DIR / "results" / "result_new.csv"
INPUT_PATH = BASE_DIR / "examples" / "bc_prog_cz.json"

choices_to_omit = {"tv","voluntary"}
subjects_to_omit = {"SOBHA","SZB","SZMGR"}
FAKULTA_SABLONY = "1433"
specialization = ""
specific_credits = {"SBAPR":"10", "SDIPR":"20"}


with open(OUTPUT_PATH, "w", newline="", encoding="utf-8") as file:
    writer = csv.writer(file, delimiter=";")

    writer.writerow(header)

    writer.writerows(json_to_kontrolni_csv(
        INPUT_PATH,
        choices_to_omit,
        subjects_to_omit,
        FAKULTA_SABLONY,
        specialization,
        specific_credits
    ))

