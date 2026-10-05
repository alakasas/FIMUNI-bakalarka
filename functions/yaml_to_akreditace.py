"""Akreditacna sablona (ASB26.csv / ASN26.csv) z jedneho YAMLu.

Generujeme styri urovne stromu; uroven 1 je spolocny koren vsetkych programov,
ten do vystupu nepatri:

    2  program          `name_sablona_akreditace`
    3  specializacia    `akreditCZ` (vratane ID uzla z ISu)
    4  sekcie           povinne programu / povinne specializacie / volne kredity
    5  predmety a volby (predmety volby su na urovni 6)

Uroven 4 je to, co akreditacnu sablonu odlisuje od kontrolnej: tam patria
vsetky predmety pod jeden uzol, tu su rozdelene do troch sekcii.
"""

from pathlib import Path
from typing import *
from datetime import datetime
import itertools
import yaml
from .header import header
from .nazvy_v_sablonach import nazov_v_sablone, nazov_en_v_akreditaci
from .codes_of_facults import rozloz_kod, je_zastupny
from .pars_semester import semester_polozky
from .vnorene_volby import vnorene_volby, rozbal_volbu
from .cores import rozbal_core

# Nazvy sekcii urovne 4 a kreditova poziadavka volnej sekcie.
#
# Referencia tieto nazvy pise pri kazdom programe trochu inak — `Povinne`
# miesto `Povinné` v ASN26 pri nmgr_rsss a nmgr_swing, dvojjazycne
# `Obligatory courses of the programme / ...` pri nmgr_pskb, `Povinné předměty`
# pri nmgr_ucit, `Volitelné předměty` miesto `Volitelné kredity` v ASB26.
# Nazvy sekcii nie su udaj o programe, len popis, takze sa negeneruju z YAMLu:
# pouziva sa jeden kanonicky tvar, ten najcastejsi v referencii. Co sedat musi,
# su kody predmetov a to, do ktorej sekcie patria.
SEKCIA_PROGRAMU = "Povinné předměty studijního programu"
SEKCIA_SPECIALIZACIE = "Povinné předměty specializace"
SEKCIA_VOLNA = "Volitelné kredity"
VOLNE_KREDITY = "13"


def volba_min(typ: str) -> Tuple[str, str]:
    """MIN_POCET a MIN_KREDITU uzla volby zo zapisu `min_pocet:min_kreditov`.

    Pri poziadavke na kredity ma akreditacna sablona MIN_POCET `vse`
    (73 zo 77 uzlov s MIN_KREDITU v ASB26/ASN26) — kontrolna ho ma prazdny,
    preto to nie je spolocne s `yaml_to_kontrolni`.
    """
    pocet, kredity = typ.split(":")
    return ("vše", kredity) if pocet == "0" else (pocet, "")


