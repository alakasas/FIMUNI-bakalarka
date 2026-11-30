"""Porovnanie dvoch studii: co maju spolocne a co ma kazde z nich samostatne.

`porovnaj` a `najpodobnejsi_priechod` vracaju **vypis** - strukturu, z ktorej
`zalozka_porovnanie.py` vykresli dva stlpce vedla seba (vlavo 1. studium, vpravo 2.):

    vypis    {"hlavicka": (popis 1, popis 2), "spolocne": [riadok], "a": [riadok], "b": [riadok],
              "kredity_spolu": (kredity 1, kredity 2), "kredity_oddelene": (kredity 1, kredity 2)}
             `hlavicka` povie, kolko studii vypis ma: **jedno studium** (`prehlad`) je prehlad
             bez porovnania - vsetko je na strane `a`, `oddelene` je prazdne a vypis sa
             vykresli v jednom stlpci
    riadok   {"druh": "predmet" | "text" | "odkaz" | "volba", "a": ..., "b": ..., "odlisne": {udaje}}
             `a` / `b` je obsah riadku v tom studiu, alebo `None`, ked v nom polozka nie je (taka
             strana sa zafarbi cela); `odlisne` su udaje, ktore sa medzi studiami lisia
    predmet  {"kod", "sem", "completion", "credits", "p", "za", "nobase"} - `za` je, za co sa
             predmet zapocital (`None` = povinny); `completion` a `credits` su z YAMLu, inak
             z XML, `sem` je z YAMLu pre toto studium (`_plan`) a `nobase` znamena polozku,
             ktora je len v plane (vo vypise s poznamkou)
    volba    hlavicka {"nazov", "type", "sem", "nobase", "poznamky", "kredity", "nezname"}
             a vnorene `riadky`
    kredity  (sucet, kody predmetov, ktorych kredity nepozname - do suctu nejdu)

Sekcia `oddelene` ma na jednom riadku polozku 1. studia aj polozku 2. (su to **ine veci**,
nie dve strany tej istej) - zafarbene su cele, kazda svojou farbou. Preto `riadok` sam
nepovie, ci su jeho strany porovnanim alebo dvoma samostatnymi polozkami; vie to sekcia.
"""
from pathlib import Path
import yaml

from .jazyk import sprava
from .editor_predmety import udaje_xml, z_xml
from .pars_semester import pars_semester
from .yaml_to_json import rozober, preskakuje_base, SKIPBASE

# udaje predmetu, ktore sa medzi studiami porovnavaju (co nesedi, vo vypise sa zvyrazni)
UDAJE_PREDMETU = ("sem", "completion", "credits", "p")


def _kluce_specializacii(yaml_dict):
    # focs / variants / specializations su tri nazvy pre to iste
    for kluc in ("focs", "variants", "specializations"):
        if kluc in yaml_dict:
            return list(yaml_dict[kluc])
    return ["single"]


def nacitaj_studia(yaml_dir: Path) -> list[dict]:
    """Vsetky studia (program + zameranie) z YAMLov v priecinku.

    Studium je `{"program", "zameranie", "subor", "bloky"}`; `bloky` su kluce
    blokov, z ktorych sa sklada (`base` sa pridava vzdy, ak ho nevypne SKIPBASE).
    Zameranie, ktore ma v `spec:` vlastne `focs`, sa ponuka samo aj spolu s kazdym
    z nich (`uni` aj `uni / open`).
    """
    studia = []
    for subor in sorted(Path(yaml_dir).rglob("*")):
        if not (subor.is_file() and subor.suffix.lower() in {".yaml", ".yml"}):
            continue
        with open(subor, "r", encoding="utf-8") as file:
            studia += studia_programu(yaml.safe_load(file), subor.name)
    return studia


