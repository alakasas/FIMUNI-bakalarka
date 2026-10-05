"""CORE predmety — udaje, ktore su len pre kontrolne sablony.

V YAMLe (a v JSON katalogu) je cela ponuka CORE predmetov zapisana jednym
zastupnym kodom `*:CORE*`. Sablony v ISe ju ale vymenuvaju predmet po predmete
aj s fakultou, takze ten zoznam zije tu — do YAMLu by to bolo 184 riadkov navyse
v kazdom programe, ktory CORE ponuka.

Zdroj: csv/KS26.csv, uzol 'Společenskovědní a přírodovědní rozhled - CORE předměty'. Kazdy CORE riadok ma v referencii vyplnene len
KOD_PREDMETU, FAKULTA_PREDMETU a MIN_POCET=1, ostatne stlpce su prazdne.
V ASB26/ASN26 taky uzol nie je vobec, preto sa `*:CORE*` rozbaluje iba
v kontrolnych sablonach.
"""
from typing import *

ZASTUPNY_KOD = "*:CORE*"

# Nazov uzla v sablonach. JSON katalog ma kratsi (`refnCZ` v YAMLe), preto sa
# rozdiel riesi tu a nie prepisom `refnCZ`.
NAZOV_SEKCIE = 'Společenskovědní a přírodovědní rozhled - CORE předměty'

# kod predmetu -> FAKULTA_PREDMETU
# CORE019 ma v B-BIO fakultu 1431, v oboch B-INF 1490; pouzita je castejsia.
FAKULTY: Dict[str, str] = {
    "CORE001": "1431",
    "CORE003": "1431",
    "CORE004": "1431",
    "CORE005": "1421",
    "CORE006": "1421",
    "CORE007": "1421",
    "CORE008": "1421",
    "CORE009": "1441",
    "CORE010": "1441",
    "CORE011": "1456",
    "CORE012": "1433",
    "CORE013": "1433",
    "CORE014": "1423",
    "CORE015": "1431",
    "CORE016": "1411",
    "CORE017": "1422",
    "CORE018": "1416",
    "CORE019": "1490",
    "CORE020": "1490",
    "CORE021": "1431",
    "CORE022": "1431",
    "CORE023": "1421",
    "CORE024": "1433",
    "CORE025": "1422",
    "CORE026": "1423",
    "CORE027": "1431",
    "CORE028": "1421",
    "CORE029": "1431",
    "CORE030": "1423",
    "CORE031": "1421",
    "CORE032": "1431",
    "CORE033": "1422",
    "CORE034": "1421",
    "CORE035": "1423",
    "CORE036": "1431",
    "CORE037": "1451",
    "CORE038": "1422",
    "CORE039": "1441",
    "CORE040": "1490",
    "CORE041": "1431",
    "CORE042": "1490",
    "CORE043": "1421",
    "CORE044": "1421",
    "CORE045": "1456",
    "CORE046": "1456",
    "CORE047": "1456",
    "CORE048": "1416",
    "CORE049": "1416",
    "CORE050": "1421",
    "CORE051": "1421",
    "CORE052": "1421",
    "CORE053": "1421",
    "CORE054": "1421",
    "CORE055": "1421",
    "CORE056": "1421",
    "CORE057": "1433",
    "CORE058": "1451",
    "CORE059": "1451",
    "CORE060": "1451",
    "CORE061": "1423",
    "CORE062": "1423",
    "CORE063": "1423",
    "CORE064": "1423",
    "CORE065": "1423",
    "CORE066": "1411",
    "CORE067": "1433",
    "CORE068": "1441",
    "CORE069": "1441",
    "CORE070": "1441",
    "CORE071": "1441",
    "CORE072": "1441",
    "CORE073": "1422",
    "CORE074": "1431",
    "CORE075": "1431",
    "CORE076": "1431",
    "CORE077": "1456",
    "CORE078": "1421",
    "CORE079": "1421",
    "CORE080": "1431",
    "CORE081": "1456",
    "CORE082": "1456",
    "CORE083": "1421",
    "CORE084": "1421",
    "CORE085": "1421",
    "CORE086": "1421",
    "CORE087": "1421",
    "CORE089": "1421",
    "CORE090": "1421",
    "CORE091": "1423",
    "CORE092": "1421",
    "CORE093": "1421",
    "CORE094": "1421",
    "CORE095": "1421",
    "CORE096": "1421",
    "CORE097": "1421",
    "CORE098": "1421",
    "CORE099": "1421",
    "CORE100": "1421",
    "CORE101": "1421",
    "CORE102": "1421",
    "CORE103": "1423",
    "CORE104": "1423",
    "CORE105": "1423",
    "CORE107": "1411",
    "CORE108": "1411",
    "CORE109": "1411",
    "CORE110": "1441",
    "CORE111": "1422",
    "CORE112": "1422",
    "CORE113": "1422",
    "CORE114": "1431",
    "CORE115": "1431",
    "CORE116": "1431",
    "CORE117": "1431",
    "CORE118": "1431",
    "CORE119": "1431",
    "CORE120": "1431",
    "CORE121": "1431",
    "CORE122": "1431",
    "CORE123": "1431",
    "CORE124": "1431",
    "CORE125": "1431",
    "CORE126": "1490",
    "CORE128": "1490",
    "CORE129": "1456",
    "CORE130": "1456",
    "CORE131": "1456",
    "CORE132": "1456",
    "CORE133": "1456",
    "CORE134": "1456",
    "CORE135": "1421",
    "CORE136": "1421",
    "CORE137": "1421",
    "CORE138": "1421",
    "CORE139": "1421",
    "CORE140": "1421",
    "CORE141": "1421",
    "CORE142": "1421",
    "CORE143": "1421",
    "CORE144": "1421",
    "CORE145": "1421",
    "CORE146": "1433",
    "CORE147": "1433",
    "CORE148": "1433",
    "CORE149": "1451",
    "CORE150": "1451",
    "CORE151": "1423",
    "CORE153": "1423",
    "CORE154": "1423",
    "CORE155": "1423",
    "CORE156": "1423",
    "CORE157": "1423",
    "CORE158": "1423",
    "CORE159": "1423",
    "CORE160": "1423",
    "CORE161": "1423",
    "CORE162": "1423",
    "CORE163": "1423",
    "CORE166": "1411",
    "CORE167": "1411",
    "CORE168": "1411",
    "CORE169": "1411",
    "CORE170": "1411",
    "CORE171": "1441",
    "CORE172": "1441",
    "CORE173": "1441",
    "CORE174": "1441",
    "CORE175": "1441",
    "CORE178": "1441",
    "CORE179": "1422",
    "CORE180": "1422",
    "CORE181": "1422",
    "CORE182": "1422",
    "CORE183": "1431",
    "CORE184": "1431",
    "CORE185": "1431",
    "CORE186": "1431",
    "CORE187": "1431",
    "CORE188": "1431",
    "CORE189": "1431",
    "CORE190": "1431",
    "CORE191": "1431",
    "CORE192": "1411",
    "CORE193": "1421",
}