def yaml_to_akreditace(input_path: Path) -> List[List[str]]:

    znacka = datetime.now().strftime("%d. %m. %Y %H.%M.%S")

    counter = itertools.count(start=2)
    posledne_id_urovne: Dict[int, int] = {0: 0, 1: 1}
    result: List[List[str]] = []

    with open(input_path, "r", encoding="utf-8") as file:
        data = yaml.safe_load(file)

    def riadok(uroven: int, **hodnoty: Any) -> None:
        """Zapise riadok na danej urovni; ID a RODIC_ID doplni zo zasobnika urovni."""
        posledne_id_urovne[uroven] = next(counter)
        hodnoty.setdefault("FAKULTA_SABLONY", data["faculty_code"])
        hodnoty.setdefault("TYP_SABLONY", "a")
        hodnoty["ID"] = posledne_id_urovne[uroven]
        hodnoty["RODIC_ID"] = posledne_id_urovne[uroven - 1]
        hodnoty["UROVEN_ZANORENI"] = uroven
        hodnoty["ZMENENO"] = znacka
        hodnoty["ZMENIL"] = "lukas"
        result.append([str(hodnoty.get(stlpec, "")) for stlpec in header])

    # volby rozbalene do inej volby sa samostatnym uzlom uz negeneruju
    volby_vnorene_inde = vnorene_volby(data["base"])

    subor = Path(input_path).name
    nazov_sablony = data.get("name_sablona_akreditace") or data.get("nameCZ") or subor
    if not data.get("name_sablona_akreditace"):
        print(f"  {subor}: chyba name_sablona_akreditace, pouzity nameCZ ({nazov_sablony!r})")

    def predmety_volby(info: Dict) -> List:
        """Predmety volby bez tych, ktore referencia nema.

        Volba bez jedineho takeho predmetu nema v sablone co kontrolovat
        (`tv` so zastupnym `FSpS:p9*`, `minorsem` s prazdnym `list`).
        """
        return [p for p in rozbal_core(rozbal_volbu(info, data["base"]), nazov_sablony)
                if not je_zastupny(p)]

    def volby_sekcie(bloky: List[Tuple[List, bool]]) -> Iterator[Tuple[Dict, List]]:
        """Volby sekcie a ich predmety, bez tych, co sa do sablony nedostanu."""
        for polozky, vynechat_vnorene in bloky:
            for polozka in polozky or []:
                if "code" in polozka or "textCZ" in polozka or "textEN" in polozka:
                    continue
                meno, info = next(iter(polozka.items()))
                if vynechat_vnorene and meno in volby_vnorene_inde:
                    continue
                predmety = predmety_volby(info)
                if predmety:
                    yield info, predmety

    def zapis_sekciu(bloky: List[Tuple[List, bool]], specializacia: str) -> None:
        """Predmety a volby jednej sekcie na urovni 5 (predmety volieb na 6).

        `bloky` su zoznamy polozek, z ktorych sekcia vznikla, s priznakom, ci sa
        z nich maju vynechat volby vnorene do inej volby — `base` ano, blok
        specializacie nie.
        """
        # Predmet uvedeny v tej istej sekcii aj samostatne, aj vo volbe, ma
        # v referencii len jeden vyskyt — ten vo volbe. Samostatny zapis je
        # v YAMLe kvoli `plan` v JSONe (`skip: ["json_base"]`), jeho `semester`
        # je ale jediny zdroj semestra pre predmet vo volbe, ktora ho sama
        # neuvadza (`MV013` vo `Statistika` v nmgr_pskb).
        vo_volbach = {rozloz_kod(p, data["faculty_code"])[0]
                      for _, predmety in volby_sekcie(bloky) for p in predmety}
        samostatne = {rozloz_kod(p, data["faculty_code"])[0]: p
                      for polozky, _ in bloky for p in polozky or []
                      if "code" in p and "semester" in p}

        uz_v_sekcii: Set[str] = set()
        for polozky, vynechat_vnorene in bloky:
            for polozka in polozky or []:
                if "code" in polozka:
                    if polozka.get("omit"):
                        continue
                    kod, fakulta = rozloz_kod(polozka, data["faculty_code"])
                    # ten isty predmet dvakrat pod jednym uzlom nedava zmysel —
                    # blok specializacie casto opakuje to, co uz je v `base`
                    if kod in uz_v_sekcii or kod in vo_volbach:
                        continue
                    uz_v_sekcii.add(kod)
                    # niektore predmety visia v sablone vo vlastnom uzle —
                    # SDIPR pod `Diplomová práce`, SBAPR pod `Bakalářská práce`
                    uroven = 5
                    if polozka.get("uzel_akreditace"):
                        riadok(5, NAZEV=polozka["uzel_akreditace"], MIN_POCET="vše")
                        uroven = 6
                    riadok(
                        uroven,
                        KOD_PREDMETU=kod,
                        FAKULTA_PREDMETU=fakulta,
                        PROFILACE=polozka.get("profile", ""),
                        MIN_POCET="1",
                        POZADOVANE_UKONCENI=polozka.get("ukonceni", ""),
                        SEMESTR=semester_polozky(polozka, specializacia, posledny=True),
                    )
                    continue

                if "textCZ" in polozka or "textEN" in polozka:
                    continue

                meno, info = next(iter(polozka.items()))
                if vynechat_vnorene and meno in volby_vnorene_inde:
                    continue
                predmety = predmety_volby(info)
                if not predmety:
                    continue

                min_pocet, min_kreditu = volba_min(info["type"])
                riadok(
                    5,
                    NAZEV=nazov_v_sablone(info["refnCZ"], akreditacna=True),
                    NAZEV_ANGLICKY=nazov_en_v_akreditaci(info.get("refnEN", "")),
                    MIN_POCET=min_pocet,
                    MIN_KREDITU=min_kreditu,
                    POKYNY=info.get("pokiny", ""),
                )
                # Na rozdiel od kontrolnej sablony sa semester zapisuje aj pri
                # kreditovej volbe — `sem3` v nmgr_tei ma `semester: 4` na volbe
                # a ASN26 ho ma pri kazdom jej predmete. Z viacsemestroveho zapisu
                # volby sa berie prvy semester, nie posledny ako pri samostatnom
                # predmete (`advmath` ma `1,2,2,3` a referencia ma 1 pri 7 z 10).
                semester_volby = semester_polozky(info, specializacia)
                for predmet in predmety:
                    kod, fakulta = rozloz_kod(predmet, data["faculty_code"])
                    semester = semester_polozky(predmet, specializacia) or semester_volby
                    if not semester:
                        semester = semester_polozky(samostatne.get(kod, {}), specializacia,
                                                    posledny=True)
                    riadok(
                        6,
                        KOD_PREDMETU=kod,
                        FAKULTA_PREDMETU=fakulta,
                        PROFILACE="" if isinstance(predmet, str) else predmet.get("profile", ""),
                        MIN_POCET="1",
                        POZADOVANE_UKONCENI="" if isinstance(predmet, str)
                        else predmet.get("ukonceni", ""),
                        SEMESTR=semester,
                    )

    # program bez specializacii — base patri priamo pod program, inak by sa
    # nevygenerovalo vobec nic (`spec: {}` v bc_plin a bc_poin)
    specializacie = data.get("spec") or {"single": {}}

    riadok(2, NAZEV=nazov_sablony)

    for spec_name, spec_dict in specializacie.items():
        nazov_specializacie = (spec_dict.get("akreditCZ") or spec_dict.get("nameCZ")
                               or nazov_sablony)
        if not spec_dict.get("akreditCZ"):
            print(f"  {subor}: specializacia {spec_name!r} nema akreditCZ, "
                  f"pouzity {nazov_specializacie!r}")

        riadok(
            3,
            NAZEV=nazov_specializacie,
            NAZEV_ANGLICKY=spec_dict.get("akreditEN") or spec_dict.get("nameEN") or "",
            PREZENTOVAT_VCETNE_PODUZLU="a",
            MIN_POCET="vše",
        )

        # program bez specializacii (`single`) ma len sekciu programu, do ktorej
        # patri cely `base`
        predmety_specializacie = [] if spec_name == "single" else (data.get(spec_name) or [])

        riadok(4, NAZEV=SEKCIA_PROGRAMU, MIN_POCET="vše", POVINNOST="P")
        zapis_sekciu([(data["base"], True)], spec_name)

        if predmety_specializacie:
            riadok(4, NAZEV=SEKCIA_SPECIALIZACIE, MIN_POCET="vše", POVINNOST="P")
            zapis_sekciu([(predmety_specializacie, False)], spec_name)

        riadok(4, NAZEV=SEKCIA_VOLNA, MIN_POCET="vše", MIN_KREDITU=VOLNE_KREDITY)

    return result