def studia_programu(yaml_dict: dict, subor: str = "") -> list[dict]:
    """Studia jedneho programu (pozri `nacitaj_studia`) - aj z neulozeneho programu v editore."""
    spec = yaml_dict.get("spec") or {}

    def nazov(kluc):
        # rozpracovany program (kopia sablony) nazvy este nema - podobor je potom poznat po kluci bloku
        return (spec.get(kluc) or {}).get("nameCZ") or yaml_dict.get("nameCZ") or kluc

    studia = []
    for kluc in _kluce_specializacii(yaml_dict):
        studia.append({"program": yaml_dict.get("nameCZ"), "zameranie": nazov(kluc),
                       "subor": subor, "bloky": [kluc], "yaml": yaml_dict})
        for fok in (spec.get(kluc) or {}).get("focs") or []:
            studia.append({"program": yaml_dict.get("nameCZ"),
                           "zameranie": f"{nazov(kluc)} / {nazov(fok)}",
                           "subor": subor, "bloky": [kluc, fok], "yaml": yaml_dict})
    return studia


def popis_studia(studium: dict) -> str:
    return f"{studium['program'] or studium['subor']} - {studium['zameranie']} ({studium['subor']})"


def popis_suboru(studium: dict) -> str:
    """Prvy krok vyberu studia. Subor je na zaciatku - nazov programu maju ceska a anglicka verzia rovnaky."""
    return f"{studium['subor']} - {studium['program']}" if studium["program"] else studium["subor"]


def studia_podla_suboru(studia: list[dict]) -> dict[str, dict[str, dict]]:
    """{popis suboru: {zameranie: studium}} - studium sa vybera najprv suborom, potom podoborom v nom."""
    podla_suboru = {}
    for studium in studia:
        podla_suboru.setdefault(popis_suboru(studium), {})[studium["zameranie"]] = studium
    return podla_suboru


# --- obsah studia ---

def nacitaj_slovniky() -> dict:
    """Predmety z XML; ked sa nedaju nacitat, porovnanie bezi aj bez nich (udaje budu len z YAMLu)."""
    try:
        from .kontroly import nacitaj_xml
        return nacitaj_xml()
    except Exception:
        return {}


def _cele_cislo(hodnota) -> int | None:
    """Cele cislo z YAMLu (uz je `int`) alebo z XML (tam su aj retazce); inak None. Nula je hodnota, nie None."""
    if hodnota is None or isinstance(hodnota, bool):
        return None
    return int(hodnota) if isinstance(hodnota, int) or str(hodnota).strip().isdigit() else None


def _plan(udaje: dict, bloky: list) -> tuple[str, int | None]:
    """(semestre, kredity) polozky v plane tohto studia; mini-jazyk `sem:` opisuje CLAUDE.md.

    `sem: 3` -> `("3", None)`, `sem: "5,6/14,6"` -> `("5,6", 20)` (kredity su sucet za semestre),
    `sem: "dev:2 ops:1"` -> podla bloku tohto studia (`base` plati pre kazde). Polozka, ktora
    pre toto studium v plane nie je, dostane `("", None)` - tak ako ju generator do planu nedava.
    """
    text = str(udaje.get("sem", "")).strip()
    if not text:
        return "", None
    if ":" in text:
        # predpona `base` plati pre kazdu specializaciu - aj pre tu, ktora `base` preskakuje
        casti = (kus.split(":", 1) for kus in text.split())
        texty = [hodnota for predpona, hodnota in casti if predpona == "base" or predpona in bloky]
    else:
        texty = [text]
    semestre, kredity = [], []
    for kus in texty:
        try:
            v_semestroch, za_semestre = pars_semester(kus)
        except ValueError:  # zly zapis `sem` (kontroly ho hlasia) nema zhodit cele porovnanie
            return text, None
        semestre += v_semestroch
        kredity += [kr for kr in za_semestre if kr is not None]
    # ten isty semester dvakrat (`"5,6,6"`) staci raz, kredity za obidva vypisy sa scitaju
    return ",".join(dict.fromkeys(semestre)), sum(kredity) if kredity else None


def _spoj_semestre(*hodnoty: str) -> str:
    return ",".join(dict.fromkeys(s for hodnota in hodnoty for s in hodnota.split(",") if s))


