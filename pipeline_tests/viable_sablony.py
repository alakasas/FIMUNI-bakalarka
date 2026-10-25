from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from functions.kontroly import SABLONY_DIR, kontrola_struktury, yaml_subory

if not SABLONY_DIR.is_dir():
    sys.exit(f"Priečinok {SABLONY_DIR} neexistuje")

subory = yaml_subory(SABLONY_DIR)
if not subory:
    sys.exit(f"V priečinku {SABLONY_DIR} nie sú žiadne šablóny")

errors = []
problem_files = []

for yaml_subor in subory:
    for chyba in kontrola_struktury(yaml_subor.read_text(encoding="utf-8")):
        errors.append(f"{yaml_subor.name}: {chyba}")
        problem_files.append(yaml_subor.name)

if len(errors) > 0:
    print("\n\n".join(errors))
    print("problemove subory:", ", ".join(dict.fromkeys(problem_files)))
    sys.exit(1)
