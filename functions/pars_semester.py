from typing import List, Optional, Tuple

def pars_semester(text: str) -> Tuple[List[str], List[Optional[int]]]:


    list1 = []
    list2 = []

    if "/" not in text:
        for num in text.split(","):
            list1.append(str(num))
            list2.append(None)
        return list1, list2

    part1, part2 = text.split("/")

    list1 = [str(x) for x in part1.split(",")]
    list2 = [int(x) for x in part2.split(",")]

    return list1, list2


def semester_polozky(polozka, specializacia: str, nahradny=None,
                     posledny: bool = False) -> str:
    """Semester polozky do stlpca SEMESTR.

    Pri predmete vo viacerych semestroch sa obidve referencie rozhodli inak:
    kontrolna sablona uvadza ten **prvy**, akreditacna ten **posledny**
    (22 z 23 takych predmetov v ASB26/ASN26, vynimka je SB200 v bc_kyber) —
    preto `posledny`.
    Zapis `dev:2 ops:1` ma iny semester pre kazdu specializaciu; pre inu
    specializaciu ako uvedene nie je semester znamy.
    `nahradny` je semester volby — plati pre jej predmety, ked ho samy nemaju
    (`Profilace` v bc_kyber ma `semester: 4` na volbe a referencia ho ma pri
    kazdom predmete bloku).
    """
    if isinstance(polozka, dict) and "semester" in polozka:
        text = str(polozka["semester"])
    elif nahradny is not None:
        text = str(nahradny)
    else:
        return ""
    if ":" in text:
        text = next((kus.split(":")[1] for kus in text.split(" ")
                     if kus.split(":")[0] == specializacia), "")
        if not text:
            return ""
    semestre = pars_semester(text)[0]
    return semestre[-1] if posledny else semestre[0]

