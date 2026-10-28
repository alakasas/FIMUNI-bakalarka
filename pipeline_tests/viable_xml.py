from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from functions.kontroly import kontrola_xml
from vypis import chyby_a_koniec  # pipeline_tests/ je pri spusteni skriptu v sys.path

errors = kontrola_xml()

if len(errors) > 0:
    chyby_a_koniec("\n".join(errors))
