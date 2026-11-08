from pathlib import Path
import yaml

from .yaml_to_json import rozober, preskakuje_base, SKIPBASE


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
            yaml_dict = yaml.safe_load(file)
        spec = yaml_dict.get("spec") or {}

        def nazov(kluc):
            return (spec.get(kluc) or {}).get("nameCZ") or yaml_dict["nameCZ"]

        for kluc in _kluce_specializacii(yaml_dict):
            studia.append({"program": yaml_dict["nameCZ"], "zameranie": nazov(kluc),
                           "subor": subor.name, "bloky": [kluc], "yaml": yaml_dict})
            for fok in (spec.get(kluc) or {}).get("focs") or []:
                studia.append({"program": yaml_dict["nameCZ"],
                               "zameranie": f"{nazov(kluc)} / {nazov(fok)}",
                               "subor": subor.name, "bloky": [kluc, fok], "yaml": yaml_dict})
    return studia


def popis_studia(studium: dict) -> str:
    return f"{studium['program']} - {studium['zameranie']} ({studium['subor']})"


def _polozky_volby(zoznam):
    """Zoznam voľby -> ({kod: kredity alebo None}, [odkazy na ine volby])."""
    predmety, odkazy = {}, []
    for v_zozname in zoznam or []:
        druh, nazov, udaje = rozober(v_zozname)
        if druh == "odkaz":
            odkazy.append(nazov)
        else:
            predmety[nazov] = udaje.get("credits")
    return predmety, odkazy


def _definicie_volieb(yaml_dict: dict) -> dict:
    """{nazov: udaje} volieb definovanych priamo v blokoch programu (ciel odkazu `{choice: X}` v bloku)."""
    definicie = {}
    for blok in ["base"] + list(yaml_dict.get("spec") or {}):
        for polozka in yaml_dict.get(blok) or []:
            if polozka != SKIPBASE and rozober(polozka)[0] == "volba":
                definicie.setdefault(rozober(polozka)[1], rozober(polozka)[2])
    return definicie


def obsah_studia(studium: dict) -> dict:
    """-> {"predmety": {kod: kredity}, "volby": {nazov: volba}, "texty": {textCZ: textEN}}

    Neberu sa polozky s `nobase: true` - tie nie su medzi povinnymi predmetmi.
    """
    yaml_dict = studium["yaml"]
    bloky = list(studium["bloky"])
    if not any(preskakuje_base(yaml_dict, b) for b in bloky):
        bloky.insert(0, "base")

    obsah = {"predmety": {}, "volby": {}, "texty": {}}
    definicie = _definicie_volieb(yaml_dict)
    for blok in bloky:
        for polozka in yaml_dict.get(blok) or []:
            if polozka == SKIPBASE:
                continue
            druh, nazov, udaje = rozober(polozka)
            if druh == "odkaz" and nazov in definicie:
                # odkaz priamo v bloku: volba definovana inde patri aj do tohto bloku (aj ked je tam `nobase`)
                druh, udaje = "volba", {k: v for k, v in definicie[nazov].items() if k != "nobase"}
            if udaje.get("nobase"):
                continue
            if druh == "predmet":
                obsah["predmety"][nazov] = udaje.get("credits")
            elif druh == "text":
                obsah["texty"][udaje["textCZ"]] = udaje.get("textEN", "")
            elif druh == "volba":
                predmety, odkazy = _polozky_volby(udaje.get("list"))
                obsah["volby"][nazov] = {"type": udaje.get("type", ""),
                                         "nazov": udaje.get("refnCZ", nazov),
                                         "predmety": predmety, "odkazy": odkazy}
    return obsah


def _uprav_volbu(volba: dict, spolocne: set):
    """Odstrani zo volby predmety, ktore su uz spolocne.

    -> (zvysok volby alebo None ked uz nic netreba, popis pozadovanej zmeny)
    """
    odstranene = {k: c for k, c in volba["predmety"].items() if k in spolocne}
    zostava = {k: c for k, c in volba["predmety"].items() if k not in spolocne}
    pocet, kredity = (volba["type"].split(":") + ["0"])[:2] if volba["type"] else ("0", "0")
    pocet, kredity = int(pocet or 0), int(kredity or 0)

    if not odstranene:
        return volba, ""

    if pocet > 0:
        treba = pocet - len(odstranene)
        if treba <= 0:
            return None, ""
        poznamka = f"este treba {treba} z {pocet} predmetov"
    else:
        odpocet = sum(c for c in odstranene.values() if c)
        bez_udaja = [k for k, c in odstranene.items() if not c]
        if kredity - odpocet <= 0 and not bez_udaja:
            return None, ""
        poznamka = f"minus {odpocet} kreditov za odstranene predmety {', '.join(odstranene)}"
        if bez_udaja:
            poznamka += f" (kredity nie su v YAMLe pri: {', '.join(bez_udaja)})"
    nova = dict(volba, predmety=zostava)
    return nova, poznamka