def _polozka(kod: str, udaje: dict, slovniky: dict, bloky: list, len_plan: bool = False) -> dict:
    """Predmet do vypisu.

    Kredity su tie, co predmet da za doporucene ukoncenie (`doporucene_kr` z XML, `2+1` = 3 -
    scita ich `z_xml`). Ked ale polozka ma vlastne `completion` a ine, nez XML doporucuje,
    doporucene kredity za nej neplatia: vtedy sa berie `credits` z YAMLu a az po nom `kr` z XML.
    **Kredity uvedene v `sem` maju prednost** (`SDIPR: {sem: "3,4/5,15"}` = 5 + 15) - to je, co
    predmet v tomto studiu da.

    `len_plan` je polozka s `nobase`: do povinnych predmetov nepatri, takze kredity ma len tie
    z `sem` a inak ziadne - plati ju volba, v ktorej je, a dvakrat sa pocitat nemaju.
    """
    semestre, kredity_planu = _plan(udaje, bloky)
    doporucene_kr, doporucene_completion, _ = z_xml(kod, slovniky)
    completion = str(udaje.get("completion") or "").strip()
    moznosti = [udaje.get("credits"), udaje_xml(kod, slovniky).get("kr")]
    if not completion or completion == doporucene_completion:
        moznosti.insert(0, doporucene_kr)
    if kredity_planu is None and not len_plan:
        kredity_planu = next((kr for kr in map(_cele_cislo, moznosti) if kr is not None), None)
    return {"kod": kod, "za": None, "p": udaje.get("p") or "", "sem": semestre, "nobase": len_plan,
            "completion": completion or doporucene_completion, "credits": kredity_planu}


def _poziadavka(typ) -> tuple[int, int]:
    """`type` volby (`"min_pocet:min_kreditov"`) -> (pocet, kredity); co nie je cislo, sa berie ako 0."""
    pocet, kredity = (str(typ or "").split(":") + ["0", "0"])[:2]
    return _cele_cislo(pocet) or 0, _cele_cislo(kredity) or 0


def _polozky_volby(zoznam, slovniky: dict, bloky: list):
    """Zoznam volby -> ({kod: predmet}, [odkazy na ine volby], [texty])."""
    predmety, odkazy, texty = {}, [], []
    for v_zozname in zoznam or []:
        druh, nazov, udaje = rozober(v_zozname)
        if druh == "odkaz":
            odkazy.append(nazov)
        elif druh == "text":
            texty.append(udaje["textCZ"])
        else:
            predmety[nazov] = _polozka(nazov, udaje, slovniky, bloky)
    return predmety, odkazy, texty


def _definicie_volieb(yaml_dict: dict) -> dict:
    """{nazov: udaje} volieb definovanych priamo v blokoch programu (ciel odkazu `{choice: X}` v bloku)."""
    definicie = {}
    for blok in ["base"] + list(yaml_dict.get("spec") or {}):
        for polozka in yaml_dict.get(blok) or []:
            if polozka != SKIPBASE and rozober(polozka)[0] == "volba":
                definicie.setdefault(rozober(polozka)[1], rozober(polozka)[2])
    return definicie


def obsah_studia(studium: dict, slovniky: dict | None = None) -> dict:
    """-> {"predmety": {kod: predmet}, "plan": {kod: predmet}, "volby": {nazov: volba},
           "plan_volby": {nazov: volba}, "texty": {textCZ: textEN}}

    `plan` a `plan_volby` su polozky s `nobase: true`: patria do planu, nie medzi povinne
    predmety (`SDIPR`, `VB035`, mrtve volby `minorsem` / `connect`). Vo vypise su s poznamkou
    a do kreditov idu len tie, ktorym ich dava `sem`. Polozka, ktora len pridava semester
    predmetu, co uz povinny je (`SZB` v bc_ucit), sa vypise ako jeho dalsi semester.
    """
    if slovniky is None:
        slovniky = nacitaj_slovniky()
    yaml_dict = studium["yaml"]
    bloky = list(studium["bloky"])
    if not any(preskakuje_base(yaml_dict, b) for b in bloky):
        bloky.insert(0, "base")

    obsah = {"predmety": {}, "plan": {}, "volby": {}, "plan_volby": {}, "texty": {}}
    definicie = _definicie_volieb(yaml_dict)
    for blok in bloky:
        for polozka in yaml_dict.get(blok) or []:
            if polozka == SKIPBASE:
                continue
            druh, nazov, udaje = rozober(polozka)
            if druh == "odkaz" and nazov in definicie:
                # odkaz priamo v bloku: volba definovana inde patri aj do tohto bloku (aj ked je tam `nobase`)
                druh, udaje = "volba", {k: v for k, v in definicie[nazov].items() if k != "nobase"}
            len_plan = bool(udaje.get("nobase"))  # polozka patri do planu, nie medzi povinne predmety
            if druh == "predmet":
                kam = obsah["plan"] if len_plan else obsah["predmety"]
                kam[nazov] = _polozka(nazov, udaje, slovniky, bloky, len_plan)
            elif druh == "text":
                obsah["texty"][udaje["textCZ"]] = udaje.get("textEN", "")
            elif druh == "volba":
                predmety, odkazy, texty = _polozky_volby(udaje.get("list"), slovniky, bloky)
                pocet, kredity = _poziadavka(udaje.get("type"))
                kam = obsah["plan_volby"] if len_plan else obsah["volby"]
                kam[nazov] = {"type": str(udaje.get("type") or ""), "sem": _plan(udaje, bloky)[0],
                              "nazov": udaje.get("refnCZ", nazov), "predmety": predmety,
                              "odkazy": odkazy, "texty": texty, "nobase": len_plan,
                              "pocet": pocet, "kredity": kredity, "poznamky": []}
    for kod, v_plane in list(obsah["plan"].items()):
        if kod in obsah["predmety"]:  # polozka len pridava semester predmetu, ktory uz povinny je
            povinny = obsah["predmety"][kod]
            obsah["predmety"][kod] = dict(povinny, sem=_spoj_semestre(povinny["sem"], v_plane["sem"]))
            del obsah["plan"][kod]
    return obsah


