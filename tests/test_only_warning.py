"""`only_warning: true` pri predmete a volbe: chyby sa vypisu ako upozornenie a nezhodia pipeline.

Overuje kontroly, katalog (kluc do neho nesmie prejst), funkcie editora a skripty CI na kopii
projektu (yamls/ sa nemenia). Vypise zlyhania, navratovy kod je ich pocet.
"""
import copy
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

ZAKLAD = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ZAKLAD))

from functions.editor_predmety import do_riadku, volba_do_polozky, z_riadku  # noqa: E402
from functions.kontroly import (DRUHY_OBSAHU, kontrola_obsahu, kontrola_struktury, kontrola_upozorneni,  # noqa: E402
                                nacitaj_xml,
                                only_warning_obsahu, only_warning_struktury)
from functions.kontroly import DRUHY_STRUKTURY  # noqa: E402
from functions.oznacenie import chyby_programu, novy_text, oznac_chyby, odznac_vsetko  # noqa: E402
from functions.yaml_to_json import SKIPBASE, rozober, yaml_to_json  # noqa: E402

ZLY_KOD = "NEEXISTUJE1"
slovniky = nacitaj_xml()
zlyhania = []


def over(podmienka, popis):
    print(("ok    " if podmienka else "CHYBA ") + popis)
    if not podmienka:
        zlyhania.append(popis)


def program(*base, **bloky):
    """Maly platny program so zadanymi polozkami."""
    return {"nameCZ": "Test", "type": "bc", "base": list(base), **bloky,
            "spec": {nazov: {"nameCZ": nazov} for nazov in ["single", *bloky]}}


def struktura(prog):
    text = yaml.safe_dump(prog, allow_unicode=True, sort_keys=False)
    return kontrola_struktury(text), only_warning_struktury(text)


def obsah(prog):
    return kontrola_obsahu(prog, slovniky), only_warning_obsahu(prog, slovniky)


def katalog(prog):
    with tempfile.TemporaryDirectory() as adresar:
        vstup, vystup = Path(adresar) / "p.yaml", Path(adresar) / "p.json"
        vstup.write_text(yaml.safe_dump(prog, allow_unicode=True, sort_keys=False), encoding="utf-8")
        yaml_to_json(vstup, vystup)
        return json.loads(vystup.read_text(encoding="utf-8"))


def test_predmet():
    chyby, upozornenia = obsah(program({ZLY_KOD: {"sem": 1}}))
    over(len(chyby) == 1 and not upozornenia, "predmet bez only_warning: chyba obsahu")
    chyby, upozornenia = obsah(program({ZLY_KOD: {"sem": 1, "only_warning": True}}))
    over(not chyby and len(upozornenia) == 1 and upozornenia[0].druh == "neexistuje",
         "predmet s only_warning: upozornenie rovnakeho druhu, nie chyba")
    chyby, upozornenia = obsah(program({ZLY_KOD: {"sem": 1, "only_warning": False}}))
    over(len(chyby) == 1 and not upozornenia, "only_warning: false je ako bez kluca")
    chyby, upozornenia = obsah(program({ZLY_KOD: {"only_warning": True}}, major=[ZLY_KOD]))
    over(len(chyby) == 1 and len(upozornenia) == 1 and chyby[0].startswith("major/"),
         "only_warning plati len pre oznaceny vyskyt, nie pre ten isty predmet v inom bloku")


def test_ukoncenie():
    # IB000 ponuka v xml `zk z`
    chyby, upozornenia = obsah(program({"IB000": {"sem": 1, "completion": "asdf"}}))
    over([c.druh for c in chyby] == ["ukoncenie"] and not upozornenia, "ukoncenie, ktore predmet neponuka: chyba")
    over(not kontrola_upozorneni(program({"IB000": {"sem": 1, "completion": "asdf"}}), slovniky),
         "neponukane ukoncenie nie je zaroven upozornenie `ine_ukoncenie`")
    chyby, upozornenia = obsah(program({"IB000": {"sem": 1, "completion": "z"}}))
    over(not chyby and not upozornenia, "ponukane (nie doporucene) ukoncenie: bez chyby")
    over([u.druh for u in kontrola_upozorneni(program({"IB000": {"sem": 1, "completion": "z"}}), slovniky)]
         == ["ine_ukoncenie"], "ponukane, ale nie doporucene ukoncenie: upozornenie")
    chyby, upozornenia = obsah(program({"IB000": {"sem": 1, "completion": "asdf", "only_warning": True}}))
    over(not chyby and [u.druh for u in upozornenia] == ["ukoncenie"], "neponukane ukoncenie s only_warning: upozornenie")
    chyby, _ = obsah(program({"lang": {"type": "1:0", "list": [{"IB000": {"completion": "k"}}]}}))
    over([c.druh for c in chyby] == ["ukoncenie"], "neponukane ukoncenie predmetu vo volbe: chyba")