def porovnaj(a: dict, b: dict) -> list[str]:
    """Porovna dve studia a vrati riadky vypisu."""
    oa, ob = obsah_studia(a), obsah_studia(b)

    spolocne_predmety = set(oa["predmety"]) & set(ob["predmety"])
    spolocne_texty = set(oa["texty"]) & set(ob["texty"])
    # volba s rovnakym klucom, typom a zoznamom je spolocna
    spolocne_volby = [k for k, v in oa["volby"].items()
                      if k in ob["volby"] and ob["volby"][k]["type"] == v["type"]
                      and set(ob["volby"][k]["predmety"]) == set(v["predmety"])
                      and sorted(ob["volby"][k]["odkazy"]) == sorted(v["odkazy"])]

    def samostatne(o, nazov):
        riadky = []
        predmety = [k for k in o["predmety"] if k not in spolocne_predmety]
        if predmety:
            riadky.append("  predmety: " + ", ".join(predmety))
        riadky += [f"  [text] {t}" for t in o["texty"] if t not in spolocne_texty]
        for kluc, volba in o["volby"].items():
            if kluc in spolocne_volby:
                continue
            nova, poznamka = _uprav_volbu(volba, spolocne_predmety)
            if nova is None:
                continue
            zoznam = list(nova["predmety"]) + [f"volba {x}" for x in nova["odkazy"]]
            riadky.append(f"  volba {nova['nazov']} [{kluc}, {nova['type']}]: {', '.join(zoznam)}")
            if poznamka:
                riadky.append(f"    -> {poznamka}")
        return [f"Samostatne v {nazov}:"] + (riadky or ["  (nic)"])

    spolocne = []
    if spolocne_predmety:
        spolocne.append("  predmety: " + ", ".join(sorted(spolocne_predmety)))
    spolocne += [f"  [text] {t}" for t in sorted(spolocne_texty)]
    for kluc in spolocne_volby:
        v = oa["volby"][kluc]
        spolocne.append(f"  volba {v['nazov']} [{kluc}, {v['type']}]: "
                        f"{', '.join(list(v['predmety']) + [f'volba {x}' for x in v['odkazy']])}")

    return (["Spolocne:"] + (spolocne or ["  (nic)"]) + [""]
            + samostatne(oa, popis_studia(a)) + [""] + samostatne(ob, popis_studia(b)))


# --- najpodobnejsi priechod ---

def _kredity_z_xml(kod: str, slovniky: dict):
    prefix, _, cislo = kod.rpartition(":")
    kr = (slovniky.get((prefix or "fi").lower()) or {}).get(cislo, {}).get("kr")
    return int(kr) if str(kr or "").isdigit() else None


def _stav_studia(obsah: dict, volby: list) -> dict:
    """Co este treba splnit: povinne predmety a volby so zostavajucou poziadavkou."""
    stav = {"predmety": dict(obsah["predmety"]), "volby": {}}
    for kluc in volby:
        volba = obsah["volby"][kluc]
        pocet, kredity = ((volba["type"] or "0:0").split(":") + ["0"])[:2]
        pocet, kredity = int(pocet or 0), int(kredity or 0)
        stav["volby"][kluc] = dict(volba, predmety=dict(volba["predmety"]), pocet=pocet,
                                   kredity=kredity, povodne=(pocet, kredity), poznamky=[])
    return stav


def _treba(volba: dict) -> int:
    return volba["pocet"] if volba["pocet"] > 0 else volba["kredity"]


def _otvorene(stav: dict, kod: str) -> list:
    """Kluce volieb, ktore `kod` obsahuju a este nie su splnene; najprv tie s najmensim vyberom."""
    return sorted((k for k, v in stav["volby"].items() if kod in v["predmety"] and _treba(v) > 0),
                  key=lambda k: len(stav["volby"][k]["predmety"]))


