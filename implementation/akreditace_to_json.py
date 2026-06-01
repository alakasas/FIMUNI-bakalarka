import csv
import json
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple


# Fields to include in JSON nodes (in this order, omitting empty


def parse_csv(file_path: Path) -> List[Dict]:

    rows: List[Dict] = []

    with open(file_path, "r", encoding="utf-8") as f:
        reader = csv.reader(f, delimiter=";")


        for raw in reader:
            # pad short rows so index access is safe
            row = raw + [""] * (23 - len(raw))

            rows.append({
                "Name": row[0].strip() or None,
                "ID": row[1].strip() or None,
                "RODIC_ID": row[2].strip() or None,
                "UROVEN_ZANORENI": row[3].strip() or None,
                "NAZEV": row[4].strip() or None,
                "NAZEV_ANGLICKY": row[5].strip() or None,
                "FAKULTA_SABLONY": row[6].strip() or None,
                "PREZENTOVAT_VCETNE_PODUZLU": row[7].strip() or None,
                "KOD_PREDMETU": row[8].strip() or None,
                "FAKULTA_PREDMETU": row[9].strip() or None,
                "PROFILACE": row[10].strip() or None,
                "MIN_POCET": row[11].strip() or None,
                "MIN_KREDITU": row[12].strip() or None,
                "ZACATEK_KONTROLNI_SABLONY": row[13].strip() or None,
                "POZADOVANE_UKONCENI": row[14].strip() or None,
                "SEMESTR": row[15].strip() or None,
                "POVINNOST": row[16].strip() or None,
                "TYP_SABLONY": row[17].strip() or None,
                "OBSAHUJE_DUPLICITNI_KODY": row[18].strip() or None,
                "POKYNY": row[19].strip() or None,
                "POKYNY_ANGL": row[20].strip() or None,
            }) 

    return rows

def create_epmty_json():
    return {
        "nameCZ":"empty",
        "nameEN":"empty",
        "trace_status":"empty",
        "type":"empty",
        "garantuco":"empty",
        "garant":"empty",
        "lang":"empty",
        "descCZ":"empty",
        "gradCZ":"empty",
        "descEN":"empty",
        "gradEN":"empty",
        "reqs":[],
        "base":[],
        "choices":{},
        "spec":{}
    }

def create_empty_spec():
    return {
            "nameCZ":"",
            "nameEN":"",
            "descCZ":"",
            "recoCZ":"",
            "descEN":"",
            "recoEN":"",
            "base":[],
            "plan":{
                "1":[],
                "2":[],
                "3":[],
                "4":[],
                "5":[],
                "6":[]
            }
	    }


def create_one_json(idx: int, rows: List[Dict]):
    print(rows[idx]["UROVEN_ZANORENI"])
    new_json = create_epmty_json()
    idx += 1
    
    new_json["nameCZ"] = "empty" if rows[idx]["NAZEV"] is None else rows[idx]["NAZEV"].split('[')[0].strip()
    new_json["nameEN"] = "empty" if rows[idx]["NAZEV_ANGLICKY"] is None else rows[idx]["NAZEV_ANGLICKY"].split('[')[0].strip()
    
    

    while(idx < len(rows) and rows[idx]["UROVEN_ZANORENI"] != "2"):
        
        if rows[idx]["Name"] is not None:
            curent_spec = create_empty_spec()
            new_json["spec"][rows[idx]["Name"]] = curent_spec
            idx += 2
            
        print(idx)
        if (rows[idx]["KOD_PREDMETU"] is not None):
            print(rows[idx]["KOD_PREDMETU"])
            new_json["base"].append({"code":rows[idx]["KOD_PREDMETU"]})
            if rows[idx]["SEMESTR"] is not None:
                curent_spec["plan"][rows[idx]["SEMESTR"]].append({"code":rows[idx]["KOD_PREDMETU"]})
            idx += 1
        elif idx + 2 < len(rows) and rows[idx]["KOD_PREDMETU"] is None and rows[idx + 1]["KOD_PREDMETU"] is not None and rows[idx + 2]["KOD_PREDMETU"] is not None:
            new_json["base"].append({"choice":rows[idx]["NAZEV"][:3]})
            list_in_choice = []

            new_json["choices"][rows[idx]["NAZEV"][:3]] = {
                "type":"empty",
                "list":list_in_choice,
                "refnCZ":"empty",
                "refnEN":"empty"
	        }

            depth = int(rows[idx]["UROVEN_ZANORENI"])
            print(rows[idx]["UROVEN_ZANORENI"])
            idx += 1
            print(rows[idx]["UROVEN_ZANORENI"])

            while (int(rows[idx]["UROVEN_ZANORENI"]) == depth + 1):
                list_in_choice.append(rows[idx]["KOD_PREDMETU"])
                idx += 1
        else:
            idx += 1

    return new_json, idx
        # while rows[idx]["Name"] is None:
        #     if rows[idx + 1]["KOD_PREDMETU"] is None:
        #         idx += 1
        #         continue
        #     list_in_choice = []
        #     new_json["choices"][rows[idx]["NAZEV"][:3]] = {
        #         "type":"empty",
        #         "list":list_in_choice,
        #         "refnCZ":"empty",
        #         "refnEN":"empty"
	    #     }
        #     depth = rows[idx]["UROVEN_ZANORENI"]
        #     idx += 1
        #     while (rows[idx]["UROVEN_ZANORENI"] == depth + 1):
        #         list_in_choice.append(rows[idx]["KOD_PREDMETU"])
        #         idx += 1
            

    







if __name__ == "__main__":
    BASE_DIR = Path(__file__).resolve().parent
    output_dir = BASE_DIR / "results" / "json"
    output_dir.mkdir(parents=True, exist_ok=True)

    rows = parse_csv(BASE_DIR / "examples" / "Akreditace_bak.csv")
    typ_studia = rows[1]["Name"]
    new_acreditation_idx = 2
    while(new_acreditation_idx < len(rows)):
        file_name = typ_studia + "_" + rows[new_acreditation_idx]["Name"] + ".json"
        dict_json, new_acreditation_idx = create_one_json(new_acreditation_idx,rows)

        dict_json["type"] = typ_studia.lower()
        
with open(file_name, "w", encoding="utf-8") as f:
    s = json.dumps(dict_json, ensure_ascii=False, indent=2, separators=(',', ':'))

    # Collapse any { \n spaces "key":"val" \n spaces } into {"key":"val"}
    s = re.sub(r'\{\n\s+("[\w]+":"[^"]*")\n\s+\}', r'{\1}', s)

    with open(file_name, "w", encoding="utf-8") as f:
        print(s)
        f.write(s)

    print("\nDone.")
