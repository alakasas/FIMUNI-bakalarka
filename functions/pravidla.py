"""Pravidla kontrol zo smernice a checklistu (`pravidla/pravidla.yaml`) - nacitanie a overenie tvaru suboru.

Modul nezavisi od `kontroly.py`: pokazeny subor pravidiel ma vediet ohlasit aj CI (`viable_pravidla.py`), kym
`kontroly.py` sa s nim ani nenacita (`nacitaj_pravidla` vyhodi `ChybaPravidiel` so vsetkymi chybami).
Texty chyb su len pre CI a vyvojara (subor sa upravuje rucne), preto sa neprekladaju.
"""
from fnmatch import fnmatchcase
from pathlib import Path

import yaml

PRAVIDLA_PATH = Path(__file__).resolve().parent.parent / "pravidla" / "pravidla.yaml"

TYPY_PLANOV = ("jednoodborovy", "specializacia", "hlavny", "vedlajsi")
KLUCE_PLANU = {"spolu", "min", "spolocne", "specializacia", "praca", "suz"}


class ChybaPravidiel(ValueError):
    def __init__(self, chyby: list[str], path: Path):
        super().__init__(f"{path}: " + "; ".join(chyby))
        self.chyby = chyby


def _texty(hodnota) -> bool:
    return isinstance(hodnota, list) and bool(hodnota) and all(isinstance(h, str) and h.strip() for h in hodnota)


def _cislo(hodnota) -> bool:
    return isinstance(hodnota, int) and not isinstance(hodnota, bool) and hodnota >= 0


def kontrola_pravidiel_dict(pravidla) -> list[str]:
    """Chyby tvaru nacitanych pravidiel; prazdny zoznam = da sa s nimi kontrolovat."""
    if not isinstance(pravidla, dict):
        return ["subor pravidiel nie je mapa"]
    chyby = [f"chyba kluc `{kluc}`" for kluc in ("garanti", "zaverecna_praca", "suz", "plany", "vedlajsi_plan_s")
             if kluc not in pravidla]
    vedlajsi = pravidla.get("vedlajsi_plan_s")
    if "vedlajsi_plan_s" in pravidla and not (_texty(vedlajsi) and all(t in TYPY_PLANOV and t != "vedlajsi"
                                                                         for t in vedlajsi)):
        chyby.append(f"vedlajsi_plan_s: ma byt neprazdny zoznam typov planu z {', '.join(TYPY_PLANOV[:-1])}")

    garanti = pravidla.get("garanti") or {}
    for typ, tituly in (garanti.get("program") or {}).items():
        if not _texty(tituly):
            chyby.append(f"garanti/program/{typ}: ma byt neprazdny zoznam titulov")
    for typ, podla_p in (garanti.get("predmet") or {}).items():
        if not isinstance(podla_p, dict):
            chyby.append(f"garanti/predmet/{typ}: ma byt mapa Z/P -> tituly")
            continue
        for p, tituly in podla_p.items():
            if p not in ("Z", "P"):
                chyby.append(f"garanti/predmet/{typ}/{p}: profil predmetu je Z alebo P")
            if not _texty(tituly):
                chyby.append(f"garanti/predmet/{typ}/{p}: ma byt neprazdny zoznam titulov")

    if "zaverecna_praca" in pravidla and not _texty(pravidla["zaverecna_praca"]):
        chyby.append("zaverecna_praca: ma byt neprazdny zoznam kodov")

    suz = pravidla.get("suz") or {}
    if not _texty(suz.get("jazyky_programu")):
        chyby.append("suz/jazyky_programu: ma byt neprazdny zoznam jazykov (napr. [CZ])")
    if not isinstance(suz.get("casti"), dict) or not suz["casti"]:
        chyby.append("suz/casti: ma byt neprazdna mapa casti SUZ")
    for nazov, cast in (suz.get("casti") or {}).items():
        if not isinstance(cast, dict):
            chyby.append(f"suz/casti/{nazov}: ma byt mapa s `nazov`, `kredity`, `predmety`")
            continue
        if not isinstance(cast.get("nazov"), str) or not cast["nazov"].strip():
            chyby.append(f"suz/casti/{nazov}/nazov: ma byt text")
        if not _cislo(cast.get("kredity")):
            chyby.append(f"suz/casti/{nazov}/kredity: ma byt cele cislo")
        if not _texty(cast.get("predmety")):
            chyby.append(f"suz/casti/{nazov}/predmety: ma byt neprazdny zoznam kodov alebo vzorov")

    for typ, plany in (pravidla.get("plany") or {}).items():
        if not isinstance(plany, dict):
            chyby.append(f"plany/{typ}: ma byt mapa typ planu -> pravidla")
            continue
        for typ_planu, pravidla_planu in plany.items():
            miesto = f"plany/{typ}/{typ_planu}"
            if typ_planu not in TYPY_PLANOV:
                chyby.append(f"{miesto}: typ planu je jeden z {', '.join(TYPY_PLANOV)}")
            if not isinstance(pravidla_planu, dict):
                chyby.append(f"{miesto}: ma byt mapa")
                continue
            chyby += [f"{miesto}/{kluc}: neznamy kluc (pozna {', '.join(sorted(KLUCE_PLANU))})"
                      for kluc in pravidla_planu if kluc not in KLUCE_PLANU]
            if not _cislo(pravidla_planu.get("spolu")):
                chyby.append(f"{miesto}/spolu: ma byt cele cislo")
            chyby += [f"{miesto}/{kluc}: ma byt cele cislo" for kluc in ("min", "spolocne", "praca")
                      if kluc in pravidla_planu and not _cislo(pravidla_planu[kluc])]
            if "suz" in pravidla_planu and not isinstance(pravidla_planu["suz"], bool):
                chyby.append(f"{miesto}/suz: ma byt true alebo false")
            rozsah = pravidla_planu.get("specializacia")
            if rozsah is not None and not (isinstance(rozsah, list) and len(rozsah) == 2
                                           and all(map(_cislo, rozsah)) and rozsah[0] <= rozsah[1]):
                chyby.append(f"{miesto}/specializacia: ma byt [od, do]")
            if typ_planu == "specializacia" and not {"spolocne", "specializacia"} <= set(pravidla_planu):
                chyby.append(f"{miesto}: plan so specializaciou potrebuje `spolocne` a `specializacia`")
    return chyby


def kontrola_pravidiel(path: Path = PRAVIDLA_PATH) -> list[str]:
    """Chyby suboru pravidiel (neda sa nacitat, zly tvar)."""
    try:
        pravidla = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as chyba:
        return [f"subor pravidiel sa neda nacitat: {chyba}"]
    return kontrola_pravidiel_dict(pravidla)


def nacitaj_pravidla(path: Path = PRAVIDLA_PATH) -> dict:
    chyby = kontrola_pravidiel(path)
    if chyby:
        raise ChybaPravidiel(chyby, path)
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def zodpoveda(kod, vzory) -> bool:
    """Zodpoveda kod predmetu niektoremu vzoru (`CORE*`, `FSpS:p9*`)? Velkost pismen nerozhoduje."""
    return any(fnmatchcase(str(kod).lower(), vzor.lower()) for vzor in vzory)