def _polozka_studia(obsah: dict, kod: str) -> dict:
    """Predmet studia podla kodu - povinny, alebo zo zoznamu niektorej volby."""
    if kod in obsah["predmety"]:
        return obsah["predmety"][kod]
    for volba in obsah["volby"].values():
        if kod in volba["predmety"]:
            return volba["predmety"][kod]
    return {"kod": kod, "za": None, "p": "", "sem": "", "nobase": False, "completion": "", "credits": None}


# --- riadky vypisu ---

def _riadok(druh: str, a, b, odlisne=()) -> dict:
    return {"druh": druh, "a": a, "b": b, "odlisne": set(odlisne)}


def _na_stranu(strana: str, hodnota) -> tuple:
    """Polozka, ktoru ma len jedno studium -> argumenty (a, b) riadku."""
    return (hodnota, None) if strana == "a" else (None, hodnota)


def _riadok_predmetu(a: dict | None, b: dict | None) -> dict:
    odlisne = {udaj for udaj in UDAJE_PREDMETU if a[udaj] != b[udaj]} if a and b else ()
    return _riadok("predmet", a, b, odlisne)


def _riadky_zoznamu(a: dict, b: dict) -> list[dict]:
    """Dva zoznamy predmetov {kod: predmet} -> riadky: najprv kody v oboch, potom len v 1., potom len v 2."""
    return ([_riadok_predmetu(a[kod], b[kod]) for kod in sorted(a) if kod in b]
            + [_riadok_predmetu(a[kod], None) for kod in sorted(a) if kod not in b]
            + [_riadok_predmetu(None, b[kod]) for kod in sorted(b) if kod not in a])


def _riadky_hodnot(druh: str, a: list, b: list) -> list[dict]:
    """Odkazy alebo texty zo zoznamu volby -> riadky; rovnake su spolocne, ostatne su len v jednom studiu."""
    return ([_riadok(druh, x, x) for x in a if x in b]
            + [_riadok(druh, x, None) for x in a if x not in b]
            + [_riadok(druh, None, x) for x in b if x not in a])


def _kredity_volby(volba: dict) -> tuple[int, list]:
    """Kolko kreditov volba vyzaduje -> (kredity, kody predmetov, ktorych kredity nepozname).

    `0:N` chce N kreditov. `M:0` chce M predmetov - pocita sa M najmensich zo zoznamu,
    teda najmenej, co sa volbou da ziskat; ked ich so znamymi kreditmi nie je ani M,
    chyba zvysok a volba povie, ktore predmety to su.
    """
    if volba["pocet"] <= 0:
        return volba["kredity"], []
    zname = sorted(p["credits"] for p in volba["predmety"].values() if p["credits"] is not None)
    nezname = [kod for kod, p in volba["predmety"].items() if p["credits"] is None]
    return sum(zname[:volba["pocet"]]), nezname if len(zname) < volba["pocet"] else []