# Referencia nema v kazdej sablone cely zoznam.
VYNECHANE: Dict[str, Set[str]] = {
    "B-BIO Bioinformatika - 2026/2027": {"CORE157", "CORE186", "CORE193"},
    "B-INF Informatika: studijní varianta Major - 2026/2027": {"CORE157", "CORE186"},
}


# Sablony, ktore CORE uzol nemaju vobec — volba sa im negeneruje.
BEZ_CORE: Set[str] = {
    "B-INF Informatika: studijní varianta Minor - 2026/2027",
}


def obsahuje_core(zoznam) -> bool:
    """Ma volba v zozname zastupny CORE kod?"""
    return any(
        (polozka if isinstance(polozka, str) else polozka.get("code")) == ZASTUPNY_KOD
        for polozka in zoznam or []
    )


def rozbal_core(zoznam, nazov_sablony: str) -> List:
    """Zoznam predmetov volby so zastupnym CORE kodom rozbalenym na predmety.

    Predmety nesu fakultu v kluci `fakulta` — prefix v kode by nestacil,
    CORE predmety su z 11 fakult a `codes_of_facults` pozna 6.
    """
    if not obsahuje_core(zoznam):
        return list(zoznam or [])
    if nazov_sablony in BEZ_CORE:
        return []
    vynechane = VYNECHANE.get(nazov_sablony, set())
    vysledok = []
    for polozka in zoznam:
        kod = polozka if isinstance(polozka, str) else polozka.get("code")
        if kod != ZASTUPNY_KOD:
            vysledok.append(polozka)
            continue
        vysledok.extend(
            {"code": core, "fakulta": fakulta}
            for core, fakulta in FAKULTY.items()
            if core not in vynechane
        )
    return vysledok
