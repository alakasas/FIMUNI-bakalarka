import yaml
from pathlib import Path
import sys


yaml_path = Path(__file__).resolve().parent.parent / "yamls"

if not yaml_path.is_dir():
    sys.exit(f"Priečinok {yaml_path} neexistuje")

errors = []
problem_files = []

for yaml_subor in yaml_path.rglob("*"):
    if yaml_subor.is_file() and yaml_subor.suffix.lower() in {".yaml", ".yml"}:
        with open(yaml_subor, "r", encoding="utf-8") as file:
            try:
                yaml.safe_load(file)
            except yaml.YAMLError as e:
                errors.append(f"{e}")
                problem_files.append(yaml_subor.name)

if len(errors) > 0:
    print("\n\n".join(errors))
    print("problemove subory:", ", ".join(problem_files))
    sys.exit(1)
                
