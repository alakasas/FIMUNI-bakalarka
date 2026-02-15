import csv
from pathlib import Path
import json
from typing import *
import time
from datetime import datetime


def json_to_csv_lines(file: Path) -> List[List[str]]:
    result = []
    FAKULTA_SABLONY = "1433"
    today = datetime.now()

    with open(file, "r", encoding="utf-8") as file:
        data = json.load(file)
        result.append(
            [
                "iddd",
                "rodd",
                "1",
                data["nameCZ"],
                "",
                FAKULTA_SABLONY,
                "",
                "",
                "",
                "",
                "",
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
        result.append(
            [
                "iddd",
                "rodd",
                "2",
                data["nameCZ"],
                data["nameEN"],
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
        List_of_subjects : List[Dict[str,str]] = data["base"]
        for dict in List_of_subjects:
            if "code" in dict:
                code = dict["code"]
                result.append(            [
                    "iddd",
                    "rodd",
                    "4",
                    "",
                    "",
                    FAKULTA_SABLONY,
                    "",
                    code,
                    FAKULTA_SABLONY,
                    "chyba",
                    "1",
                    "",
                    "",
                    "",
                    "semester-chyba",
                    "povinnost",
                    "a",
                    "",
                    "",
                    "",
                    today.strftime("%d. %m. %Y %H.%M.%S"),
                    "lukas",
                ])
            elif "choice" in dict["choice"]:
                pass



    return result


def align_txt(separator: str, file: Path):
    with open(file, "r", encoding="utf-8") as f:

        rows = [line.strip().split(separator) for line in f if line.strip()]

    num_columns = len(rows[0])
    col_widths = []

    for i in range(num_columns):

        max_len = max(len(row[i]) for row in rows)
        col_widths.append(max_len)

    with open(file, "w", encoding="utf-8") as f:
        for row in rows:
            formatted_row = []
            for i, cell in enumerate(row):

                formatted_cell = f"{cell:<{col_widths[i]}}"
                formatted_row.append(formatted_cell)

            f.write(separator.join(formatted_row) + "\n")


BASE_DIR = Path(__file__).resolve().parent
OUTPUT_PATH = BASE_DIR / "results" / "result.txt"
INPUT_PATH = BASE_DIR / "examples" / "bc_prog_cz.json"

header = [
    "ID",
    "RODIC_ID",
    "UROVEN_ZANORENI",
    "NAZEV",
    "NAZEV_ANGLICKY",
    "FAKULTA_SABLONY",
    "PREZENTOVAT_VCETNE_PODUZLU",
    "KOD_PREDMETU",
    "FAKULTA_PREDMETU",
    "PROFILACE",
    "MIN_POCET",
    "MIN_KREDITU",
    "ZACATEK_KONTROLNI_SABLONY",
    "POZADOVANE_UKONCENI",
    "SEMESTR",
    "POVINNOST",
    "TYP_SABLONY",
    "OBSAHUJE_DUPLICITNI_KODY",
    "POKYNY",
    "POKYNY_ANGL",
    "ZMENENO",
    "ZMENIL",
]

data = json_to_csv_lines(INPUT_PATH)


with open(OUTPUT_PATH, "w", newline="", encoding="utf-8") as file:
    writer = csv.writer(file, delimiter=":")

    writer.writerow(header)

    writer.writerows(data)

align_txt(":", OUTPUT_PATH)
