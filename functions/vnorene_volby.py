from typing import *


def _volby(polozky) -> Iterator[Tuple[str, Dict]]:
    """Dvojice (meno, telo) pre kazdu volbu v zozname polozok."""
    for polozka in polozky or []:
        if not isinstance(polozka, dict) or "code" in polozka:
            continue
        meno, telo = next(iter(polozka.items()))
        if isinstance(telo, dict):
            yield meno, telo


def vnorene_volby(polozky) -> Set[str]:
    """Mena volieb, ktore su do inej volby vnorene cez {choice: meno}.

    Referencovana volba je v `base` uvedena aj sama o sebe — tak ju potrebuje
    JSON, ktory ma `choices` ploche. Do stromu sablony ale patri len raz, a to
    rozbalena do volby, ktora ju odkazuje (pozri `rozbal_volbu`).
    """
    mena = set()
    for _, telo in _volby(polozky):
        for polozka in telo.get("list") or []:
            if isinstance(polozka, dict) and "choice" in polozka:
                mena.add(polozka["choice"])
    return mena


def rozbal_volbu(info: Dict, polozky) -> List:
    """Zoznam predmetov volby s vnorenymi volbami rozbalenymi na mieste.

    ASB26 pre vnorenu volbu samostatny uzol nevytvara — jej predmety uvadza
    priamo pod nadradenou volbou (`Návrh algoritmů` v bc_bio ma pod sebou
    IB114, C2142 aj C2143).
    """
    vysledok = []
    for polozka in info.get("list") or []:
        if isinstance(polozka, dict) and "choice" in polozka:
            telo = dict(_volby(polozky)).get(polozka["choice"])
            if telo is None:
                raise ValueError(f"vnorena volba {polozka['choice']!r} nie je v base")
            vysledok.extend(rozbal_volbu(telo, polozky))
        else:
            vysledok.append(polozka)
    return vysledok
