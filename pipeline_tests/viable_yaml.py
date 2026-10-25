from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from functions.kontroly import YAML_DIR, kontrola_yaml, yaml_subory

if not YAML_DIR.is_dir():
    sys.exit(f"Priečinok {YAML_DIR} neexistuje")

errors = []
problem_files = []

for yaml_subor in yaml_subory():
    for chyba in kontrola_yaml(yaml_subor):
        errors.append(chyba)
        problem_files.append(yaml_subor.name)

if len(errors) > 0:
    print("\n\n".join(errors))
    print("problemove subory:", ", ".join(problem_files))
    sys.exit(1)
