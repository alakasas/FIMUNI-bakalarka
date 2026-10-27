"""Overenie generatora YAML -> JSON nezavislou implementaciou pravidiel z CLAUDE.md.

    python tests/test_yaml_to_json.py        # vsetky YAMLy v yamls/ + nahodne upravene

`ocakavany_katalog()` je napisany nanovo podla popisu formatu (nie skopirovany
z `functions/yaml_to_json.py`), aby sa chyba generatora neschovala tym, ze ju
test zopakuje. Katalogy sa porovnavaju presne - vratane poradia v zoznamoch.
"""
import json
import sys
import tempfile
from pathlib import Path

import yaml

ZAKLAD = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ZAKLAD))
from functions.yaml_to_json import yaml_to_json  # noqa: E402

HLAVICKA = ["nameCZ", "nameEN", "trace_status", "type", "garantuco", "garant",
            "lang", "descCZ", "gradCZ", "descEN", "gradEN", "reqs"]
POPIS_SPEC = ["nameCZ", "nameEN", "descCZ", "recoCZ", "descEN", "recoEN", "focs"]
KLUCE_VOLBY = ["type", "credits", "list", "refnCZ", "refnEN", "add_to_kontrolni_sablona"]
ZNAKY_VOLBY = {"list", "type", "refnCZ", "refnEN", "add_to_kontrolni_sablona"}


def _druh(polozka):
    """-> (druh, nazov, udaje) podla CLAUDE.md, sekcia Polozky v zoznamoch."""
    if isinstance(polozka, str):
        return ("skipbase", None, {}) if polozka == "SKIPBASE" else ("predmet", polozka, {})
    if not isinstance(polozka, dict):
        return "predmet", polozka, {}
    if "textCZ" in polozka:
        return "text", None, polozka
    if set(polozka) == {"choice"}:
        return "odkaz", polozka["choice"], {}
    (nazov, udaje), = polozka.items()
    udaje = udaje if isinstance(udaje, dict) else {}
    return ("volba" if ZNAKY_VOLBY & set(udaje) else "predmet"), nazov, udaje


def _predmet(kod, udaje):
    json_predmet = {"code": kod}
    for kluc in ("completion", "nazevCZ", "nazevEN", "credits"):
        if kluc in udaje:
            json_predmet[kluc] = udaje[kluc]
    if "p" in udaje:
        json_predmet["profile"] = udaje["p"]
    return json_predmet


def _semestre(text):
    """`"5,6/14,6"` -> [("5", 14), ("6", 6)]; `3` -> [("3", None)]."""
    if "/" in text:
        sem, kredity = text.split("/")
        return list(zip(sem.split(","), (int(k) for k in kredity.split(","))))
    return [(s, None) for s in text.split(",")]


