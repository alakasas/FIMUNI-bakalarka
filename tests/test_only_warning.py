"""`only_warning: true` pri predmete a volbe: chyby sa vypisu ako upozornenie a nezhodia pipeline.

Overuje kontroly, katalog (kluc do neho nesmie prejst), funkcie editora a skripty CI na kopii
projektu (yaml/ sa nemenia). Vypise zlyhania, navratovy kod je ich pocet.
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
                                only_warning_obsahu, only_warning_struktury, zoznam_obdobi)
from functions.kontroly import DRUHY_STRUKTURY, PROGRAMOVE, PLANOVE, studia_v_hlavicke  # noqa: E402
from functions import editor_spec  # noqa: E402
from functions.oznacenie import (chyby_programu, novy_text, oznac_chyby, odznac, odznac_vsetko,  # noqa: E402
                                 oznacitelne, prepni)
from functions.yaml_to_json import SKIPBASE, rozober, yaml_to_json  # noqa: E402

ZLY_KOD = "NEEXISTUJE1"
slovniky = nacitaj_xml()
zlyhania = []


def over(podmienka, popis):
    print(("ok    " if podmienka else "CHYBA ") + popis)
    if not podmienka:
        zlyhania.append(popis)


def program(*base, **bloky):
    """Maly platny program so zadanymi polozkami (garant s titulom, aby jeho kontrola nepridavala chyby)."""
    return {"nameCZ": "Test", "type": "bc", "garant": "doc. RNDr. Test Testovací, Ph.D.", "base": list(base), **bloky,
            "spec": {nazov: {"nameCZ": nazov} for nazov in ["single", *bloky]}}


def struktura(prog):
    text = yaml.safe_dump(prog, allow_unicode=True, sort_keys=False)
    return kontrola_struktury(text), only_warning_struktury(text)


# maly testovaci program nema kredity planu, SUZ, predmet Z ani anglicke nazvy - tieto chyby celeho programu
# a planov testy poloziek nezaujimaju
PLANU = PROGRAMOVE


def bez_planu(zistenia):
    return [z for z in zistenia if z.druh not in PLANU]


def obsah(prog, slovnik=None):
    slovnik = slovnik or slovniky
    return bez_planu(kontrola_obsahu(prog, slovnik)), bez_planu(only_warning_obsahu(prog, slovnik))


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


def ine_udaje(prog):
    """Upozornenia na kredity / ukoncenie ine nez doporucene (maly program ma aj upozornenia na kredity planu)."""
    return [u for u in kontrola_upozorneni(prog, slovniky) if u.druh in ("ine_kredity", "ine_ukoncenie")]


def test_ukoncenie():
    # IB000 ponuka v xml `zk z`
    chyby, upozornenia = obsah(program({"IB000": {"sem": 1, "completion": "asdf"}}))
    over([c.druh for c in chyby] == ["ukoncenie"] and not upozornenia, "ukoncenie, ktore predmet neponuka: chyba")
    over(not ine_udaje(program({"IB000": {"sem": 1, "completion": "asdf"}})),
         "neponukane ukoncenie nie je zaroven upozornenie `ine_ukoncenie`")
    chyby, upozornenia = obsah(program({"IB000": {"sem": 1, "completion": "z"}}))
    over(not chyby and not upozornenia, "ponukane (nie doporucene) ukoncenie: bez chyby")
    over([u.druh for u in ine_udaje(program({"IB000": {"sem": 1, "completion": "z"}}))]
         == ["ine_ukoncenie"], "ponukane, ale nie doporucene ukoncenie: upozornenie")
    chyby, upozornenia = obsah(program({"IB000": {"sem": 1, "completion": "asdf", "only_warning": True}}))
    over(not chyby and [u.druh for u in upozornenia] == ["ukoncenie"], "neponukane ukoncenie s only_warning: upozornenie")
    chyby, _ = obsah(program({"lang": {"type": "1:0", "list": [{"IB000": {"completion": "k"}}]}}))
    over([c.druh for c in chyby] == ["ukoncenie"], "neponukane ukoncenie predmetu vo volbe: chyba")


def test_naposledy():
    obdobia = zoznam_obdobi()
    # PV233 ma v xml pravidelnost `naposledy` (vypisany podzim 2025) - dalej sa uz vypisovat nebude
    chyby, upozornenia = obsah(program("PV233"))
    over([c.druh for c in chyby] == ["nevypisuje"] and "naposledy" in chyby[0] and not upozornenia,
         "predmet vypisovany naposledy: chyba nevypisuje")
    chyby, upozornenia = obsah(program({"PV233": {"only_warning": True}}))
    over(not chyby and [u.druh for u in upozornenia] == ["nevypisuje"], "naposledy s only_warning: upozornenie")
    # `naposledy` je v poriadku, kym je predmet vypisany v jednom z poslednych dvoch obdobi sablony
    def napos(semester):
        return {"fi": {"AA001": {"pravidelnost": "naposledy", "semester": semester, "vypsan": "Ano"}}}
    over(not obsah(program("AA001"), napos(obdobia[-1]))[0], "naposledy v poslednom obdobi: bez chyby")
    over(not obsah(program("AA001"), napos(obdobia[-2]))[0], "naposledy v predposlednom obdobi: bez chyby")
    over([c.druh for c in obsah(program("AA001"), napos(obdobia[-3]))[0]] == ["nevypisuje"],
         "naposledy v starsom obdobi: chyba nevypisuje")
    # `již není vypisováno` je chyba vzdy, aj ked bol predmet vypisany v poslednom obdobi
    jiz = {"fi": {"AA001": {"pravidelnost": "již není vypisováno", "semester": obdobia[-1], "vypsan": "Ano"}}}
    over([c.druh for c in obsah(program("AA001"), jiz)[0]] == ["nevypisuje"], "již není vypisováno: chyba vzdy")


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
    polozky = vsetky - set(PLANU)  # maly program ma aj chyby kreditov planu - tie maju vlastny test
    prog = program(ZLY_KOD,                                                    # holy kod -> {kod: {only_warning}}
                   {"lang": {"type": "1:0", "list": ["IB002", {"INY" + ZLY_KOD: {"sem": 1}}]}},
                   {"refs": {"type": "1:0", "list": [{"choice": "nikde"}]}},  # odkaz vo volbe -> volba
                   major=[{"x": {"type": "1:0", "list": ["IB002"]}}], minor=[{"x": {"type": "2:0", "list": ["IB002"]}}])
    pred = chyby_programu(prog, slovniky)
    over(all(hasattr(z, "polozka") for z in pred), "kazde zistenie ma atribut polozka")
    novy, pocet, ostali = oznac_chyby(prog, slovniky, polozky)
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
    novy, pocet, ostali = oznac_chyby(program({"textCZ": "t", "sem": 9}, ZLY_KOD), slovniky, polozky)
    over(pocet == 0 and [z.druh for z in ostali] == ["sem"], "text priamo v bloku ostane chybou")

    # najprv struktura (zly type), az po jej oznaceni sa da skontrolovat obsah (neexistujuci predmet)
    prog = program({"lang": {"type": "abc", "list": ["IB002"]}}, ZLY_KOD)
    novy, pocet, ostali = oznac_chyby(prog, slovniky, polozky)
    over(pocet == 2 and not ostali, "chyby obsahu, ktore sa ukazu az po oznaceni struktury, sa oznacia tiez")
    novy, pocet, _ = oznac_chyby(prog, slovniky, {"type_volby"})
    over(pocet == 1 and novy["base"][1] == ZLY_KOD, "oznacia sa len zvolene druhy")

    # zrusenie
    spat = copy.deepcopy(oznac_chyby(program(ZLY_KOD, {"lang": {"type": "1:0", "list": [ZLY_KOD]}}),
                                     slovniky, polozky)[0])
    pocet = odznac_vsetko(spat)
    over(pocet == 2 and spat["base"][0] == ZLY_KOD and spat["base"][1]["lang"]["list"] == [ZLY_KOD],
         "zrusenie odstrani only_warning vsade, predmet bez udajov je znova holy kod")
    s_udajmi = program({"IB002": {"sem": 1, "only_warning": True}})
    odznac_vsetko(s_udajmi)
    over(s_udajmi["base"][0] == {"IB002": {"sem": 1}}, "zrusenie necha ostatne udaje predmetu")

    # skutocne YAMLy: po oznaceni nezostane ziadna chyba, katalog sa nezmeni, zrusenie vrati program
    for subor in sorted((ZAKLAD / "yaml").rglob("*.yaml")):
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


def test_program():
    """Chyby celeho programu (garant programu) a planov (kredity planu, SUZ): `only_warning: [...]` v hlavicke,
    chyby planu so studiom (`kredity_planu:single`)."""
    prog = program("IB002")
    chyby = kontrola_obsahu(prog, slovniky)
    over("kredity_planu" in {c.druh for c in chyby}, "maly program: kredity planu su chyba obsahu")
    over({c.plan for c in chyby if c.druh in PLANOVE} == {"single"}, "zistenie planu si pamata studium")
    prog["only_warning"] = ["kredity_planu:single"]
    over("kredity_planu" not in {c.druh for c in kontrola_obsahu(prog, slovniky)}
         and "kredity_planu" in {u.druh for u in only_warning_obsahu(prog, slovniky)},
         "only_warning v hlavicke: kredity planu su upozornenie")
    over(not struktura(prog)[0], "zoznam druhov v hlavicke je platna struktura")
    over(katalog(prog) == katalog(program("IB002")), "only_warning v hlavicke nejde do katalogu")
    for zle in (True, ["neexistuje"], "suz", ["suz"], ["kredity_planu:nic"], ["kredity_planu:"],
                ["garant_programu:single"]):
        over([c.druh for c in struktura({**prog, "only_warning": zle})[0]] == ["only_warning_programu"],
             f"only_warning programu {zle!r}: chyba struktury")
    garant = {**program("IB002"), "garant": "Ing. Jan Novák", "only_warning": ["garant_programu"]}
    over("garant_programu" in {u.druh for u in only_warning_obsahu(garant, slovniky)}
         and "garant_programu" not in {c.druh for c in kontrola_obsahu(garant, slovniky)},
         "only_warning v hlavicke: garant programu je upozornenie")

    # hromadne: chyby celeho programu idu do hlavicky, zrusenie ich odtial vezme
    novy, pocet, ostali = oznac_chyby(program("IB002"), slovniky, {"kredity_planu", "suz"})
    over(sorted(novy.get("only_warning")) == ["kredity_planu:single", "suz:single"] and pocet == 2 and not ostali,
         f"oznacenie chyb celeho programu: do hlavicky ({novy.get('only_warning')})")
    over(odznac_vsetko(novy) == 2 and "only_warning" not in novy, "zrusenie vsetkych only_warning aj z hlavicky")

    # jedno zistenie: prepnutie na upozornenie a spat (ako tlacidlo pri zisteni v zalozke Kontrola)
    text = "nameCZ: Test\ntype: bc\ngarant: doc. Test\nreqs: [A]\n\n# komentar\nbase:\n- " + ZLY_KOD + "\n" \
           "- lang:\n    type: '1:0'\n    list: [IB002, " + ZLY_KOD + "]\nspec:\n  single: {nameCZ: s}\n"
    zistenia = obsah(yaml.safe_load(text))[0]
    planu = [c for c in kontrola_obsahu(yaml.safe_load(text), slovniky) if c.druh == "kredity_planu"]
    over(len(zistenia) == 2 and all(oznacitelne(z) for z in zistenia + planu), "zistenia su oznacitelne")
    vo_volbe = next(z for z in zistenia if z.polozka == ("base", 1, 1))
    text2 = prepni(text, vo_volbe, True)
    over("# komentar" in text2 and yaml.safe_load(text2)["base"][1]["lang"]["list"][1] == {ZLY_KOD: {"only_warning": True}},
         "prepnutie predmetu vo volbe zapise only_warning len jemu, komentare ostanu")
    over(prepni(text2, vo_volbe, True) is None, "uz oznacene: nic sa nemeni")
    over(yaml.safe_load(prepni(text2, vo_volbe, False)) == yaml.safe_load(text), "spat na chybu: povodny program")
    text3 = prepni(text, planu[0], True)
    over(text3.split("\n")[4] == "only_warning: ['kredity_planu:single']" and "# komentar" in text3,
         "chyba celeho programu: only_warning za poslednym klucom hlavicky")
    over(prepni(text3, planu[0], False) == text, "zrusenie posledneho druhu zmaze kluc z hlavicky")
    # chyby planu sa oznacuju pre kazde studium zvlast: a+f oznacene, a, b a b+f ostanu chybami
    dva = {**program("IB002", a=["IB000"], b=["IB000"], f=["IB001"]), "variants": ["a", "b"]}
    dva["spec"]["a"]["focs"] = dva["spec"]["b"]["focs"] = ["f"]
    over(studia_v_hlavicke(dva) == ["a", "a+f", "b", "b+f"], "studia programu s focs pri variantoch")
    vsetky = {c.plan for c in kontrola_obsahu(dva, slovniky) if c.druh == "kredity_planu"}
    jedno = next(c for c in kontrola_obsahu(dva, slovniky) if c.druh == "kredity_planu" and c.plan == "a+f")
    text = yaml.safe_dump(dva, allow_unicode=True, sort_keys=False)
    oznaceny = yaml.safe_load(prepni(text, jedno, True))
    over(oznaceny["only_warning"] == ["kredity_planu:a+f"], f"prepnutie chyby planu: {oznaceny['only_warning']}")
    ostali = {c.plan for c in kontrola_obsahu(oznaceny, slovniky) if c.druh == "kredity_planu"}
    over(ostali == vsetky - {"a+f"} and {u.plan for u in only_warning_obsahu(oznaceny, slovniky)
                                         if u.druh == "kredity_planu"} == {"a+f"},
         f"only warning plati len pre oznacene studium (ostali {sorted(ostali)})")
    premenovany = editor_spec.premenuj(copy.deepcopy(oznaceny), "f", "g")
    over(premenovany["only_warning"] == ["kredity_planu:a+g"], "premenovanie specializacie zmeni aj only_warning")
    zmazany = copy.deepcopy(oznaceny)
    editor_spec.zmaz(zmazany, "f")
    over("only_warning" not in zmazany, "zmazanie specializacie zmaze jej studia z only_warning")

    # chyba predmetu vo volbe, ktoru umlcuje volba (aj jej rovnomenna kopia): zrusia sa obe
    prog = program({"x": {"type": "1:0", "list": [ZLY_KOD], "only_warning": True}},
                   major=[{"x": {"type": "1:0", "list": [ZLY_KOD], "only_warning": True}}])
    over(odznac(prog, ("base", 0, 0)) and not any("only_warning" in b[0]["x"] for b in (prog["base"], prog["major"])),
         "zrusenie only_warning volby aj v jej rovnomennych kopiach")


def test_ci():
    """Skripty CI na kopii: zly predmet job zhodi, s only_warning job prejde a problem vypise."""
    with tempfile.TemporaryDirectory() as adresar:
        koren = Path(adresar) / "projekt"
        koren.mkdir()
        for nazov in ("functions", "pipeline_tests", "subjects", "pravidla"):
            shutil.copytree(ZAKLAD / nazov, koren / nazov, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy(ZAKLAD / ".gitlab-ci.yml", koren)  # viable_yaml.py porovnava maticu content-check s DRUHY_OBSAHU
        (koren / "yaml").mkdir()
        subor = koren / "yaml" / "test.yaml"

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
        (koren / "yaml" / "bc").mkdir()
        (koren / "yaml" / "bc" / "test.yaml").write_text(subor.read_text(encoding="utf-8"), encoding="utf-8")
        kod, vystup = _skript(koren, "pipeline_tests/viable_yaml.py")
        over(kod == 1 and "rovnaký názov" in vystup, "CI struktura: rovnaky nazov suboru v inom priecinku job zhodi")
        shutil.rmtree(koren / "yaml" / "bc")

        ci = (koren / ".gitlab-ci.yml").read_text(encoding="utf-8")
        (koren / ".gitlab-ci.yml").write_text(ci.replace(" rozvrh,", ""), encoding="utf-8")
        kod, vystup = _skript(koren, "pipeline_tests/viable_yaml.py")
        over(kod == 1 and "rozvrh" in vystup, "CI struktura: druh obsahu chybajuci v matici content-check job zhodi")
        (koren / ".gitlab-ci.yml").write_text(ci, encoding="utf-8")

        # skutocne programy: po oznaceni vsetkych predmetov, volieb a chyb celeho programu prejdu vsetky joby
        # a katalogy sa nezmenia
        subor.unlink()
        rovnake = True
        for povodny_subor in sorted((ZAKLAD / "yaml").rglob("*.yaml")):
            prog = yaml.safe_load(povodny_subor.read_text(encoding="utf-8"))
            oznaceny = dict(prog)
            for blok in ["base", *(prog.get("spec") or {})]:
                if blok in prog:
                    oznaceny[blok] = oznac_vsetko(prog[blok])
            oznaceny["only_warning"] = [d for d in PROGRAMOVE if d not in PLANOVE] + [
                f"{d}:{s}" for d in PLANOVE for s in studia_v_hlavicke(prog)]
            rovnake = rovnake and katalog(prog) == katalog(oznaceny)
            (koren / "yaml" / povodny_subor.name).write_text(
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
                 test_program,
                 test_ci):
        print(f"\n{test.__name__}")
        test()
    print(f"\nzlyhani: {len(zlyhania)}")
    sys.exit(len(zlyhania))