def test_naposledy():
    # PV233 ma v xml pravidelnost `naposledy` (vypisany podzim 2025) - dalej sa uz vypisovat nebude
    chyby, upozornenia = obsah(program("PV233"))
    over([c.druh for c in chyby] == ["nevypisuje"] and "naposledy" in chyby[0] and not upozornenia,
         "predmet vypisovany naposledy: chyba nevypisuje")
    chyby, upozornenia = obsah(program({"PV233": {"only_warning": True}}))
    over(not chyby and [u.druh for u in upozornenia] == ["nevypisuje"], "naposledy s only_warning: upozornenie")


def test_volba():
    volba = {"lang": {"type": "1:0", "only_warning": True, "list": [ZLY_KOD, {"INY" + ZLY_KOD: {"sem": 1}}]}}
    chyby, upozornenia = obsah(program(volba))
    over(not chyby and len(upozornenia) == 2, "only_warning na volbe plati pre predmety v jej zozname")
    chyby, upozornenia = obsah(program({"lang": {"type": "1:0", "list": [ZLY_KOD, {"INY" + ZLY_KOD: {"only_warning": True}}]}}))
    over(len(chyby) == 1 and len(upozornenia) == 1, "only_warning na predmete vo volbe plati len pre ten predmet")

    chyby, upozornenia = struktura(program({"lang": {"type": "abc", "only_warning": True, "list": ["IB002"]}}))
    over(not chyby and [u.druh for u in upozornenia] == ["type_volby"], "zly type volby s only_warning je upozornenie")
    chyby, upozornenia = struktura(program({"lang": {"type": "1:0", "only_warning": True, "list": [{"choice": "nikde"}]}}))
    over(not chyby and [u.druh for u in upozornenia] == ["odkaz"], "zly odkaz v oznacenej volbe je upozornenie")
    chyby, _ = struktura(program({"choice": "nikde"}))
    over([c.druh for c in chyby] == ["odkaz"], "zly odkaz priamo v bloku nema only_warning, ostava chybou")

    rovnomenne = program({"x": {"type": "1:0", "only_warning": True, "list": ["IB002"]}},
                         major=[{"x": {"type": "2:0", "list": ["IB002"]}}])
    chyby, upozornenia = struktura(rovnomenne)
    over(not chyby and [u.druh for u in upozornenia] == ["volba_obsah"], "rovnomenne volby: staci only_warning na jednej kopii")

    nobase = {"free": {"type": "1:0", "nobase": True, "only_warning": True, "list": ["IB002"]}}
    chyby, upozornenia = obsah(program(nobase))
    over(not chyby and [u.druh for u in upozornenia] == ["rozvrh"], "volba len do rozvrhu bez sem s only_warning je upozornenie")


def test_struktura():
    pripady = [("p", "X", "p"), ("credits", "abc", "credits"), ("sem", "nikto:2", "sem")]
    for kluc, hodnota, druh in pripady:
        chyby, _ = struktura(program({"IB002": {kluc: hodnota}}))
        over(bool(chyby), f"{kluc}={hodnota!r} bez only_warning zastavi strukturu")
        chyby, upozornenia = struktura(program({"IB002": {kluc: hodnota, "only_warning": True}}))
        over(not chyby and [u.druh for u in upozornenia] == [druh], f"{kluc}={hodnota!r} s only_warning je upozornenie")

    # generator na tomto spadne - katalog by nevznikol, only_warning to nezachrani
    chyby, _ = struktura(program({"IB002": {"sem": 7, "only_warning": True}}))
    druhy = [c.druh for c in chyby]
    over("generovanie" in druhy and "sem" in druhy, "sem 7 s only_warning: spadnuty generator ostava chybou aj s vysvetlenim")
    chyby, _ = struktura({"nameCZ": "Test", "type": "xx", "base": [], "spec": {"single": {"nameCZ": "s"}}})
    over(any(c.druh == "type_programu" for c in chyby), "chyba celeho programu (type) sa only_warning netyka")


