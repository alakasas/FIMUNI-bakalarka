"""Struktura vsetkych YAMLov (to iste, co pri ulozeni v editore zastavi ulozenie uplne).

Pokazena struktura rozbije generovanie katalogu, preto je to v stage `validate` - kontroly
obsahu nad takym YAMLom nemaju zmysel. Vypise vsetky chyby vo vsetkych suboroch naraz.
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import yaml

from functions.kontroly import (DRUHY_OBSAHU, PRAVIDLA, ROOT, YAML_DIR, kontrola_nazvov, kontrola_struktury,
                                only_warning_struktury, yaml_subory)
from vypis import chyby_a_koniec, only_warning  # pipeline_tests/ je pri spusteni skriptu v sys.path

sys.stdout.reconfigure(encoding="utf-8")

if not YAML_DIR.is_dir():
    sys.exit(f"Priečinok {YAML_DIR} neexistuje")

subory = yaml_subory()
errors = []
problem_files = []
warnings = []

# joby content-check musia pokryt vsetky druhy chyb obsahu, inak by chyba, ktoru hlasi aplikacia, pipeline nezhodila
matica = yaml.safe_load((ROOT / ".gitlab-ci.yml").read_text(encoding="utf-8"))["content-check"]["parallel"]["matrix"]
v_matici = {druh for riadok in matica for druh in riadok.get("DRUH", [])}
if v_matici != set(DRUHY_OBSAHU):
    chyby_a_koniec(".gitlab-ci.yml: matica content-check nesedi s DRUHY_OBSAHU v functions/kontroly.py\n"
                   f"  chyba v matici: {', '.join(sorted(set(DRUHY_OBSAHU) - v_matici)) or '-'}\n"
                   f"  navyse v matici: {', '.join(sorted(v_matici - set(DRUHY_OBSAHU))) or '-'}")

# kazda chyba obsahu ma povedat, odkial sa pravidlo berie (bublina pri hlaske v aplikacii)
bez_zdroja = sorted(set(DRUHY_OBSAHU) - set(PRAVIDLA.get("zdroje") or {}))
if bez_zdroja:
    chyby_a_koniec("pravidla/pravidla.yaml: v `zdroje` chyba druh obsahu: " + ", ".join(bez_zdroja))

rovnake_nazvy = kontrola_nazvov(subory)
for yaml_subor in subory:
    text = yaml_subor.read_text(encoding="utf-8")
    chyby_suboru = rovnake_nazvy.get(yaml_subor, []) + kontrola_struktury(text)
    if chyby_suboru:
        errors.append(f"{yaml_subor.relative_to(YAML_DIR)}:\n" + "\n".join(f"  {c}" for c in chyby_suboru))
        problem_files.append(yaml_subor.name)
    upozornenia = only_warning_struktury(text)
    if upozornenia:
        warnings.append(f"{yaml_subor.relative_to(YAML_DIR)}:\n" + "\n".join(f"  {c}" for c in upozornenia))

only_warning(warnings)
if len(errors) > 0:
    chyby_a_koniec("\n\n".join(errors)
                   + f"\n\nproblemove subory ({len(problem_files)}/{len(subory)}): " + ", ".join(problem_files))
print(f"struktura v poriadku: {len(subory)} suborov")