def ocakavany_katalog(program: dict) -> dict:
    katalog = {k: program[k] for k in HLAVICKA if k in program}
    katalog["base"], katalog["choices"] = [], {}
    zoznam = ["single"]
    for kluc in ("focs", "variants", "specializations"):
        if kluc in program:
            katalog[kluc] = zoznam = program[kluc]
            break
    semestre = [str(i) for i in range(1, 7 if program["type"] == "bc" else 5)]
    katalog["spec"] = {}
    for nazov, popis in program["spec"].items():
        katalog["spec"][nazov] = {k: popis[k] for k in POPIS_SPEC if k in popis}
        katalog["spec"][nazov]["base"] = []
        if nazov in zoznam:
            katalog["spec"][nazov]["plan"] = {s: [] for s in semestre}

    def bez_base(spec):
        blok = program.get(spec)
        return isinstance(blok, list) and bool(blok) and blok[0] == "SKIPBASE"

    def do_planu(zaznam, sem, blok):
        sem = str(sem)
        if ":" in sem:  # "dev:2 ops:1" - semester pre kazdu specializaciu zvlast
            casti = [kus.split(":") for kus in sem.split(" ")]
        else:
            casti = [(blok, sem)]
        for komu, text in casti:
            if komu == "base":
                ciele = [s for s in program["spec"] if s in zoznam]
            else:
                ciele = [komu] if komu in zoznam else []
            if blok == "base":
                ciele = [s for s in ciele if not bez_base(s)]
            for semester, kredity in _semestre(text):
                for spec in ciele:
                    novy = dict(zaznam)
                    if kredity is not None:
                        novy["credits"] = kredity
                    katalog["spec"][spec]["plan"][semester].append(novy)

    for blok in ["base"] + list(program["spec"]):
        ciel = katalog["base"] if blok == "base" else katalog["spec"][blok]["base"]
        for polozka in program.get(blok) or []:
            druh, nazov, udaje = _druh(polozka)
            if druh == "skipbase":
                continue
            if druh == "odkaz":
                ciel.append({"choice": nazov})
                continue
            if druh == "predmet":
                zaznam, v_plane = _predmet(nazov, udaje), {"code": nazov}
            elif druh == "text":
                zaznam = {k: v for k, v in udaje.items() if k not in ("sem", "nobase")}
                v_plane = zaznam
            else:  # volba
                zaznam = v_plane = {"choice": nazov}
                volba = {k: udaje[k] for k in KLUCE_VOLBY if k in udaje}
                if "list" in volba:
                    novy_zoznam = []
                    for v_zozname in volba["list"]:
                        druh_p, nazov_p, udaje_p = _druh(v_zozname)
                        if druh_p == "odkaz":
                            novy_zoznam.append({"choice": nazov_p})
                            continue
                        if "sem" in udaje_p:
                            do_planu({"code": nazov_p, **{k: udaje_p[k] for k in ("completion", "credits")
                                                          if k in udaje_p}}, udaje_p["sem"], blok)
                        predmet = _predmet(nazov_p, udaje_p)
                        novy_zoznam.append(predmet if len(predmet) > 1 else nazov_p)
                    volba["list"] = novy_zoznam
                katalog["choices"][nazov] = volba
            if not udaje.get("nobase"):
                ciel.append(zaznam)
            if "sem" in udaje:
                do_planu(v_plane, udaje["sem"], blok)
    return katalog


def vygeneruj(program: dict) -> dict:
    """Katalog z generatora (cez subor, presne ako CONVERT)."""
    with tempfile.TemporaryDirectory() as adresar:
        vstup, vystup = Path(adresar) / "p.yaml", Path(adresar) / "p.json"
        vstup.write_text(yaml.safe_dump(program, allow_unicode=True, sort_keys=False), encoding="utf-8")
        yaml_to_json(vstup, vystup)
        return json.loads(vystup.read_text(encoding="utf-8"))


def rozdiel(ocakavany, skutocny, cesta=""):
    """Prvy rozdiel dvoch katalogov ako text (None, ked su rovnake)."""
    if isinstance(ocakavany, dict) and isinstance(skutocny, dict):
        for kluc in list(ocakavany) + [k for k in skutocny if k not in ocakavany]:
            if kluc not in skutocny:
                return f"{cesta}/{kluc}: chyba v generatore"
            if kluc not in ocakavany:
                return f"{cesta}/{kluc}: navyse v generatore"
            r = rozdiel(ocakavany[kluc], skutocny[kluc], f"{cesta}/{kluc}")
            if r:
                return r
        return None
    if isinstance(ocakavany, list) and isinstance(skutocny, list) and len(ocakavany) == len(skutocny):
        for i, (a, b) in enumerate(zip(ocakavany, skutocny)):
            r = rozdiel(a, b, f"{cesta}[{i}]")
            if r:
                return r
        return None
    if ocakavany != skutocny:
        return f"{cesta}: ocakavane {json.dumps(ocakavany, ensure_ascii=False)[:150]}, " \
               f"generator {json.dumps(skutocny, ensure_ascii=False)[:150]}"
    return None


def main() -> int:
    chyby = 0
    for subor in sorted((ZAKLAD / "yamls").rglob("*.yaml")):
        program = yaml.safe_load(subor.read_text(encoding="utf-8"))
        try:
            r = rozdiel(ocakavany_katalog(program), vygeneruj(program))
        except Exception as e:  # noqa: BLE001
            r = f"vynimka {type(e).__name__}: {e}"
        print(f"{subor.name}: {'OK' if not r else r}")
        chyby += bool(r)
    print(f"\nnesediacich programov: {chyby}")
    return chyby


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(0 if main() == 0 else 1)
