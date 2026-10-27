"""Vygeneruje katalogy (to, co robi CONVERT v main.py) a porovna ich s referencnymi.

    python tests/run_tests.py            # suhrn
    python tests/run_tests.py -v         # aj zoznam jednotlivych rozdielov
"""

import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from test_jsons import porovnaj_jsony, VYGENEROVANE
from functions.yaml_to_json import yaml_to_json

ZAKLAD = Path(__file__).resolve().parent.parent


def main() -> int:
    podrobne = "-v" in sys.argv

    # main.py je Streamlit GUI (spustenie by necakalo na koniec), preto sa generator vola priamo
    print("=== generovanie (yaml_to_json) ===")
    VYGENEROVANE.mkdir(parents=True, exist_ok=True)
    zlyhania = []
    for yaml_subor in sorted((ZAKLAD / "yamls").rglob("*.yaml")):
        ciel = VYGENEROVANE / yaml_subor.with_suffix(".json").name
        ciel.unlink(missing_ok=True)  # pri zlyhani nesmie ostat stary vystup
        try:
            yaml_to_json(yaml_subor, ciel)
        except Exception:
            zlyhania.append(f"nepodarilo sa {yaml_subor.name}: {traceback.format_exc().strip().splitlines()[-1]}")
            print("   ", zlyhania[-1])
    if not zlyhania:
        print("    vsetky subory sa vygenerovali")

    print("\n=== katalogy (jsons) ===")
    v_jsonoch = porovnaj_jsony(podrobne)

    print(f"\n{'=' * 40}")
    print(f"nevygenerovane subory: {len(zlyhania)}")
    print(f"rozdiely v katalogoch: {v_jsonoch}")
    return len(zlyhania) + v_jsonoch


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(0 if main() == 0 else 1)
