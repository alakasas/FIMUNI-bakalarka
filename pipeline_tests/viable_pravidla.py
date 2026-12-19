"""Tvar suboru pravidiel (pravidla/pravidla.yaml) - z neho beru kontroly tituly garantov, SUZ a kredity planov.

Pokazeny subor by zhodil vsetky ostatne kontroly uz pri nacitani `functions/kontroly.py`, preto je v stage `validate`
a vypise vsetky chyby suboru naraz. Importuje len `functions/pravidla.py`, ktory od kontrol nezavisi.
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from functions.pravidla import PRAVIDLA_PATH, kontrola_pravidiel
from vypis import chyby_a_koniec  # pipeline_tests/ je pri spusteni skriptu v sys.path

sys.stdout.reconfigure(encoding="utf-8")

chyby = kontrola_pravidiel()
if chyby:
    chyby_a_koniec(f"{PRAVIDLA_PATH.relative_to(PRAVIDLA_PATH.parent.parent)}:\n" + "\n".join(f"  {c}" for c in chyby))
print(f"pravidla v poriadku: {PRAVIDLA_PATH.name}")