def test_katalog():
    bez = program({"IB002": {"sem": 1, "p": "Z"}}, {"lang": {"type": "1:0", "sem": 2, "list": ["VB035", {"VV064": {"sem": 3}}]}})
    s_kluca = copy.deepcopy(bez)
    s_kluca["base"][0]["IB002"]["only_warning"] = True
    s_kluca["base"][1]["lang"]["only_warning"] = True
    s_kluca["base"][1]["lang"]["list"][0] = {"VB035": {"only_warning": True}}
    over(katalog(bez) == katalog(s_kluca), "only_warning katalog nezmeni (holy kod vo volbe ostane holym retazcom)")


def test_editor():
    riadok = do_riadku({"IB002": {"sem": 1}})
    over(riadok["only_warning"] is False, "riadok tabulky: bez kluca je checkbox vypnuty")
    riadok["only_warning"] = True
    polozka = z_riadku(riadok, {"IB002": {"sem": 1}})
    over(polozka == {"IB002": {"sem": 1, "only_warning": True}}, "zapnuty checkbox zapise only_warning: true")
    riadok = do_riadku(polozka)
    over(riadok["only_warning"] is True, "riadok tabulky: s klucom je checkbox zapnuty")
    riadok["only_warning"] = False
    over(z_riadku(riadok, polozka) == {"IB002": {"sem": 1}}, "vypnuty checkbox kluc odstrani")
    over(z_riadku(do_riadku("IB002"), "IB002") == "IB002", "predmet bez udajov ostane holym kodom")

    povodne = {"type": "1:0", "list": ["IB002"]}
    zapnute = volba_do_polozky("lang", povodne, {"only_warning": True}, ["IB002"])
    over(zapnute == {"lang": {"type": "1:0", "list": ["IB002"], "only_warning": True}}, "volba: checkbox zapise only_warning")
    vypnute = volba_do_polozky("lang", zapnute["lang"], {"only_warning": False}, ["IB002"])
    over(vypnute == {"lang": povodne}, "volba: vypnuty checkbox kluc odstrani")


def oznac_vsetko(zoznam):
    vysledok = []
    for polozka in zoznam or []:
        druh, nazov, udaje = (None, None, None) if polozka == SKIPBASE else rozober(polozka)
        if druh in ("predmet", "volba"):
            polozka = {nazov: {**udaje, "only_warning": True}}
        vysledok.append(polozka)
    return vysledok


def _skript(koren, *argumenty):
    vysledok = subprocess.run([sys.executable, *argumenty], cwd=koren, capture_output=True, encoding="utf-8")
    return vysledok.returncode, vysledok.stdout + vysledok.stderr


