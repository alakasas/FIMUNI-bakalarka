"""Porovna katalogy v generated_jsons/ s referencnymi v jsons/."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from compare import normalizuj, rozdiely

ZAKLAD = Path(__file__).resolve().parent.parent
REFERENCIE = ZAKLAD / "jsons"
VYGENEROVANE = ZAKLAD / "generated_jsons"


def porovnaj_jsony(podrobne: bool = True) -> int:
    spolu = 0

    for referencia in sorted(REFERENCIE.glob("*.json")):
        vygenerovany = VYGENEROVANE / referencia.name

        if not vygenerovany.exists():
            print(f"{referencia.name}: NEVYGENEROVANY")
            spolu += 1
            continue

        s_referenciou = normalizuj(json.loads(referencia.read_text(encoding="utf-8")))
        s_vygenerovanym = normalizuj(json.loads(vygenerovany.read_text(encoding="utf-8")))

        zoznam = rozdiely(s_referenciou, s_vygenerovanym)
        spolu += len(zoznam)

        print(f"{referencia.name}: {len(zoznam)} rozdielov")
        if podrobne:
            for riadok in zoznam:
                print("   ", riadok)

    print(f"\nJSON spolu: {spolu} rozdielov")
    return spolu


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(0 if porovnaj_jsony() == 0 else 1)
