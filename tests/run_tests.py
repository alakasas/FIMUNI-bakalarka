"""Spusti main.py a porovna vsetky vygenerovane subory s referencnymi.

    python tests/run_tests.py            # suhrn
    python tests/run_tests.py -v         # aj zoznam jednotlivych rozdielov
"""

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_csv import porovnaj_csv
from test_jsons import porovnaj_jsony

ZAKLAD = Path(__file__).resolve().parent.parent


def main() -> int:
    podrobne = "-v" in sys.argv

    print("=== generovanie (main.py) ===")
    beh = subprocess.run([sys.executable, str(ZAKLAD / "main.py")],
                         capture_output=True, text=True, encoding="utf-8", errors="replace")
    zlyhania = [r for r in beh.stdout.splitlines() if r.startswith("nepodarilo")]
    for riadok in zlyhania:
        print("   ", riadok)
    if not zlyhania:
        print("    vsetky subory sa vygenerovali")

    print("\n=== katalogy (jsons) ===")
    v_jsonoch = porovnaj_jsony(podrobne)
    v_csv = porovnaj_csv(podrobne)

    print(f"\n{'=' * 40}")
    print(f"nevygenerovane subory: {len(zlyhania)}")
    print(f"rozdiely v katalogoch: {v_jsonoch}")
    print(f"rozdiely v sablonach:  {v_csv}")
    return len(zlyhania) + v_jsonoch + v_csv


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(0 if main() == 0 else 1)
