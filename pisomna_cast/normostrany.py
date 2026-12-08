"""Pocet normostran textovej casti prace (1 normostrana = 1800 znakov s medzerami).

    python pisomna_cast/normostrany.py           # fi-pdflatex.tex vedla skriptu
    python pisomna_cast/normostrany.py iny.tex   # iny subor

Pocita telo prace od `\\chapter*{Uvod}` po `\\printbibliography`, teda BEZ titulky,
vyhlasenia, zhrnutia, obsahu, zoznamov a bibliografie. Z textu zahodi LaTeXove prikazy,
komentare, `\\cite` a `\\label`; obsah `\\texttt{}`, `\\emph{}` a podobnych zachova, lebo
sa vytlaci. Ukazky kodu (`verbatim`, `lstlisting`, `\\lstinputlisting`) vypise zvlast - zvycajne sa do rozsahu
textu nepocitaju.
"""

import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

NORMOSTRANA = 1800
ZAKLAD = Path(__file__).resolve().parent

UKAZKA = r"\\begin\{(verbatim|lstlisting)\}(.*?)\\end\{\1\}"
# `\lstinputlisting[...]{subor}` - ukazka vlozena zo suboru (jej obsah treba precitat z disku)
VLOZENA = r"\\lstinputlisting\s*(\[[^\]]*\])?\{([^{}]*)\}"


def ocisti(tex: str) -> str:
    """LaTeX -> holy text, ktory sa v PDF vytlaci (bez ukazok kodu)."""
    tex = re.sub(r"(?<!\\)%.*", "", tex)                    # komentare
    tex = re.sub(UKAZKA, " ", tex, flags=re.DOTALL)         # ukazky kodu sa pocitaju zvlast
    tex = re.sub(VLOZENA, " ", tex)                         # inak by sa ratal nazov suboru
    # prikazy, ktore sa v texte vobec nevytlacia
    tex = re.sub(r"\\(label|addcontentsline|markright|printbibliography)\s*(\[[^\]]*\])?(\{[^{}]*\})*", " ", tex)
    tex = re.sub(r"\\cite\s*\{[^{}]*\}", " ", tex)
    tex = re.sub(r"\\ref\s*\{[^{}]*\}", "0", tex)           # cislo odkazu je jeden znak
    tex = re.sub(r"\\lstinline\|([^|]*)\|", r"\1", tex)     # inline kod sa vytlaci
    # makra, ktorych argument sa vytlaci (texttt, emph, chapter, section, ...); vnorene az do 5 urovni
    for _ in range(5):
        tex = re.sub(r"\\[a-zA-Z@]+\s*(\[[^\]]*\])?\{([^{}]*)\}", r"\2", tex)
    tex = re.sub(r"\\begin\{[a-zA-Z*]+\}(\[[^\]]*\])?|\\end\{[a-zA-Z*]+\}|\\item\b", " ", tex)
    tex = re.sub(r"\\[a-zA-Z@]+\b|\\\\", " ", tex)          # zvysne makra a zalomenia
    tex = tex.replace("~", " ").replace("$", "").replace("--", "-")
    tex = re.sub(r"[{}]", "", tex)
    tex = re.sub(r"\\(.)", r"\1", tex)                      # escapovane znaky (\_, \&, \%)
    return re.sub(r"\s+", " ", tex).strip()


def telo(tex: str) -> str:
    """Cast suboru, ktora je textom prace: od Uvodu po bibliografiu."""
    zaciatok = tex.index(r"\chapter*{Úvod}") if r"\chapter*{Úvod}" in tex else 0
    koniec = tex.index(r"\printbibliography") if r"\printbibliography" in tex else len(tex)
    return tex[zaciatok:koniec]


def ns(znakov: int) -> float:
    return znakov / NORMOSTRANA


def main() -> int:
    cesta = Path(sys.argv[1]) if len(sys.argv) > 1 else ZAKLAD / "fi-pdflatex.tex"
    if not cesta.exists():
        print(f"subor {cesta} neexistuje")
        return 1
    zdroj = telo(cesta.read_text(encoding="utf-8"))
    text = ocisti(zdroj)

    print(f"=== {cesta.name}: telo prace (Uvod -> bibliografia) ===")
    print(f"  znakov s medzerami: {len(text):>7}")
    print(f"  znakov bez medzier: {len(text.replace(' ', '')):>7}")
    print(f"  slov:               {len(text.split()):>7}")
    print(f"  NORMOSTRAN:         {ns(len(text)):>7.1f}")

    ukazky = [m.group(2) for m in re.finditer(UKAZKA, zdroj, flags=re.DOTALL)]  # len obsah, bez begin/end
    for m in re.finditer(VLOZENA, zdroj):  # vlozene ukazky - cesta je relativna k .tex suboru
        subor = cesta.parent / m.group(2)
        if subor.exists():
            ukazky.append(subor.read_text(encoding="utf-8"))
    if ukazky:
        znakov = sum(len(re.sub(r"\s+", " ", u).strip()) for u in ukazky)
        print(f"\n  ukazky kodu ({len(ukazky)}x): {znakov} znakov = {ns(znakov):.2f} ns"
              f"  ->  spolu {ns(len(text) + znakov):.1f} ns")

    kapitoly = [(m.start(), m.group(1)) for m in re.finditer(r"\\chapter\*?\{([^{}]*)\}", zdroj)]
    if kapitoly:
        print("\n=== po kapitolach ===")
        for i, (poz, nazov) in enumerate(kapitoly):
            do = kapitoly[i + 1][0] if i + 1 < len(kapitoly) else len(zdroj)
            cast = ocisti(zdroj[poz:do])
            print(f"  {len(cast):>6} znakov = {ns(len(cast)):>5.1f} ns   {re.sub(r'[{}]', '', nazov)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