def test_hromadne():
    """Tlacidla v zalozke Kontrola: oznacit polozky s chybou a zrusit vsetky only_warning."""
    vsetky = set(DRUHY_STRUKTURY) | set(DRUHY_OBSAHU)
    prog = program(ZLY_KOD,                                                    # holy kod -> {kod: {only_warning}}
                   {"lang": {"type": "1:0", "list": ["IB002", {"INY" + ZLY_KOD: {"sem": 1}}]}},
                   {"refs": {"type": "1:0", "list": [{"choice": "nikde"}]}},  # odkaz vo volbe -> volba
                   major=[{"x": {"type": "1:0", "list": ["IB002"]}}], minor=[{"x": {"type": "2:0", "list": ["IB002"]}}])
    pred = chyby_programu(prog, slovniky)
    over(all(hasattr(z, "polozka") for z in pred), "kazde zistenie ma atribut polozka")
    novy, pocet, ostali = oznac_chyby(prog, slovniky, vsetky)
    base = novy["base"]
    over(base[0] == {ZLY_KOD: {"only_warning": True}}, "holy kod s chybou dostal only_warning")
    over(base[1]["lang"]["list"][1]["INY" + ZLY_KOD].get("only_warning") is True
         and "only_warning" not in base[1]["lang"], "predmet vo volbe: oznaci sa predmet, nie cela volba")
    over(base[2]["refs"].get("only_warning") is True, "zly odkaz v zozname volby: oznaci sa volba")
    over(not ostali, f"vsetko oznacitelne ({ostali})")
    oznacene_x = [b for b in ("major", "minor") if novy[b][0]["x"].get("only_warning")]
    over(len(oznacene_x) == 1, f"rovnomenne volby s roznym obsahom: oznaci sa jedna kopia ({oznacene_x})")
    over(pocet == 4, f"pocet oznacenych poloziek ({pocet})")
    over(prog["base"][0] == ZLY_KOD, "oznac_chyby nemeni povodny program")
    # text priamo v bloku sa oznacit neda; kym je v strukture chyba, obsah sa nekontroluje (ako v Kontrole)
    novy, pocet, ostali = oznac_chyby(program({"textCZ": "t", "sem": 9}, ZLY_KOD), slovniky, vsetky)
    over(pocet == 0 and [z.druh for z in ostali] == ["sem"], "text priamo v bloku ostane chybou")

    # najprv struktura (zly type), az po jej oznaceni sa da skontrolovat obsah (neexistujuci predmet)
    prog = program({"lang": {"type": "abc", "list": ["IB002"]}}, ZLY_KOD)
    novy, pocet, ostali = oznac_chyby(prog, slovniky, vsetky)
    over(pocet == 2 and not ostali, "chyby obsahu, ktore sa ukazu az po oznaceni struktury, sa oznacia tiez")
    novy, pocet, _ = oznac_chyby(prog, slovniky, {"type_volby"})
    over(pocet == 1 and novy["base"][1] == ZLY_KOD, "oznacia sa len zvolene druhy")

    # zrusenie
    spat = copy.deepcopy(oznac_chyby(program(ZLY_KOD, {"lang": {"type": "1:0", "list": [ZLY_KOD]}}),
                                     slovniky, vsetky)[0])
    pocet = odznac_vsetko(spat)
    over(pocet == 2 and spat["base"][0] == ZLY_KOD and spat["base"][1]["lang"]["list"] == [ZLY_KOD],
         "zrusenie odstrani only_warning vsade, predmet bez udajov je znova holy kod")
    s_udajmi = program({"IB002": {"sem": 1, "only_warning": True}})
    odznac_vsetko(s_udajmi)
    over(s_udajmi["base"][0] == {"IB002": {"sem": 1}}, "zrusenie necha ostatne udaje predmetu")

    # skutocne YAMLy: po oznaceni nezostane ziadna chyba, katalog sa nezmeni, zrusenie vrati program
    for subor in sorted((ZAKLAD / "yamls").rglob("*.yaml")):
        text = subor.read_text(encoding="utf-8")
        povodny = yaml.safe_load(text)
        novy, _, ostali = oznac_chyby(povodny, slovniky, vsetky)
        zapis = novy_text(text, novy)
        bez = copy.deepcopy(povodny)
        odznac_vsetko(bez)
        spat = yaml.safe_load(zapis)
        odznac_vsetko(spat)
        if ostali or katalog(yaml.safe_load(zapis)) != katalog(povodny) or spat != bez:
            over(False, f"skutocne YAMLy: {subor.name} - ostali {ostali[:2]}")
            break
    else:
        over(True, "skutocne YAMLy: vsetko oznacitelne, katalog rovnaky, zrusenie vrati program")


