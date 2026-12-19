"""Pravidla kontrol zo smernice a checklistu (`pravidla/pravidla.yaml`) - nacitanie a overenie tvaru suboru.

Modul nezavisi od `kontroly.py`: pokazeny subor pravidiel ma vediet ohlasit aj CI (`viable_pravidla.py`), kym
`kontroly.py` sa s nim ani nenacita (`nacitaj_pravidla` vyhodi `ChybaPravidiel` so vsetkymi chybami).
Texty chyb su len pre CI a vyvojara (subor sa upravuje rucne), preto sa neprekladaju.
"""
from fnmatch import fnmatchcase
from pathlib import Path

import yaml

from .jazyk import JAZYKY, ZDROJOVY

PRAVIDLA_PATH = Path(__file__).resolve().parent.parent / "pravidla" / "pravidla.yaml"

TYPY_PLANOV = ("jednoodborovy", "specializacia", "hlavny", "vedlajsi")
# jazyky, v ktorych musi byt text, ktory sa z pravidiel vypisuje cloveku (nazov casti SUZ); `sk` je zdrojovy
JAZYKY_TEXTU = (ZDROJOVY, *JAZYKY)
KLUCE_PLANU = {"spolu", "min", "spolocne", "specializacia", "praca", "suz", "clanok", "citacia"}
# kluce pravidelnosti predmetov (`predmety`) a zdroja zistenia (`zdroje`)
KLUCE_PREDMETOV = {"predvolena", "obdobia", "rocne", "posledny_raz", "konciace"}
KLUCE_ZDROJA = {"predpis", "clanok", "citacia"}


class ChybaPravidiel(ValueError):
    def __init__(self, chyby: list[str], path: Path):
        super().__init__(f"{path}: " + "; ".join(chyby))
        self.chyby = chyby


def _texty(hodnota) -> bool:
    return isinstance(hodnota, list) and bool(hodnota) and all(isinstance(h, str) and h.strip() for h in hodnota)


def _preklady(hodnota) -> bool:
    """Text pre cloveka (`functions/jazyk.py`, `z_udajov`): neprazdne znenie v kazdom jazyku rozhrania."""
    return isinstance(hodnota, dict) and all(isinstance(hodnota.get(kod), str) and hodnota[kod].strip()
                                             for kod in JAZYKY_TEXTU)


def _cislo(hodnota) -> bool:
    return isinstance(hodnota, int) and not isinstance(hodnota, bool) and hodnota >= 0


def kontrola_zdroja(zdroj, miesto: str) -> list[str]:
    """Chyby tvaru zdroja pravidla: `predpis` je povinny, `clanok` a `citacia` nie."""
    if not isinstance(zdroj, dict):
        return [f"{miesto}: ma byt mapa s `predpis`, pripadne `clanok` a `citacia`"]
    chyby = [f"{miesto}/{kluc}: neznamy kluc (pozna {', '.join(sorted(KLUCE_ZDROJA))})"
             for kluc in zdroj if kluc not in KLUCE_ZDROJA]
    if not isinstance(zdroj.get("predpis"), str) or not zdroj["predpis"].strip():
        chyby.append(f"{miesto}/predpis: ma byt nazov predpisu alebo zdroja udajov")
    chyby += [f"{miesto}/{kluc}: ma byt text" for kluc in ("clanok", "citacia")
              if kluc in zdroj and not (isinstance(zdroj[kluc], str) and zdroj[kluc].strip())]
    return chyby


def kontrola_pravidiel_dict(pravidla) -> list[str]:
    """Chyby tvaru nacitanych pravidiel; prazdny zoznam = da sa s nimi kontrolovat."""
    if not isinstance(pravidla, dict):
        return ["subor pravidiel nie je mapa"]
    chyby = [f"chyba kluc `{kluc}`" for kluc in ("garanti", "zaverecna_praca", "suz", "plany", "vedlajsi_plan_s",
                                                "predmety", "zdroje") if kluc not in pravidla]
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
        if not _preklady(cast.get("nazov")):
            chyby.append(f"suz/casti/{nazov}/nazov: ma byt text v jazykoch {', '.join(JAZYKY_TEXTU)}")
        if not _cislo(cast.get("kredity")):
            chyby.append(f"suz/casti/{nazov}/kredity: ma byt cele cislo")
        if not _texty(cast.get("predmety")):
            chyby.append(f"suz/casti/{nazov}/predmety: ma byt neprazdny zoznam kodov alebo vzorov")

    predmety = pravidla.get("predmety")
    if not isinstance(predmety, dict):
        chyby.append("predmety: ma byt mapa s `predvolena`, `obdobia`, `rocne`, `posledny_raz`, `konciace`")
    else:
        chyby += [f"predmety/{kluc}: neznamy kluc (pozna {', '.join(sorted(KLUCE_PREDMETOV))})"
                  for kluc in predmety if kluc not in KLUCE_PREDMETOV]
        obdobia = predmety.get("obdobia")
        if not isinstance(obdobia, dict) or not obdobia or not all(
                isinstance(k, str) and k.strip() and _cislo(v) and v > 0 for k, v in obdobia.items()):
            chyby.append("predmety/obdobia: ma byt mapa pravidelnost -> pocet poslednych obdobi (cele cislo > 0)")
        if not isinstance(predmety.get("rocne"), list) or not all(isinstance(h, str) for h in predmety["rocne"]):
            chyby.append("predmety/rocne: ma byt zoznam pravidelnosti, pri ktorych sa predmet vypisuje raz do roka")
        for kluc in ("predvolena", "posledny_raz"):
            hodnota = predmety.get(kluc)
            if not isinstance(hodnota, str) or not hodnota.strip():
                continue  # hlasi sa nizsie / pri `posledny_raz`
            if isinstance(obdobia, dict) and hodnota not in obdobia:
                chyby.append(f"predmety/{kluc}: `{hodnota}` nie je v `predmety/obdobia`")
        if not isinstance(predmety.get("predvolena"), str) or not predmety["predvolena"].strip():
            chyby.append("predmety/predvolena: ma byt pravidelnost predmetu, ktory ju neuvadza")
        posledny = predmety.get("posledny_raz")
        if not isinstance(posledny, str) or not posledny.strip():
            chyby.append("predmety/posledny_raz: ma byt pravidelnost predmetu, ktory sa vypisuje posledny raz")
        if not _texty(predmety.get("konciace")):
            chyby.append("predmety/konciace: ma byt neprazdny zoznam pravidelnosti")

    zdroje = pravidla.get("zdroje")
    if not isinstance(zdroje, dict) or not zdroje:
        chyby.append("zdroje: ma byt neprazdna mapa druh zistenia -> zdroj pravidla")
    for druh, zdroj in (zdroje if isinstance(zdroje, dict) else {}).items():
        chyby += kontrola_zdroja(zdroj, f"zdroje/{druh}")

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
            chyby += [f"{miesto}/{kluc}: ma byt text" for kluc in ("clanok", "citacia")
                      if kluc in pravidla_planu and not (isinstance(pravidla_planu[kluc], str)
                                                         and pravidla_planu[kluc].strip())]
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
