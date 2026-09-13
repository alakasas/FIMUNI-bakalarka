"""Porovna vygenerovane kontrolne a akreditacne sablony s referencnymi z ISu.

Sablony sa parvaju podla nazvu (NAZEV) korenoveho uzla, lebo ID su v referencii
absolutne ID z ISu a u nas len poradove cisla. Ked sa nazov nenajde, test vypise
najpodobnejsie nazvy z referencie, aby sa dalo dohladat, co ma byt
v `name_sablona_kontrolni` / `name_sablona_akreditace` prislusneho yamlu.
"""

import difflib
import sys
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent))
from compare import IGNOROVANE_STLPCE, nacitaj_csv, pocet_poduzlov, rozdiely_stromov, strom

ZAKLAD = Path(__file__).resolve().parent.parent
REFERENCNE_CSV = ZAKLAD / "csv"
KONTROLNE = ZAKLAD / "generated_csv_kontrloni"
AKREDITACNE = ZAKLAD / "generaded_csv_akreditace"


def sablony_referencie(cesta: Path, uroven: int) -> Dict[str, Dict[str, Any]]:
    """Vrati referencne sablony danej urovne zanorenia, indexovane nazvom."""
    vysledok = {}
    for uzol in vsetky_uzly(strom(nacitaj_csv(cesta))):
        if int(uzol["udaje"]["UROVEN_ZANORENI"]) == uroven:
            vysledok[uzol["udaje"]["NAZEV"].strip()] = uzol
    return vysledok


def vsetky_uzly(uzly: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    vysledok = []
    for uzol in uzly:
        vysledok.append(uzol)
        vysledok += vsetky_uzly(uzol["deti"])
    return vysledok


def sablony_podla_nazvu(korene: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """Zaindexuje vygenerovane sablony nazvom a upozorni na rovnake nazvy."""
    vysledok: Dict[str, Dict[str, Any]] = {}
    for koren in korene:
        nazov = koren["udaje"]["NAZEV"].strip()
        if nazov in vysledok:
            print(f"   POZOR: nazov sablony {nazov[:60]!r} sa opakuje, porovna sa len prva")
            continue
        vysledok[nazov] = koren
    return vysledok


def skontroluj_hlavicku(cesta: Path, referencia: Path) -> int:
    """Porovna nazvy stlpcov vygenerovaneho a referencneho CSV."""
    nase = list(nacitaj_csv(cesta)[0].keys()) if nacitaj_csv(cesta) else []
    ich = list(nacitaj_csv(referencia)[0].keys())
    if nase == ich:
        return 0
    chybaju = [s for s in ich if s not in nase]
    navyse = [s for s in nase if s not in ich]
    print(f"   hlavicka sa lisi od {referencia.name}: chybaju {chybaju}, navyse {navyse}")
    return len(chybaju) + len(navyse)


def porovnaj_sablony(vygenerovane: Dict[str, Dict[str, Any]],
                     referencne: Dict[str, Dict[str, Any]],
                     podrobne: bool) -> int:
    """Sparuje sablony podla nazvu a porovna ich stromy."""
    spolu = 0
    sparovanych = 0

    for nazov in sorted(vygenerovane):
        uzol = vygenerovane[nazov]

        if nazov not in referencne:
            podobne = difflib.get_close_matches(nazov, referencne.keys(), n=3, cutoff=0.3)
            print(f"{nazov[:70]}: NENAJDENA V REFERENCII ({pocet_poduzlov(uzol)} poduzlov)")
            for navrh in podobne:
                print(f"    podobne v referencii: {navrh}")
            spolu += 1
            continue

        zoznam = rozdiely_stromov(referencne[nazov], uzol)
        spolu += len(zoznam)
        sparovanych += 1
        print(f"{nazov[:70]}: {len(zoznam)} rozdielov")
        if podrobne:
            for riadok in zoznam:
                print("   ", riadok)

    print(f"   sparovanych {sparovanych} z {len(vygenerovane)} vygenerovanych "
          f"({len(referencne)} v referencii)")
    return spolu


def porovnaj_kontrolne(podrobne: bool = True) -> int:
    print("=== kontrolne sablony (KS26.csv) ===")
    referencia = REFERENCNE_CSV / "KS26.csv"
    # nase subory zacinaju na urovni 1, v referencii je nad nimi este koren rocnika
    referencne = sablony_referencie(referencia, uroven=2)

    subory = sorted(KONTROLNE.glob("*.csv"))
    if not subory:
        print("   ziadne vygenerovane subory, spusti najprv main.py")
        return 1

    spolu = skontroluj_hlavicku(subory[0], referencia)
    korene = []
    for subor in subory:
        korene += strom(nacitaj_csv(subor))

    return spolu + porovnaj_sablony(sablony_podla_nazvu(korene), referencne, podrobne)


def porovnaj_akreditacne(podrobne: bool = True) -> int:
    print("\n=== akreditacne sablony (ASB26.csv, ASN26.csv) ===")
    spolu = 0

    for nas_subor, referencny_subor in [("akreditace_bc.csv", "ASB26.csv"),
                                        ("akreditace_nmgr.csv", "ASN26.csv")]:
        cesta = AKREDITACNE / nas_subor
        referencia = REFERENCNE_CSV / referencny_subor
        print(f"\n-- {nas_subor}")

        if not cesta.exists():
            print("   nevygenerovany, spusti najprv main.py")
            spolu += 1
            continue

        spolu += skontroluj_hlavicku(cesta, referencia)
        referencne = sablony_referencie(referencia, uroven=2)
        vygenerovane = sablony_podla_nazvu(strom(nacitaj_csv(cesta)))
        spolu += porovnaj_sablony(vygenerovane, referencne, podrobne)

    return spolu


def porovnaj_csv(podrobne: bool = True) -> int:
    spolu = porovnaj_kontrolne(podrobne) + porovnaj_akreditacne(podrobne)
    print(f"\nCSV spolu: {spolu} rozdielov")
    return spolu


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(0 if porovnaj_csv() == 0 else 1)
