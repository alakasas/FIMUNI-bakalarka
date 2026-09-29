from pathlib import Path
import yaml
import csv
from typing import List
from functions.yaml_to_json import yaml_to_json
from functions.yaml_to_kontrolni import yaml_to_kontrolni_csv
from functions.yaml_to_akreditace import yaml_to_akreditace
from functions.header import header


yaml_bc_path = Path(__file__).resolve().parent / "yamls" / "bc"
yaml_nmgr_path = Path(__file__).resolve().parent / "yamls" / "nmgr"
json_path = Path(__file__).resolve().parent / "generated_jsons"
csv_kontrolni_path = Path(__file__).resolve().parent / "generated_csv_kontrloni"
csv_akreditace_path = Path(__file__).resolve().parent / "generaded_csv_akreditace"

for vystupny_adresar in [json_path, csv_kontrolni_path, csv_akreditace_path]:
    vystupny_adresar.mkdir(parents=True, exist_ok=True)

#json
for yaml_folder_path in [yaml_bc_path, yaml_nmgr_path]:
    for yaml_subor in yaml_folder_path.iterdir():    
        try:
            yaml_to_json(yaml_subor, json_path / yaml_subor.with_suffix(".json").name)
        except Exception as chyba:
            print("nepodarilo sa vygenerovat json zo suboru ", yaml_subor.name, "--", chyba)



# individual kontrloni csv
for yaml_folder_path in [yaml_bc_path, yaml_nmgr_path]:
    for yaml_subor in yaml_folder_path.iterdir():    
        try:
            with open(yaml_subor, "r", encoding="utf-8") as file:
                yaml_dict = yaml.safe_load(file)

            # specializacia bez name_sablona_kontrolni nema protajsok v referencii
            specs = [s for s, info in (yaml_dict.get("spec") or {}).items()
                     if isinstance(info, dict) and info.get("name_sablona_kontrolni")]
            for spec in specs:
                with open(csv_kontrolni_path / ("Kontrolni-" + spec + "-" + yaml_subor.with_suffix(".csv").name), "w", newline="", encoding="utf-8") as file:
                    writer = csv.writer(file, delimiter=";")

                    writer.writerow(header)

                    writer.writerows(yaml_to_kontrolni_csv(yaml_subor,spec))

        except Exception as chyba:
            print("nepodarilo sa vygenerovat kontrolni zo suboru ", yaml_subor.name, "--", chyba)


#akreditace nmgr
lines: List[List[str]] = []

for yaml_subor in yaml_nmgr_path.iterdir():    
    lines.extend(yaml_to_akreditace(yaml_subor))

with open(csv_akreditace_path / "akreditace_nmgr.csv", "w", newline="", encoding="utf-8") as file:

    writer = csv.writer(file, delimiter=";")
    writer.writerow(header)
    writer.writerows(lines)



#akreditace bc
lines: List[List[str]] = []

for yaml_subor in yaml_bc_path.iterdir():    
    lines.extend(yaml_to_akreditace(yaml_subor))

with open(csv_akreditace_path / "akreditace_bc.csv", "w", newline="", encoding="utf-8") as file:

    writer = csv.writer(file, delimiter=";")
    writer.writerow(header)
    writer.writerows(lines)


    # except:
    #     print("nepodarilo sa vygenerovat kontrolni zo suboru ", yaml_subor.name)




# BASE_DIR = Path(__file__).resolve().parent.parent
# OUTPUT_PATH = BASE_DIR / "tests" / "test_prog.csv"
# INPUT_PATH = BASE_DIR / "yamls" / "nmgr_swing_cz.yaml"

# specialization = "dev"



