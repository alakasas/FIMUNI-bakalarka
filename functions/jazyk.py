"""Jazyk weboveho rozhrania.

Texty su v kode po slovensky a sluzia zaroven ako kluce prekladov (`preklady.py`). Aplikacia ich ukazuje
po cesky alebo po anglicky; mimo nej (CI, testy, skripty) ostava slovencina - preto tento modul nepouziva
streamlit (joby CI ho nemaju) a jazyk relacie si pyta od funkcie, ktoru nastavi `prepinac_jazyka.py`.

- `t("Uložené: {subor}", subor=...)` - text hned v aktualnom jazyku (popisy prvkov, napovedy)
- `sprava(...)` - to iste, ale pamata si sablonu; `preloz()` ju po prepnuti jazyka ukaze v novom. Pouzivaju ju
  hlasenia, ktore vznikaju v logike alebo sa ukladaju do session (zistenia kontrol, vysledok konverzie).
- `z_udajov({"sk": ..., "cs": ..., "en": ...})` - text, ktoreho preklady nie su v kode, ale v udajoch
  (nazov casti SUZ v `pravidla/pravidla.yaml`); sprava z neho sa prepina rovnako.

Prvy argument musi byt doslovny text (nie f-string), hodnoty sa dosadzaju ako parametre.
"""
from .preklady import PREKLADY

ZDROJOVY = "sk"
JAZYKY = {"cs": "Čeština", "en": "English"}
PREDVOLENY = "cs"

_zdroj = [lambda: ZDROJOVY]


def nastav_zdroj(funkcia) -> None:
    """`funkcia()` vrati kod jazyka, v ktorom sa maju texty ukazat."""
    _zdroj[0] = funkcia


def jazyk() -> str:
    return _zdroj[0]()


class Sprava(str):
    """Text v jazyku, v ktorom vznikol, so sablonou a parametrami, z ktorych sa da vypisat znova."""
    def __new__(cls, text="", sablona=None, parametre=None):
        vysledok = super().__new__(cls, text)
        vysledok.sablona = sablona
        vysledok.parametre = parametre or {}
        return vysledok


def _vykresli(sablona, parametre: dict, kod: str) -> str:
    if isinstance(sablona, dict):  # preklady su v udajoch (`z_udajov`), nie v `preklady.py`
        return sablona.get(kod) or sablona.get(ZDROJOVY) or ""
    preklady = PREKLADY.get(sablona)
    text = preklady[kod] if preklady and kod in preklady else sablona
    return text.format(**{nazov: preloz(hodnota, kod) for nazov, hodnota in parametre.items()})


def t(sablona: str, /, **parametre) -> str:
    return _vykresli(sablona, parametre, jazyk())


def sprava(sablona: str, /, **parametre) -> Sprava:
    return Sprava(_vykresli(sablona, parametre, jazyk()), sablona, parametre)


def z_udajov(texty: dict) -> Sprava:
    """Sprava z textu, ktory je v kazdom jazyku zapisany v udajoch (`{"sk": ..., "cs": ..., "en": ...}`).

    Preklady takeho textu v `preklady.py` nie su - upravuje sa so suborom, z ktoreho pochadza.
    """
    return Sprava(_vykresli(texty, {}, jazyk()), texty, {})


def spoj(oddelovac: str, casti) -> Sprava:
    """`oddelovac.join(casti)`, ktory sa da prelozit (aj oddelovac moze byt `sprava`)."""
    parametre = {f"c{i}": cast for i, cast in enumerate(casti)}
    sablona = "{oddelovac}".join("{" + nazov + "}" for nazov in parametre)
    parametre["oddelovac"] = oddelovac
    return Sprava(_vykresli(sablona, parametre, jazyk()), sablona, parametre)


def preloz(hodnota, kod: str | None = None):
    """Sprava v aktualnom jazyku (alebo v jazyku `kod`); ine hodnoty vrati, ako su."""
    # podla atributu, nie triedy: po zmene kodu su v session este objekty povodnej triedy
    sablona = getattr(hodnota, "sablona", None)
    if sablona is None:
        return hodnota
    return _vykresli(sablona, hodnota.parametre, kod or jazyk())


def preloz_vsetky(hodnoty) -> list[str]:
    return [str(preloz(hodnota)) for hodnota in hodnoty]
