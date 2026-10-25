from pathlib import Path
import sys

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from functions.kontroly import YAML_DIR, kontrola_predmetov, nacitaj_xml, yaml_subory

if not YAML_DIR.is_dir():
    sys.exit(f"Priečinok {YAML_DIR} neexistuje")

slovniky = nacitaj_xml()  # {"fi": {kod: {...}}, "přf": {...}, ...}

errors = []
problem_files = []

for yaml_subor in yaml_subory():
    with open(yaml_subor, "r", encoding="utf-8") as file:
        yaml_dict = yaml.safe_load(file)

    chyby_suboru = kontrola_predmetov(yaml_dict, slovniky)
    if chyby_suboru:
        errors.append(f"{yaml_subor.name}:\n" + "\n".join(f"  {c}" for c in chyby_suboru))
        problem_files.append(yaml_subor.name)

if len(errors) > 0:
    print("\n\n".join(errors))
    print("problemove subory:", ", ".join(problem_files))
    sys.exit(1)
