"""Jeden druh chyby obsahu (kluc z `DRUHY_OBSAHU`) vo vsetkych YAMLoch: `python obsah.py neexistuje`.

CI spusta tento skript ako samostatny job pre kazdy druh (`parallel: matrix` v .gitlab-ci.yml),
takze po pipeline je vidiet, ktore kontroly prešli a ktore nie. Skript sa pri chybe nezastavi -
prejde vsetky subory a az na konci vypise vsetky najdene problemy a skonci s chybou.
Problemy poloziek s `only_warning: true` len vypise, job kvoli nim nezlyha.
Predpoklada platnu strukturu (stage `validate`).
"""
from pathlib import Path
import sys

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from functions.kontroly import (DRUHY_OBSAHU, YAML_DIR, ine_programy, suhrny_garantov, kontrola_obsahu, nacitaj_xml, only_warning_obsahu,
                                yaml_subory)
from vypis import chyby_a_koniec, only_warning  # pipeline_tests/ je pri spusteni skriptu v sys.path

sys.stdout.reconfigure(encoding="utf-8")

if len(sys.argv) != 2 or sys.argv[1] not in DRUHY_OBSAHU:
    sys.exit(f"pouzitie: python {Path(__file__).name} <druh>, druh je jeden z: {', '.join(DRUHY_OBSAHU)}")
druh = sys.argv[1]

if not YAML_DIR.is_dir():
    sys.exit(f"Priečinok {YAML_DIR} neexistuje")

slovniky = nacitaj_xml()  # {"fi": {kod: {...}}, "přf": {...}, ...}
subory = yaml_subory()
suhrny = suhrny_garantov(subory)
errors = []
problem_files = []
warnings = []

for yaml_subor in subory:
    with open(yaml_subor, "r", encoding="utf-8") as file:
        yaml_dict = yaml.safe_load(file)
    ine = ine_programy(subory, okrem=yaml_subor, suhrny=suhrny)  # garant viacerych programov sa zisti len voci ostatnym suborom
    chyby_suboru = [c for c in kontrola_obsahu(yaml_dict, slovniky, ine) if c.druh == druh]
    if chyby_suboru:
        errors.append(f"{yaml_subor.relative_to(YAML_DIR)}:\n" + "\n".join(f"  {c}" for c in chyby_suboru))
        problem_files.append(yaml_subor.name)
    upozornenia = [c for c in only_warning_obsahu(yaml_dict, slovniky, ine) if c.druh == druh]
    if upozornenia:
        warnings.append(f"{yaml_subor.relative_to(YAML_DIR)}:\n" + "\n".join(f"  {c}" for c in upozornenia))

print(f"kontrola: {DRUHY_OBSAHU[druh]}\n")
only_warning(warnings)
if len(errors) > 0:
    chyby_a_koniec("\n\n".join(errors)
                   + f"\n\nproblemove subory ({len(problem_files)}/{len(subory)}): " + ", ".join(problem_files))
print(f"v poriadku: {len(subory)} suborov")
