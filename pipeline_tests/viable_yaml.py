"""Struktura vsetkych YAMLov (to iste, co pri ulozeni v editore zastavi ulozenie uplne).

Pokazena struktura rozbije generovanie katalogu, preto je to v stage `validate` - kontroly
obsahu nad takym YAMLom nemaju zmysel. Vypise vsetky chyby vo vsetkych suboroch naraz.
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from functions.kontroly import YAML_DIR, kontrola_struktury, yaml_subory
from vypis import chyby_a_koniec  # pipeline_tests/ je pri spusteni skriptu v sys.path

sys.stdout.reconfigure(encoding="utf-8")

if not YAML_DIR.is_dir():
    sys.exit(f"Priečinok {YAML_DIR} neexistuje")

subory = yaml_subory()
errors = []
problem_files = []

for yaml_subor in subory:
    chyby_suboru = kontrola_struktury(yaml_subor.read_text(encoding="utf-8"))
    if chyby_suboru:
        errors.append(f"{yaml_subor.relative_to(YAML_DIR)}:\n" + "\n".join(f"  {c}" for c in chyby_suboru))
        problem_files.append(yaml_subor.name)

if len(errors) > 0:
    chyby_a_koniec("\n\n".join(errors)
                   + f"\n\nproblemove subory ({len(problem_files)}/{len(subory)}): " + ", ".join(problem_files))
print(f"struktura v poriadku: {len(subory)} suborov")