def _zober(stav: dict, kod: str, slovniky: dict) -> str:
    """Zapocita predmet do studia -> popis, za co sa zapocital."""
    if kod in stav["predmety"]:
        del stav["predmety"][kod]
        popis = "povinny"
    else:
        volba = stav["volby"][_otvorene(stav, kod)[0]]
        popis = f"volba {volba['nazov']}"
        if volba["pocet"] > 0:
            volba["pocet"] -= 1
        else:
            kredity = volba["predmety"][kod] or _kredity_z_xml(kod, slovniky)
            if kredity:
                volba["kredity"] -= kredity
            else:
                volba["poznamky"].append(f"kredity za {kod} nie su v YAMLe ani v XML")
                volba["predmety"].pop(kod)  # bez kreditov by sa zastupny kod bral donekonecna
    if "*" not in kod:  # konkretny predmet sa neda zapisat dvakrat, zastupny kod (`*:CORE*`) ano
        for volba in stav["volby"].values():
            volba["predmety"].pop(kod, None)
    return popis


def najpodobnejsi_priechod(a: dict, b: dict, slovniky: dict | None = None) -> list[str]:
    """Porovna dve studia tak, aby mali co najviac spolocnych predmetov.

    Predmet, ktory je v oboch studiach povinny alebo vo volbe, ktora este nie je
    splnena, sa vyberie do spolocneho priechodu a vo volbach sa zapocita (pocet
    predmetov alebo jeho kredity). Splnena volba z individualneho priechodu zmizne,
    nesplnena sa vypise bez spolocnych predmetov a so zostavajucou poziadavkou.
    Poradie: povinny v oboch, povinny v jednom a vo volbe v druhom, vo volbe v oboch.
    Rovnake volby (typ aj zoznam, kluc moze byt iny) su spolocne cele.
    """
    if slovniky is None:
        try:
            from .kontroly import nacitaj_xml
            slovniky = nacitaj_xml()
        except Exception:
            slovniky = {}
    oa, ob = obsah_studia(a), obsah_studia(b)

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

    vybrane = []  # (kod, popis v 1, popis v 2)
    for je_a, je_b in ((povinny, povinny), (povinny, vo_volbe), (vo_volbe, povinny), (vo_volbe, vo_volbe)):
        while True:
            mozne = [k for k in kandidati() if je_a(sa, k) and je_b(sb, k)]
            if not mozne:
                break
            kod = min(mozne, key=lambda k: vyber(sa, k) + vyber(sb, k))
            vybrane.append((kod, _zober(sa, kod, slovniky), _zober(sb, kod, slovniky)))

    spolocne_texty = set(oa["texty"]) & set(ob["texty"])
    spolocne = []
    povinne_oboje = [k for k, x, y in vybrane if x == y == "povinny"]
    if povinne_oboje:
        spolocne.append("  predmety: " + ", ".join(sorted(povinne_oboje)))
    for kod, x, y in vybrane:
        if not x == y == "povinny":
            spolocne.append(f"  {kod} (1: {x}, 2: {y})")
    spolocne += [f"  [text] {t}" for t in sorted(spolocne_texty)]
    for ka, kb in spolocne_volby:
        v = oa["volby"][ka]
        kluce = ka if ka == kb else f"{ka} / {kb}"
        spolocne.append(f"  volba {v['nazov']} [{kluce}, {v['type']}]: "
                        f"{', '.join(list(v['predmety']) + [f'volba {x}' for x in v['odkazy']])}")

    def samostatne(o, stav, nazov):
        riadky = []
        if stav["predmety"]:
            riadky.append("  predmety: " + ", ".join(stav["predmety"]))
        riadky += [f"  [text] {t}" for t in o["texty"] if t not in spolocne_texty]
        for kluc, volba in stav["volby"].items():
            if _treba(volba) <= 0 and volba["povodne"] != (0, 0):
                continue
            zoznam = list(volba["predmety"]) + [f"volba {x}" for x in volba["odkazy"]]
            riadky.append(f"  volba {volba['nazov']} [{kluc}, {volba['type']}]: {', '.join(zoznam)}")
            pocet, kredity = volba["povodne"]
            if (volba["pocet"], volba["kredity"]) != volba["povodne"]:
                riadky.append(f"    -> este treba {volba['pocet']} z {pocet} predmetov" if pocet > 0
                              else f"    -> este treba {volba['kredity']} z {kredity} kreditov")
            riadky += [f"    -> {p}" for p in volba["poznamky"]]
        return [f"Samostatne v {nazov}:"] + (riadky or ["  (nic)"])

    return (["Spolocne:"] + (spolocne or ["  (nic)"]) + [""]
            + samostatne(oa, sa, popis_studia(a)) + [""] + samostatne(ob, sb, popis_studia(b)))
