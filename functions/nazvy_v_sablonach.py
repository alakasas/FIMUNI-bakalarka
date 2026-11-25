"""Nazvy uzlov, v ktorych sa obidve referencie nezhoduju.

JSON katalog a CSV sablony pisu ten isty blok inak. YAML drzi podobu pre
katalog (`refnCZ`) — opravit ju priamo by rozbilo katalogy, takze preklad
do podoby, ktoru chcu sablony, zije tu.
"""
from typing import *
from .cores import NAZOV_SEKCIE

NAZVY: Dict[str, str] = {
    # KS26 7x a ASN26 4x maju male 's'; support_jsons/ maju velke
    "Volba Semináře": "Volba semináře",
    # KS26 aj ASN26 maju male 'p'; support_jsons/ maju velke
    "Rozšířené Programování": "Rozšířené programování",
    # support_jsons/ ma v nazve koncovu medzeru, obidve CSV referencie nie
    "Automatické odvozování a verifikace ": "Automatické odvozování a verifikace",
    # ASB26 aj ASN26 maju velke 'P'; support_jsons/ male
    "předměty FI s prefixem I nebo P": "Předměty FI s prefixem I nebo P",
    # sablony maju sufix " - CORE předměty", JSON katalog nie
    "Společenskovědní a přírodovědní rozhled": NAZOV_SEKCIE,
}

# Nazvy, v ktorych sa kontrolna sablona drzi JSON katalogu a lisi sa
# len akreditacna — preto nemozu byt v NAZVY.
NAZVY_AKREDITACE: Dict[str, str] = {
    "Teorie Informatiky": "Teorie informatiky",
    "Projekty a Laboratoř": "Projekty a laboratoř",
    "Game Development": "Game development",
}

# Anglicke nazvy uzlov. JSON katalog ich pise s velkymi zaciatocnymi pismenami
# vsetkych slov, akreditacna sablona vetnou velkostou; `Programing`
# a `Quality assuarance` su naopak preklepy v katalogu, ktore sablona nema.
# Kontrolna sablona NAZEV_ANGLICKY nevyplna vobec, preto je to len pre
# akreditacnu. Mapa je zamerne vymenovana a nie pravidlo — strojove zmensovanie
# by pokazilo nazvy, ktore velke pismena drzia aj v sablone
# (`Automated Reasoning and Verification`, `Graphic Design I`,
# `Theory of Informatics`).
NAZVY_EN_AKREDITACE: Dict[str, str] = {
    "Advanced Theoretical Courses": "Advanced theoretical courses",
    "Advanced Types": "Advanced types",
    "Choice of Seminar": "Choice of seminar",
    "Computational Infrastructures": "Computational infrastructures",
    "Data Algorithms": "Data algorithms",
    "Data Analysis": "Data analysis",
    "Data Storage": "Data storage",
    "Design and Analysis": "Design and analysis",
    "Digital Services and Analytics": "Digital services and analytics",
    "Digital Systems": "Digital systems",
    "Extended Programing": "Extended programming",
    "Focus Area": "Focus area",
    "Game Development": "Game development",
    "Hardware Systems": "Hardware systems",
    "High-Level Programming": "High-level programming",
    "Innovation thinking": "Inovation thinking",
    "Low-Level System Development": "Low-level system development",
    "Management of Development": "Management of development",
    "Professional Skills": "Professional skills",
    "Programing": "Programming",
    "Projects and Laboratory": "Projects and laboratory",
    "Quality assuarance": "Quality assurance",
    "Secure Code": "Secure code",
    "Secure Infrastructure": "Secure infrastructure",
    "Seminar or Project": "Seminar or project",
}


def nazov_v_sablone(refn: str, akreditacna: bool = False) -> str:
    if akreditacna and refn in NAZVY_AKREDITACE:
        return NAZVY_AKREDITACE[refn]
    return NAZVY.get(refn, refn)


def nazov_en_v_akreditaci(refn_en: str) -> str:
    return NAZVY_EN_AKREDITACE.get(refn_en, refn_en)