def _hlavicka_volby(volba: dict | None) -> dict | None:
    if volba is None:
        return None
    kredity, nezname = _kredity_volby(volba)
    return {"nazov": volba["nazov"], "type": volba["type"], "sem": volba.get("sem", ""),
            "nobase": bool(volba.get("nobase")), "kredity": kredity, "nezname": nezname,
            "poznamky": list(volba.get("poznamky") or [])}


def _blok_volby(a: dict | None = None, b: dict | None = None) -> dict:
    """Volba ako oramovana sekcia vypisu: hlavicka s poziadavkou a riadky jej zoznamu."""
    riadky = _riadky_zoznamu((a or {}).get("predmety") or {}, (b or {}).get("predmety") or {})
    riadky += _riadky_hodnot("odkaz", (a or {}).get("odkazy") or [], (b or {}).get("odkazy") or [])
    riadky += _riadky_hodnot("text", (a or {}).get("texty") or [], (b or {}).get("texty") or [])
    odlisne = {udaj for udaj in ("nazov", "type", "sem") if a[udaj] != b[udaj]} if a and b else ()
    blok = _riadok("volba", _hlavicka_volby(a), _hlavicka_volby(b), odlisne)
    blok["riadky"] = riadky
    return blok


def _kredity_sekcie(riadky: list[dict], strana: str) -> tuple[int, list]:
    """Kredity jednej strany sekcie -> (sucet, kody, ktorych kredity do suctu nejdu)."""
    suma, nezname = 0, {}
    for riadok in riadky:
        polozka = riadok[strana]
        if polozka is None:
            continue
        if riadok["druh"] == "predmet":
            if polozka["nobase"] and polozka["credits"] is None:
                continue  # polozku len v plane plati volba, v ktorej je; sama kredity nedava
            suma += polozka["credits"] or 0
            if polozka["credits"] is None:
                nezname[polozka["kod"]] = None  # ten isty kod moze byt vo viacerych volbach
        elif riadok["druh"] == "volba":
            if polozka["nobase"]:
                continue  # volbu len v plane pozaduje to, co na nu odkazuje (`{choice: X}`)
            suma += polozka["kredity"]
            nezname.update(dict.fromkeys(polozka["nezname"]))
    return suma, list(nezname)


def _spoj_riadky(druh: str, a: dict | None, b: dict | None) -> dict:
    """Polozka 1. studia a polozka 2. studia (ine veci) do jedneho riadku vypisu."""
    riadok = _riadok(druh, (a or {}).get("a"), (b or {}).get("b"))
    if druh == "volba":  # zoznamy dvoch roznych volieb sa spoja rovnako
        riadok["riadky"] = _oddelene((a or {}).get("riadky") or [], (b or {}).get("riadky") or [])
    return riadok


def _oddelene(sam_a: list, sam_b: list) -> list[dict]:
    """Samostatne casti oboch studii do jednej sekcie - na riadku je polozka 1. studia aj 2.

    Paruje sa po druhoch, aby riadok nemal na jednej strane oramovanu volbu a na druhej
    jeden predmet; prebytok dlhsej strany ostane na riadkoch, kde je druha strana prazdna.
    """
    riadky = []
    for druh in ("predmet", "text", "odkaz", "volba"):
        v_a = [r for r in sam_a if r["druh"] == druh]
        v_b = [r for r in sam_b if r["druh"] == druh]
        riadky += [_spoj_riadky(druh, v_a[i] if i < len(v_a) else None, v_b[i] if i < len(v_b) else None)
                   for i in range(max(len(v_a), len(v_b)))]
    return riadky


def _vypis(a: dict, b: dict, spolocne: list, sam_a: list, sam_b: list) -> dict:
    oddelene = _oddelene(sam_a, sam_b)
    return {"hlavicka": (popis_studia(a), popis_studia(b)),
            "spolocne": spolocne, "oddelene": oddelene,
            "kredity_spolu": (_kredity_sekcie(spolocne, "a"), _kredity_sekcie(spolocne, "b")),
            "kredity_oddelene": (_kredity_sekcie(oddelene, "a"), _kredity_sekcie(oddelene, "b"))}


