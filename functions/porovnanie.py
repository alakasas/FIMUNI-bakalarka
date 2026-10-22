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


def obsah_studia(studium: dict) -> dict:
    """-> {"predmety": {kod: kredity}, "volby": {nazov: volba}, "texty": {textCZ: textEN}}

    Neberu sa polozky s `nobase: true` - tie nie su medzi povinnymi predmetmi.
    """
    yaml_dict = studium["yaml"]
    bloky = list(studium["bloky"])
    if not any(preskakuje_base(yaml_dict, b) for b in bloky):
        bloky.insert(0, "base")

    obsah = {"predmety": {}, "volby": {}, "texty": {}}
    for blok in bloky:
        for polozka in yaml_dict.get(blok) or []:
            if polozka == SKIPBASE:
                continue
            druh, nazov, udaje = rozober(polozka)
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
