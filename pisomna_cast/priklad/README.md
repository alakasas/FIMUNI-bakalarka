# Príklad pre písomnú časť

Vymyslený študijný program, na ktorom text práce vysvetľuje oba formáty. Nie je to skutočný
program FI a v `yaml/` preto nie je — kontroly a CI o ňom nevedia.

- `ukazka.yaml` — zdroj; do práce sa vkladá celý (`\lstinputlisting`)
- `ukazka.json` — katalóg, ktorý z neho vyrobí generátor:
  `python -c "from pathlib import Path; from functions.yaml_to_json import yaml_to_json;
  yaml_to_json(Path('pisomna_cast/priklad/ukazka.yaml'), Path('pisomna_cast/priklad/ukazka.json'))"`
- `ukazka_katalog.json`, `ukazka_plan.json` — ručne skrátené úryvky `ukazka.json` pre výpisy
  v práci (vynechané časti sú `...`). Po zmene `ukazka.yaml` ich treba zosúladiť.