def _riadky_planu(oa: dict, ob: dict) -> tuple[list, list, list]:
    """Polozky len z planu (`nobase`) -> (spolocne, samostatne 1. studia, samostatne 2.).

    Medzi povinnymi predmetmi nie su, takze volby neznizuju ani o priechode nerozhoduju - iba
    sa vypisu: predmety podla kodu, volby podla kluca.
    """
    spolocne = [_riadok_predmetu(oa["plan"][kod], ob["plan"][kod])
                for kod in sorted(oa["plan"]) if kod in ob["plan"]]
    spolocne += [_blok_volby(oa["plan_volby"][kluc], ob["plan_volby"][kluc])
                 for kluc in oa["plan_volby"] if kluc in ob["plan_volby"]]
    samostatne = []
    for obsah, iny, strana in ((oa, ob, "a"), (ob, oa, "b")):
        riadky = [_riadok_predmetu(*_na_stranu(strana, obsah["plan"][kod]))
                  for kod in sorted(obsah["plan"]) if kod not in iny["plan"]]
        riadky += [_blok_volby(*_na_stranu(strana, volba))
                   for kluc, volba in obsah["plan_volby"].items() if kluc not in iny["plan_volby"]]
        samostatne.append(riadky)
    return spolocne, samostatne[0], samostatne[1]


def prehlad(studium: dict, slovniky: dict | None = None) -> dict:
    """Obsah jedneho studia ako vypis bez porovnania: povinne predmety, texty a volby na strane `a`.

    Je to to iste zobrazenie ako porovnanie, len s jednym stlpcom - sluzi ako prehlad studia.
    """
    if slovniky is None:
        slovniky = nacitaj_slovniky()
    obsah = obsah_studia(studium, slovniky)
    riadky = [_riadok_predmetu(obsah["predmety"][kod], None) for kod in sorted(obsah["predmety"])]
    riadky += [_riadok_predmetu(obsah["plan"][kod], None) for kod in sorted(obsah["plan"])]
    riadky += [_riadok("text", text, None) for text in obsah["texty"]]
    riadky += [_blok_volby(volba) for volba in obsah["volby"].values()]
    riadky += [_blok_volby(volba) for volba in obsah["plan_volby"].values()]
    return {"hlavicka": (popis_studia(studium),), "spolocne": riadky, "oddelene": [],
            "kredity_spolu": (_kredity_sekcie(riadky, "a"),), "kredity_oddelene": ()}


# --- spolocne a samostatne ---

def _uprav_volbu(volba: dict, spolocne: set) -> dict | None:
    """Odstrani z volby predmety, ktore su uz medzi spolocnymi povinnymi.

    -> zvysok volby so znizenou poziadavkou a poznamkou o nej, alebo None, ked uz nic netreba.
    """
    odstranene = {kod: p for kod, p in volba["predmety"].items() if kod in spolocne}
    if not odstranene:
        return volba
    zostava = {kod: p for kod, p in volba["predmety"].items() if kod not in spolocne}

    if volba["pocet"] > 0:
        treba = volba["pocet"] - len(odstranene)
        if treba <= 0:
            return None
        poznamky = [sprava("este treba {treba} z {pocet} predmetov", treba=treba, pocet=volba["pocet"])]
        return dict(volba, predmety=zostava, pocet=treba, poznamky=poznamky)

    odpocet = sum(p["credits"] for p in odstranene.values() if p["credits"])
    bez_udaja = [kod for kod, p in odstranene.items() if not p["credits"]]
    if volba["kredity"] - odpocet <= 0 and not bez_udaja:
        return None
    poznamky = [sprava("minus {odpocet} kreditov za odstranene predmety {predmety}", odpocet=odpocet,
                       predmety=", ".join(odstranene))]
    if bez_udaja:
        poznamky.append(sprava("kredity nie su v YAMLe ani v XML pri: {predmety}", predmety=", ".join(bez_udaja)))
    return dict(volba, predmety=zostava, kredity=max(volba["kredity"] - odpocet, 0), poznamky=poznamky)


