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
with open(csv_kontrolni_path / "Kontrolni-general.csv" , "w", newline="", encoding="utf-8") as file:
    writer = csv.writer(file, delimiter=";")

    writer.writerow(header)

    for yaml_folder_path in [yaml_bc_path, yaml_nmgr_path]:
        for yaml_subor in yaml_folder_path.iterdir():    
            try:
                with open(yaml_subor, "r", encoding="utf-8") as yaml_file:
                    yaml_dict = yaml.safe_load(yaml_file)

                # specializacia bez name_sablona_kontrolni nema protajsok v referencii
                specs = [s for s, info in (yaml_dict.get("spec") or {}).items()
                        if isinstance(info, dict) and info.get("name_sablona_kontrolni")]
                # for spec in specs:
                #     with open(csv_kontrolni_path / ("Kontrolni-" + spec + "-" + yaml_subor.with_suffix(".csv").name), "w", newline="", encoding="utf-8") as file:
                #         writer = csv.writer(file, delimiter=";")

                #         writer.writerow(header)

                #         writer.writerows(yaml_to_kontrolni_csv(yaml_subor,spec))
                

                for spec in specs:

                    writer.writerows(yaml_to_kontrolni_csv(yaml_subor,spec))

            except Exception as chyba:
                print("nepodarilo sa vygenerovat kontrolni zo suboru ", yaml_subor.name, "--", chyba)


#akreditace
# Vynimku chytame pri kazdom subore zvlast, ako pri jsonoch a kontrolnych
# sablonach. Inak by jeden pokazeny YAML zhodil cely krok, subor by sa
# neprepisal a na disku by zostal **stary** vystup z predchadzajuceho behu —
# testy by potom merali neco, co generator uz negeneruje.
for stupen, yaml_folder_path in [("nmgr", yaml_nmgr_path), ("bc", yaml_bc_path)]:
    lines: List[List[str]] = []

    for yaml_subor in yaml_folder_path.iterdir():
        try:
            lines.extend(yaml_to_akreditace(yaml_subor))
        except Exception as chyba:
            print("nepodarilo sa vygenerovat akreditaci zo suboru ", yaml_subor.name, "--", chyba)

    with open(csv_akreditace_path / f"akreditace_{stupen}.csv", "w", newline="",
              encoding="utf-8") as file:

        writer = csv.writer(file, delimiter=";")
        writer.writerow(header)
        writer.writerows(lines)


    # except:
    #     print("nepodarilo sa vygenerovat kontrolni zo suboru ", yaml_subor.name)




# BASE_DIR = Path(__file__).resolve().parent.parent
# OUTPUT_PATH = BASE_DIR / "tests" / "test_prog.csv"
# INPUT_PATH = BASE_DIR / "yamls" / "nmgr_swing_cz.yaml"

# specialization = "dev"



