codes_of_facults = {
    "FSS":"1423", 
    "PrF":"1422",
    "PřF":"1431",
    "FI":"1433",
    "FF":"1421",
    "ESF":"1456"
}

def rozloz_kod(polozka, faculty_code):
    """Kod predmetu a kod jeho fakulty pre CSV.

    V CSV sa prefix fakulty neuvadza — `PrF:M8170` sa zapise ako `M8170`
    so stlpcom FAKULTA_PREDMETU = 1431. Bez prefixu plati fakulta programu.
    Zastupne kody (`*:CORE*`, `FSpS:p9*`) ostavaju ako su, referencia ich nema.
    Kluc `fakulta` na polozke ma prednost — tak nesu fakultu CORE predmety
    (pozri cores.py), ktore su z fakult bez prefixu v `codes_of_facults`.
    """
    kod = polozka if isinstance(polozka, str) else polozka["code"]
    if isinstance(polozka, dict) and polozka.get("fakulta"):
        return kod, polozka["fakulta"]
    if ":" in kod:
        prefix, zvysok = kod.split(":", 1)
        if prefix in codes_of_facults:
            return zvysok, codes_of_facults[prefix]
    return kod, faculty_code


def je_zastupny(polozka) -> bool:
    """Je to zastupny kod (`FSpS:p9*`), ktory referencia nema?

    Referencne CSV neobsahuje ani jeden kod s `*`. CORE predmety sa rozbaluju
    (cores.py), tela telesnej vychovy `FSpS:p9*` protajsok nema vobec —
    v KS26.csv nie je ani uzol 'Tělesná výchova'.
    """
    kod = polozka if isinstance(polozka, str) else (polozka or {}).get("code", "")
    return "*" in (kod or "")