def porovnaj(a: dict, b: dict, slovniky: dict | None = None) -> dict:
    """Spolocne je to, co maju obe studia: predmet, text a volba s rovnakym klucom.

    Volba, ktoru ma len jedno studium, pride o predmety, ktore su uz medzi spolocnymi
    povinnymi, a jej poziadavka sa o ne znizi (`_uprav_volbu`).
    """
    if slovniky is None:
        slovniky = nacitaj_slovniky()
    oa, ob = obsah_studia(a, slovniky), obsah_studia(b, slovniky)

    spolocne_kody = {kod for kod in oa["predmety"] if kod in ob["predmety"]}
    spolocne_texty = set(oa["texty"]) & set(ob["texty"])
    spolocne = [_riadok_predmetu(oa["predmety"][kod], ob["predmety"][kod]) for kod in sorted(spolocne_kody)]
    spolocne += [_riadok("text", text, text) for text in sorted(spolocne_texty)]
    spolocne += [_blok_volby(oa["volby"][kluc], ob["volby"][kluc]) for kluc in oa["volby"] if kluc in ob["volby"]]

    def samostatne(obsah: dict, iny: dict, strana: str) -> list:
        riadky = [_riadok_predmetu(*_na_stranu(strana, obsah["predmety"][kod]))
                  for kod in sorted(obsah["predmety"]) if kod not in spolocne_kody]
        riadky += [_riadok("text", *_na_stranu(strana, text))
                   for text in obsah["texty"] if text not in spolocne_texty]
        for kluc, volba in obsah["volby"].items():
            if kluc in iny["volby"]:
                continue
            zostava = _uprav_volbu(volba, spolocne_kody)
            if zostava is not None:
                riadky.append(_blok_volby(*_na_stranu(strana, zostava)))
        return riadky

    plan_spolocne, plan_a, plan_b = _riadky_planu(oa, ob)
    return _vypis(a, b, spolocne + plan_spolocne,
                  samostatne(oa, ob, "a") + plan_a, samostatne(ob, oa, "b") + plan_b)


# --- najpodobnejsi priechod ---

def _stav_studia(obsah: dict, volby: list) -> dict:
    """Co este treba splnit: povinne predmety a volby so zostavajucou poziadavkou."""
    stav = {"predmety": dict(obsah["predmety"]), "volby": {}}
    for kluc in volby:
        volba = obsah["volby"][kluc]
        stav["volby"][kluc] = dict(volba, predmety=dict(volba["predmety"]),
                                   povodne=(volba["pocet"], volba["kredity"]), poznamky=[])
    return stav


def _treba(volba: dict) -> int:
    return volba["pocet"] if volba["pocet"] > 0 else volba["kredity"]


def _otvorene(stav: dict, kod: str) -> list:
    """Kluce volieb, ktore `kod` obsahuju a este nie su splnene; najprv tie s najmensim vyberom."""
    return sorted((k for k, v in stav["volby"].items() if kod in v["predmety"] and _treba(v) > 0),
                  key=lambda k: len(stav["volby"][k]["predmety"]))


def _zober(stav: dict, kod: str):
    """Zapocita predmet do studia -> za co sa zapocital (`None` = povinny)."""
    if kod in stav["predmety"]:
        del stav["predmety"][kod]
        za = None
    else:
        volba = stav["volby"][_otvorene(stav, kod)[0]]
        za = sprava("volba {nazov}", nazov=volba["nazov"])
        if volba["pocet"] > 0:
            volba["pocet"] -= 1
        else:
            kredity = volba["predmety"][kod]["credits"]
            if kredity:
                volba["kredity"] -= kredity
            else:
                volba["poznamky"].append(sprava("kredity nie su v YAMLe ani v XML pri: {predmety}", predmety=kod))
                volba["predmety"].pop(kod)  # bez kreditov by sa zastupny kod bral donekonecna
    if "*" not in kod:  # konkretny predmet sa neda zapisat dvakrat, zastupny kod (`*:CORE*`) ano
        for volba in stav["volby"].values():
            volba["predmety"].pop(kod, None)
    return za