def test_ci():
    """Skripty CI na kopii: zly predmet job zhodi, s only_warning job prejde a problem vypise."""
    with tempfile.TemporaryDirectory() as adresar:
        koren = Path(adresar) / "projekt"
        koren.mkdir()
        for nazov in ("functions", "pipeline_tests", "subjects"):
            shutil.copytree(ZAKLAD / nazov, koren / nazov, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy(ZAKLAD / ".gitlab-ci.yml", koren)  # viable_yaml.py porovnava maticu content-check s DRUHY_OBSAHU
        (koren / "yamls").mkdir()
        subor = koren / "yamls" / "test.yaml"

        subor.write_text(yaml.safe_dump(program({ZLY_KOD: {"sem": 1}}), sort_keys=False), encoding="utf-8")
        kod, vystup = _skript(koren, "pipeline_tests/obsah.py", "neexistuje")
        over(kod == 1 and ZLY_KOD in vystup and "WARNING" not in vystup, "CI obsah: zly predmet job zhodi")

        subor.write_text(yaml.safe_dump(program({ZLY_KOD: {"sem": 1, "only_warning": True}}), sort_keys=False), encoding="utf-8")
        kod, vystup = _skript(koren, "pipeline_tests/obsah.py", "neexistuje")
        over(kod == 0 and ZLY_KOD in vystup and "WARNING" in vystup, "CI obsah: s only_warning job prejde a problem vypise")

        subor.write_text(yaml.safe_dump(program({"IB002": {"p": "X"}}), sort_keys=False), encoding="utf-8")
        kod, vystup = _skript(koren, "pipeline_tests/viable_yaml.py")
        over(kod == 1 and "WARNING" not in vystup, "CI struktura: zle p job zhodi")

        subor.write_text(yaml.safe_dump(program({"IB002": {"p": "X", "only_warning": True}}), sort_keys=False), encoding="utf-8")
        kod, vystup = _skript(koren, "pipeline_tests/viable_yaml.py")
        over(kod == 0 and "WARNING" in vystup, "CI struktura: s only_warning job prejde a problem vypise")

        # rovnaky nazov v inom priecinku (katalogy by sa prepisovali) - zalozka "Vytvor nový" ho odmieta, CI tiez
        subor.write_text(yaml.safe_dump(program("IB002"), sort_keys=False), encoding="utf-8")
        (koren / "yamls" / "bc").mkdir()
        (koren / "yamls" / "bc" / "test.yaml").write_text(subor.read_text(encoding="utf-8"), encoding="utf-8")
        kod, vystup = _skript(koren, "pipeline_tests/viable_yaml.py")
        over(kod == 1 and "rovnaký názov" in vystup, "CI struktura: rovnaky nazov suboru v inom priecinku job zhodi")
        shutil.rmtree(koren / "yamls" / "bc")

        ci = (koren / ".gitlab-ci.yml").read_text(encoding="utf-8")
        (koren / ".gitlab-ci.yml").write_text(ci.replace(", rozvrh]", "]"), encoding="utf-8")
        kod, vystup = _skript(koren, "pipeline_tests/viable_yaml.py")
        over(kod == 1 and "rozvrh" in vystup, "CI struktura: druh obsahu chybajuci v matici content-check job zhodi")
        (koren / ".gitlab-ci.yml").write_text(ci, encoding="utf-8")

        # skutocne programy: po oznaceni vsetkych predmetov a volieb prejdu vsetky joby a katalogy sa nezmenia
        subor.unlink()
        rovnake = True
        for povodny_subor in sorted((ZAKLAD / "yamls").rglob("*.yaml")):
            prog = yaml.safe_load(povodny_subor.read_text(encoding="utf-8"))
            oznaceny = dict(prog)
            for blok in ["base", *(prog.get("spec") or {})]:
                if blok in prog:
                    oznaceny[blok] = oznac_vsetko(prog[blok])
            rovnake = rovnake and katalog(prog) == katalog(oznaceny)
            (koren / "yamls" / povodny_subor.name).write_text(
                yaml.safe_dump(oznaceny, allow_unicode=True, sort_keys=False), encoding="utf-8")
        over(rovnake, "skutocne YAMLy: oznacenie vsetkeho nezmeni ani jeden katalog")
        for druh in DRUHY_OBSAHU:
            kod, vystup = _skript(koren, "pipeline_tests/obsah.py", druh)
            over(kod == 0, f"skutocne YAMLy, vsetko oznacene: job {druh} prejde")
        kod, _ = _skript(koren, "pipeline_tests/viable_yaml.py")
        over(kod == 0, "skutocne YAMLy, vsetko oznacene: struktura prejde")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for test in (test_predmet, test_ukoncenie, test_naposledy, test_volba, test_struktura, test_katalog, test_editor, test_hromadne,
                 test_ci):
        print(f"\n{test.__name__}")
        test()
    print(f"\nzlyhani: {len(zlyhania)}")
    sys.exit(len(zlyhania))
