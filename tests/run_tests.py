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
    # Ked main.py spadne, vystupne subory sa neprepisu a na disku zostane stary
    # vystup — porovnanie by potom merlo neco, co generator uz negeneruje.
    # Preto netreba len hladat "nepodarilo", ale aj navratovy kod a traceback.
    if beh.returncode != 0:
        zlyhania.append(f"main.py spadol (navratovy kod {beh.returncode}) — "
                        f"vystupne subory su STARE")
        print("   ", zlyhania[-1])
        for riadok in beh.stderr.strip().splitlines()[-12:]:
            print("     ", riadok)
    for riadok in zlyhania:
        if not riadok.startswith("main.py spadol"):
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