def najpodobnejsi_priechod(a: dict, b: dict, slovniky: dict | None = None) -> dict:
    """Porovna dve studia tak, aby mali co najviac spolocnych predmetov.

    Predmet, ktory je v oboch studiach povinny alebo vo volbe, ktora este nie je
    splnena, sa vyberie medzi spolocne a vo volbach sa zapocita (pocet predmetov
    alebo jeho kredity). Splnena volba zo samostatnej casti zmizne, nesplnena sa
    vypise bez spolocnych predmetov a so zostavajucou poziadavkou.
    Poradie: povinny v oboch, povinny v jednom a vo volbe v druhom, vo volbe v oboch.
    Rovnake volby (typ aj zoznam, kluc moze byt iny) su spolocne cele.
    """
    if slovniky is None:
        slovniky = nacitaj_slovniky()
    oa, ob = obsah_studia(a, slovniky), obsah_studia(b, slovniky)

    def podpis(v):
        return v["type"], frozenset(v["predmety"]), tuple(sorted(v["odkazy"]))

    spolocne_volby, volne_b = [], dict(ob["volby"])
    for kluc, volba in oa["volby"].items():
        rovnaka = next((k for k, v in volne_b.items() if podpis(v) == podpis(volba)), None)
        if rovnaka is not None:
            spolocne_volby.append((kluc, rovnaka))
            del volne_b[rovnaka]
    sa = _stav_studia(oa, [k for k in oa["volby"] if k not in {x for x, _ in spolocne_volby}])
    sb = _stav_studia(ob, list(volne_b))

    def kandidati():
        kody = list(oa["predmety"]) + [k for v in oa["volby"].values() for k in v["predmety"]]
        return list(dict.fromkeys(kody))

    def povinny(stav, kod):
        return kod in stav["predmety"]

    def vo_volbe(stav, kod):
        return bool(_otvorene(stav, kod))

    def vyber(stav, kod):
        # mensi vyber vo volbe = menej inych moznosti, ako ju splnit
        return 0 if povinny(stav, kod) else len(stav["volby"][_otvorene(stav, kod)[0]]["predmety"])

    vybrane = {}  # kod -> (za co sa zapocital v 1. studiu, za co v 2.)
    for je_a, je_b in ((povinny, povinny), (povinny, vo_volbe), (vo_volbe, povinny), (vo_volbe, vo_volbe)):
        while True:
            mozne = [k for k in kandidati() if je_a(sa, k) and je_b(sb, k)]
            if not mozne:
                break
            kod = min(mozne, key=lambda k: vyber(sa, k) + vyber(sb, k))
            vybrane[kod] = (_zober(sa, kod), _zober(sb, kod))

    spolocne_texty = set(oa["texty"]) & set(ob["texty"])
    spolocne = [_riadok_predmetu(dict(_polozka_studia(oa, kod), za=vybrane[kod][0]),
                                 dict(_polozka_studia(ob, kod), za=vybrane[kod][1]))
                for kod in sorted(vybrane)]
    spolocne += [_riadok("text", text, text) for text in sorted(spolocne_texty)]
    spolocne += [_blok_volby(oa["volby"][ka], ob["volby"][kb]) for ka, kb in spolocne_volby]

    def samostatne(obsah: dict, stav: dict, strana: str) -> list:
        riadky = [_riadok_predmetu(*_na_stranu(strana, predmet)) for _, predmet in sorted(stav["predmety"].items())]
        riadky += [_riadok("text", *_na_stranu(strana, text))
                   for text in obsah["texty"] if text not in spolocne_texty]
        for volba in stav["volby"].values():
            if _treba(volba) <= 0 and volba["povodne"] != (0, 0):
                continue
            pocet, kredity = volba["povodne"]
            if (volba["pocet"], volba["kredity"]) != volba["povodne"]:
                volba["poznamky"].insert(0, sprava("este treba {treba} z {pocet} predmetov", treba=volba["pocet"],
                                                   pocet=pocet) if pocet > 0 else
                                         sprava("este treba {treba} z {pocet} kreditov", treba=volba["kredity"],
                                                pocet=kredity))
            riadky.append(_blok_volby(*_na_stranu(strana, volba)))
        return riadky

    plan_spolocne, plan_a, plan_b = _riadky_planu(oa, ob)
    return _vypis(a, b, spolocne + plan_spolocne,
                  samostatne(oa, sa, "a") + plan_a, samostatne(ob, sb, "b") + plan_b)
