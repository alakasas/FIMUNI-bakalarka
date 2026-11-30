"""Kontroly z checklistu RVH a smernice MU c. 1/2024: tituly garantov a kreditove vymedzenie planov.

`python tests/test_garanti_kredity.py`

1. `garant` z exportu prezentatora (bez uvodzoviek, s ciarkami v mene) sa nacita ako text,
2. garant programu a garanti predmetov Z/P maju tituly podla typu programu (chyby obsahu, `only_warning` plati),
3. kredity studii podla typu planu (`specializations` / `variants` / `focs`) - upozornenia `kredity_planu` a `suz`,
4. pravidla su v `pravidla/pravidla.yaml`: zly tvar suboru sa ohlasi a zmena pravidiel zmeni vysledok kontrol.
Predmety su vymyslene a slovnik tiez, aby test nezavisel od aktualneho XML.
"""
import copy
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")
from functions import kontroly  # noqa: E402
from functions.pravidla import ChybaPravidiel, kontrola_pravidiel, kontrola_pravidiel_dict, nacitaj_pravidla  # noqa: E402
from functions.kontroly import (DRUHY_OBSAHU, kontrola_vedlajsieho_planu, kontrola_predmetov_z,  # noqa: E402
                                kontrola_prekladov, kontrola_garanta_programov, suhrn_garanta, ine_programy,
                                kontrola_garanta_programu, kontrola_garantov_predmetov,  # noqa: E402
                                kontrola_kreditov, kontrola_obsahu, ma_titul, nacitaj_xml_text, najdi_xml,
                                only_warning_obsahu)

zlyhania = []


def over(podmienka, popis):
    print(("ok    " if podmienka else "CHYBA ") + popis)
    if not podmienka:
        zlyhania.append(popis)


EXPORT = """{
<BR>"fi": {<BR>
\t"AA001": {<BR>
        "nazev": "Prvy",<BR>
        "doporucene_konceni": zk,<BR>
        "doporucene_kr": 2+1,<BR>
        "garant": prof. RNDr. Václav Matyáš, M.Sc., Ph.D. <BR/>
    },<BR>
\t"AA002": {<BR>
        "nazev": "Druhy",<BR>
        "garant": "RNDr. Jan Novák, Ph.D.",<BR>
        "doporucene_kr": 3,<BR>
    },<BR>
\t"AA003": {<BR>
        "nazev": "Treti",<BR>
        "garant": Mgr. Eva Malá,<BR>
        "doporucene_kr": 3<BR>
    },<BR>
\t"AA004": {<BR>
        "nazev": "Stvrty",<BR>
        "garant": <BR>
    },<BR>
},
}"""


def test_najdi_xml():
    with tempfile.TemporaryDirectory() as adresar:
        adresar = Path(adresar)

        def najdene():
            try:
                return najdi_xml(adresar).name
            except FileNotFoundError:
                return None

        over(najdene() is None, "bez xml: chyba")
        (adresar / "export_2026.xml").write_text("{}", encoding="utf-8")
        (adresar / "sablona.txt").write_text("", encoding="utf-8")
        over(najdene() == "export_2026.xml", "jediny xml sa vezme s hocijakym nazvom")
        (adresar / "stary.XML").write_text("{}", encoding="utf-8")
        over(najdene() is None, "viac xml bez prezentator.xml: chyba")
        (adresar / "prezentator.xml").write_text("{}", encoding="utf-8")
        over(najdene() == "prezentator.xml", "viac xml: vezme sa prezentator.xml")


def test_xml():
    slovniky = nacitaj_xml_text(EXPORT)["fi"]
    over(slovniky["AA001"]["garant"] == "prof. RNDr. Václav Matyáš, M.Sc., Ph.D.", "garant bez uvodzoviek, s ciarkami")
    over(slovniky["AA002"]["garant"] == "RNDr. Jan Novák, Ph.D.", "garant uz v uvodzovkach ostane")
    over(slovniky["AA003"]["garant"] == "Mgr. Eva Malá", "garant, za ktorym je dalsi kluc")
    over(slovniky["AA004"]["garant"] is None, "prazdny garant je null")
    over(slovniky["AA001"]["doporucene_kr"] == "2+1", "ostatne kluce sa citaju ako predtym")


def test_tituly():
    over(ma_titul("prof. RNDr. Václav Matyáš, M.Sc., Ph.D.", ("doc.", "prof.")), "prof. pred menom")
    over(ma_titul("Mgr. Hana Žižková, Ph.D.", ("Ph.D.", "CSc.")), "Ph.D. za ciarkou")
    over(not ma_titul("Mgr. Hana Žižková, Ph.D.", ("doc.", "prof.")), "Ph.D. nie je doc. ani prof.")
    over(not ma_titul("RNDr. Petr Docekal", ("doc.",)), "cast mena nie je titul")
    over(not ma_titul(None, ("doc.",)), "bez mena nie je titul")
    over(ma_titul("Jan Novák", ("*",)) and ma_titul(None, ("doc.", "*")), "`*` = hocijaky garant, aj bez titulu")


def program(typ="bc", garant="doc. RNDr. Test Testovací, Ph.D.", **kluce):
    return {"nameCZ": "Test", "type": typ, "garant": garant, "base": [], "spec": {}, **kluce}


def test_garant_programu():
    over(not kontrola_garanta_programu(program("bc", "Mgr. Hana Žižková, Ph.D.")), "bc: Ph.D. staci")
    over(not kontrola_garanta_programu(program("bc", "Ing. Jan Starý, CSc.")), "bc: CSc. staci")
    chyby = kontrola_garanta_programu(program("nmgr", "Mgr. Hana Žižková, Ph.D."))
    over([c.druh for c in chyby] == ["garant_programu"] and chyby[0].polozka is None, "nmgr: Ph.D. nestaci, chyba programu")
    over(not kontrola_garanta_programu(program("nmgr", "prof. PhDr. Klára Osolsobě, Dr.")), "nmgr: prof. staci")
    over(not kontrola_garanta_programu(program("bc", None)), "prazdny garant (program zo sablony) sa nekontroluje")
    over(not kontrola_garanta_programu(program("phd", None)), "zly type programu tu nie je chybou (hlasi ho kontrola_hodnot)")
    over("garant_programu" in DRUHY_OBSAHU and "garant_predmetu" in DRUHY_OBSAHU, "druhy su medzi chybami obsahu (CI)")


def test_garanti_predmetov():
    slovniky = nacitaj_xml_text(EXPORT)  # AA001 prof., AA002 Ph.D., AA003 Mgr., AA004 bez garanta

    def chyby(typ, *base):
        return [(c.druh, c.polozka) for c in kontrola_garantov_predmetov(program(typ, base=list(base)), slovniky)]

    over(chyby("bc", {"AA002": {"p": "Z"}}) == [], "bc, Z: Ph.D. staci")
    over(chyby("bc", {"AA003": {"p": "Z"}}) == [("garant_predmetu", ("base", 0))], "bc, Z: Mgr. nestaci")
    over(chyby("bc", {"AA003": {"p": "P"}}) == [], "bc, P: titul nie je predpisany")
    over(chyby("nmgr", {"AA002": {"p": "Z"}}) == [("garant_predmetu", ("base", 0))], "nmgr, Z: Ph.D. nestaci")
    over(chyby("nmgr", {"AA002": {"p": "P"}}, {"AA001": {"p": "Z"}}) == [], "nmgr: P s Ph.D., Z s prof.")
    over(chyby("nmgr", {"AA003": {"p": "P"}}) == [("garant_predmetu", ("base", 0))], "nmgr, P: Mgr. nestaci")
    over(chyby("nmgr", "AA003", {"AA003": {"sem": 1}}) == [], "predmet bez p sa nekontroluje")
    over(chyby("nmgr", {"AA004": {"p": "Z"}}, {"XX999": {"p": "Z"}}) == [],
         "predmet bez garanta v XML alebo mimo XML sa overit neda")
    volba = {"v": {"type": "1:0", "list": ["AA001", {"AA003": {"p": "Z"}}]}}
    over(chyby("bc", volba) == [("garant_predmetu", ("base", 0, 1))], "predmet vo volbe ma cestu do zoznamu volby")
    oznaceny = program("bc", base=[{"AA003": {"p": "Z", "only_warning": True}}])
    over(not [c for c in kontrola_obsahu(oznaceny, slovniky) if c.druh == "garant_predmetu"]
         and [c.druh for c in only_warning_obsahu(oznaceny, slovniky)] == ["garant_predmetu"],
         "only_warning: upozornenie, nie chyba")


# --- kredity ---

SLOVNIKY = {"fi": {}}  # kredity su v YAMLe (`credits`), XML ich nedava


def kr(kod, kredity, **udaje):
    return {kod: {"credits": kredity, **udaje}}


def suz(vb001=True):
    """SUZ ako vo FI programoch: vseobecny prehlad (CORE) 9, cudzi jazyk = anglictina 3 + VB001 1, telesna vychova 2."""
    return [{"core": {"type": "0:9", "list": [kr("*:CORE*", 3)]}},
            {"lang": {"type": "0:3", "list": ["VB035", "VB036", "VV064"]}},
            {"tv": {"type": "0:2", "list": [kr("FSpS:p9*", 1)]}}, *([kr("VB001", 1)] if vb001 else [])]


def zistenia(prog, druh=None):
    return [(z.druh, str(z).split(":")[0]) for z in kontrola_kreditov(prog, SLOVNIKY) if druh in (None, z.druh)]


def test_jednoodborovy():
    v_poriadku = program(base=[kr("SBAPR", 10), kr("AA100", 110), *suz()])  # 135
    over(zistenia(v_poriadku) == [], "bc single: 135 kr., praca 10, SUZ 15 - bez upozornenia")
    over(zistenia(program(base=[kr("SBAPR", 10), kr("AA100", 109), *suz()])) == [("kredity_planu", "single")],
         "bc single: 134 kr. je malo")
    over(zistenia(program(base=[kr("SBAPR", 10), kr("AA100", 160), *suz()])) == [("kredity_planu", "single")],
         "bc single: 185 kr. je viac, nez ma plan")
    over(zistenia(program(base=[kr("AA100", 130), *suz()])) == [("kredity_planu", "single")], "bc single: bez prace")
    over(zistenia(program(base=[kr("SBAPR", 10), kr("AA100", 111), *suz(vb001=False)])) == [("suz", "single")],
         "bc single: jazyk bez VB001 ma 3 kr. zo 4")
    bez_tv = [*suz()[:2], kr("VB001", 1), kr("VB036", 2)]  # jazyk 6, telesna vychova 0 - spolu 15, ale nie 4 + 2
    texty = [str(z) for z in kontrola_kreditov(program(base=[kr("SBAPR", 10), kr("AA100", 110), *bez_tv]), SLOVNIKY)
             if z.druh == "suz"]
    over(len(texty) == 1 and "telesná výchova" in texty[0], f"SUZ: jazyk navyse nenahradi telesnu vychovu ({texty})")
    texty = [str(z) for z in kontrola_kreditov(program(base=[kr("SBAPR", 10), kr("AA100", 120), *suz()[1:]]),
                                               SLOVNIKY) if z.druh == "suz"]
    over(len(texty) == 1 and "všeobecný prehľad" in texty[0], "bez CORE: hlasenie s nazvom casti z pravidiel")
    over(zistenia(program(base=[kr("SBAPR", 10), kr("AA100", 111), *suz(vb001=False)], lang="EN")) == [],
         "program v cudzom jazyku: SUZ sa nekontroluje")
    zmiesana = {"v": {"type": "0:9", "list": [kr("CORE012", 3), kr("AA500", 3)]}}
    over(zistenia(program(base=[kr("SBAPR", 10), kr("AA100", 116), zmiesana, *suz()[1:]]), "suz")
         == [("suz", "single")], "volba, ktorej nie vsetky predmety su CORE, do SUZ nejde")
    nmgr = program("nmgr", base=[kr("SDIPR", 20), kr("AA100", 70)])
    over(zistenia(nmgr) == [], "nmgr single: 90 kr. s DP 20, SUZ sa nevyzaduje")
    bez_kreditov = program("nmgr", base=[kr("SDIPR", 20), kr("AA100", 60), "AA101"])
    texty = [str(z) for z in kontrola_kreditov(bez_kreditov, SLOVNIKY)]
    over(len(texty) == 1 and "AA101" in texty[0], "predmet s neznamymi kreditmi hlasenie vymenuje")


def test_variants():
    prog = program(variants=["uni", "major", "minor"], spec={"uni": {}, "major": {}, "minor": {}},
                   base=[kr("SBAPR", 10), *suz()], uni=[kr("AA100", 120)], major=[kr("AA200", 80)],
                   minor=[kr("AA300", 60)])
    over(zistenia(prog) == [("kredity_planu", "minor")], "variants: uni jednoodborovy, major hlavny, minor vedlajsi "
         "(minor bez prace a SUZ, ale s 25 kr. z base navyse)")
    prog["minor"] = ["SKIPBASE", kr("AA300", 60)]
    over(zistenia(prog) == [], "variants: minor so SKIPBASE ma presne 60")
    prog["major"] = [kr("AA200", 110)]
    over(zistenia(prog) == [("kredity_planu", "major")], "hlavny plan: 135 kr. je viac nez 120")
    prog["major"] = [kr("AA200", 60)]
    over(zistenia(prog) == [("kredity_planu", "major")], "hlavny plan: 85 kr. necha na volitelne viac nez 25")


def test_specializations():
    sdipr = kr("SDIPR", 20, sem="a:3,4/10,10 b:3,4/5,15", nobase=True)
    prog = program("nmgr", specializations=["a", "b"], spec={"a": {}, "b": {}}, base=[kr("AA100", 40)],
                   a=[sdipr, kr("AA200", 45)], b=[sdipr, kr("AA300", 30)])
    over(zistenia(prog) == [("kredity_planu", "b")],
         "spolocna cast = prienik specializacii (SDIPR v kazdej zvlast), b ma specializaciu 30 < 40")
    prog["base"] = [kr("AA100", 30)]
    over(sorted(zistenia(prog)) == [("kredity_planu", "a"), ("kredity_planu", "b"), ("kredity_planu", "b")],
         "spolocna cast 50 < 60 v oboch, b navyse specializacia")
    prog["a"] = [kr("AA200", 45)]
    prog["base"] = [kr("AA100", 40)]
    over(("kredity_planu", "a") in zistenia(prog) and ("kredity_planu", "b") in zistenia(prog),
         "SDIPR len v jednej specializacii nie je v spolocnej casti")


def test_focs():
    prog = program(focs=["f1", "f2"], spec={"f1": {}, "f2": {}}, base=[kr("SBAPR", 10), kr("AA100", 90), *suz()],
                   f1=[kr("AA200", 10)], f2=[kr("AA300", 30)])
    over(zistenia(prog) == [("kredity_planu", "f1")], "focs: kazda skupina zvlast, f1 da len 125 kr.")
    prog = program(variants=["uni"], spec={"uni": {"focs": ["o1", "o2"]}, "o1": {}, "o2": {}},
                   base=[kr("SBAPR", 10), kr("AA100", 90), *suz()], o1=[kr("AA200", 10)], o2=[kr("AA300", 30)])
    over(zistenia(prog) == [("kredity_planu", "uni+o1")], "focs pri variante: uni samo sa nekontroluje, len uni+o1/o2")


def test_subor_pravidiel():
    over(kontrola_pravidiel() == [], "pravidla/pravidla.yaml ma platny tvar")
    pravidla = nacitaj_pravidla()
    zle = copy.deepcopy(pravidla)
    zle["plany"]["bc"]["specializacia"].pop("spolocne")
    zle["plany"]["nmgr"]["dvojodborovy"] = {"spolu": 120}
    zle["garanti"]["predmet"]["bc"]["X"] = []
    zle["suz"]["casti"]["jazyk"]["kredity"] = "4"
    zle["plany"]["bc"]["hlavny"]["volitelne"] = 25
    zle["vedlajsi_plan_s"] = ["vedlajsi"]
    chyby = kontrola_pravidiel_dict(zle)
    over(len(chyby) == 7, f"zly tvar: vsetky chyby naraz ({len(chyby)}: {chyby})")
    del zle["plany"]
    over(any("plany" in c for c in kontrola_pravidiel_dict(zle)), "chybajuci kluc")
    with tempfile.TemporaryDirectory() as adresar:
        subor = Path(adresar) / "pravidla.yaml"
        subor.write_text("plany: [", encoding="utf-8")
        over(len(kontrola_pravidiel(subor)) == 1, "neplatny YAML sa ohlasi")
        try:
            nacitaj_pravidla(subor)
            over(False, "nacitanie zleho suboru vyhodi ChybaPravidiel")
        except ChybaPravidiel:
            over(True, "nacitanie zleho suboru vyhodi ChybaPravidiel")

    # zmena smernice = zmena suboru: kontroly beru pravidla az pri volani
    povodne = kontroly.PRAVIDLA
    try:
        kontroly.PRAVIDLA = copy.deepcopy(pravidla)
        kontroly.PRAVIDLA["garanti"]["program"]["bc"] = ["doc.", "prof."]
        over([c.druh for c in kontrola_garanta_programu(program("bc", "Mgr. Hana Žižková, Ph.D."))]
             == ["garant_programu"], "prisnejsie tituly garanta programu sa prejavia")
        kontroly.PRAVIDLA["plany"]["nmgr"]["jednoodborovy"]["min"] = 100
        over(zistenia(program("nmgr", base=[kr("SDIPR", 20), kr("AA100", 70)])) == [("kredity_planu", "single")],
             "vyssie minimum kreditov sa prejavi")
        kontroly.PRAVIDLA["suz"]["casti"]["jazyk"]["predmety"].remove("VB001")
        over(zistenia(program(base=[kr("SBAPR", 10), kr("AA100", 110), *suz()]), "suz") == [("suz", "single")],
             "VB001 mimo jazyka: jazyk ma 3 kr.")
        kontroly.PRAVIDLA["vedlajsi_plan_s"] = ["hlavny"]
        over([z.druh for z in kontrola_vedlajsieho_planu(program(variants=["uni", "minor"]))] == ["vedlajsi_plan"],
             "vedlajsi plan len popri hlavnom: jednoodborovy uz nestaci")
    finally:
        kontroly.PRAVIDLA = povodne


def test_vedlajsi_plan():
    for zoznam, chyba in ((["minor"], True), (["major", "minor"], False), (["uni", "minor"], False),
                          (["solo", "minor"], False), (["uni", "major"], False)):
        druhy = [z.druh for z in kontrola_vedlajsieho_planu(program(variants=zoznam))]
        over(druhy == (["vedlajsi_plan"] if chyba else []), f"variants {zoznam}: {'chyba' if chyba else 'v poriadku'}")
    over(kontrola_vedlajsieho_planu(program(specializations=["minor"])) == [],
         "specializacia s nazvom minor nie je vedlajsi plan")
    over(kontrola_vedlajsieho_planu(program()) == [], "program bez zoznamu (single)")


def test_predmety_z():
    def plany(prog):
        return sorted(z.plan for z in kontrola_predmetov_z(prog, SLOVNIKY))
    over(plany(program(base=[kr("AA100", 5, p="Z")])) == [], "povinny predmet Z staci")
    over(plany(program(base=[{"v": {"type": "1:0", "list": [kr("AA100", 5, p="Z")]}}])) == [],
         "predmet Z vo volbe sa rata")
    over(plany(program(base=[kr("AA100", 5, p="P")])) == ["single"], "predmet P nie je Z")
    prog = program(specializations=["a", "b"], spec={"a": {}, "b": {}}, base=[], a=[kr("AA100", 5, p="Z")], b=["AA200"])
    over(plany(prog) == ["b"], "plan bez Z: chyba len pre ten plan")
    z = kontrola_predmetov_z(prog, SLOVNIKY)[0]
    over(z.druh == "predmety_z" and kontroly.zistenie_programu(z) == "predmety_z:b",
         "chyba planu sa oznacuje so studiom (predmety_z:b)")
    prog = program(variants=["uni"], spec={"uni": {"focs": ["o1", "o2"]}, "o1": {}, "o2": {}},
                   o1=[kr("AA100", 5, p="Z")], o2=["AA200"])
    over(plany(prog) == ["uni+o2"], "focs: kazda skupina zvlast, variant bez skupiny sa nekontroluje")


def test_preklady():
    def miesta(prog):
        return [(z.druh, str(z).split(":")[0], z.polozka) for z in kontrola_prekladov(prog)]
    over(miesta({"nameCZ": "", "nameEN": "", "spec": {"single": {"nameCZ": "", "descEN": ""}}}) == [],
         "prazdne v oboch jazykoch (rozpracovany program zo sablony) nie je chyba")
    over(miesta({"nameCZ": "Test", "nameEN": "Test"}) == [], "vyplnene v oboch jazykoch")
    over(miesta({"nameCZ": "Test", "descEN": "Popis"}) == [("preklad", "hlavička", None)] * 2,
         "hlavicka: nazov len cesky, popis len anglicky")
    over(miesta({"spec": {"a": {"recoEN": "x"}}}) == [("preklad", "spec/a", None)], "popis planu")
    prog = {"base": [{"v": {"type": "1:0", "refnCZ": "Voľba", "list": [{"textCZ": "t", "textEN": "t"}]}},
                     {"textCZ": "len cesky"}]}
    over(miesta(prog) == [("preklad", "base/v", ("base", 0)), ("preklad", "base/text", None)],
         "nazov volby (da sa oznacit) a text v bloku (neda sa)")
    prog["base"][0]["v"]["only_warning"] = True
    over([z.only_warning for z in kontrola_prekladov(prog)] == [True, False], "only_warning volby")

    # oznacenie: nazov volby pri volbe, text v bloku do hlavicky; "→ chyba" zrusi aj hlavicku
    import yaml
    from functions.oznacenie import oznac_chyby, prepni
    volba = {"nameCZ": "T", "nameEN": "T", "type": "nmgr", "garant": "", "spec": {},
             "base": [{"v": {"type": "0:1", "refnCZ": "Voľba", "list": ["IB002"]}}]}
    novy, _, ostali = oznac_chyby(volba, SLOVNIKY, {"preklad"})
    over(ostali == [] and "only_warning" not in novy and novy["base"][0]["v"].get("only_warning") is True,
         "hromadne oznacenie: preklad nazvu volby sa oznaci pri volbe, nie celemu programu v hlavicke")
    novy, _, _ = oznac_chyby(dict(volba, descCZ="len cesky"), SLOVNIKY, {"preklad"})
    over(novy.get("only_warning") == ["preklad"], "preklad v hlavicke programu sa oznaci v hlavicke")
    v_hlavicke = dict(volba, only_warning=["preklad"])
    z = [z for z in kontroly.only_warning_obsahu(v_hlavicke, SLOVNIKY) if z.druh == "preklad"][0]
    text = prepni(yaml.safe_dump(v_hlavicke, allow_unicode=True, sort_keys=False), z, False)
    over(text is not None and "only_warning" not in yaml.safe_load(text),
         "→ chyba pri preklade volby umlcanom hlavickou zrusi polozku hlavicky")


def test_garant_programov():
    def ine(*programy):
        return [suhrn_garanta(p, f"{p['nameCZ']}_{p['type']}.yaml") for p in programy]
    ja = program(garantuco="1", nameCZ="Informatika")
    over(kontrola_garanta_programov(ja, ine(program(garantuco="2", nameCZ="Iný"))) == [], "iny garant")
    over(kontrola_garanta_programov(ja, ine(program("nmgr", garantuco="1", nameCZ="Iný"))) == [],
         "jeden bc a jeden nmgr program je dovolene")
    over(kontrola_garanta_programov(ja, ine(program(garantuco="1", nameCZ="Informatika", lang="EN"))) == [],
         "jazykova mutacia (rovnaky nameCZ) sa nerata")
    chyby = kontrola_garanta_programov(ja, ine(program(garantuco="1", nameCZ="Iný")))
    over([z.druh for z in chyby] == ["garant_programov"] and "Iný_bc.yaml" in str(chyby[0]),
         f"dva bc programy jedneho garanta: chyba ({[str(z) for z in chyby]})")
    bez_uco = program(nameCZ="A")
    over([z.druh for z in kontrola_garanta_programov(bez_uco, ine(program(nameCZ="B")))] == ["garant_programov"],
         "bez UCO sa porovnava meno garanta")
    over(kontrola_garanta_programov(program(garant="", nameCZ="A"), ine(program(garant="", nameCZ="B"))) == [],
         "program bez garanta (zo sablony) sa nekontroluje")
    over(kontroly.kontrola_obsahu(program(garantuco="1", nameCZ="X"), SLOVNIKY,
                                  ine(program(garantuco="1", nameCZ="Y"))) != []
         and not any(z.druh == "garant_programov" for z in kontroly.kontrola_obsahu(program(garantuco="1"), SLOVNIKY)),
         "kontrola_obsahu: garant viacerych programov len s `ine`")
    with tempfile.TemporaryDirectory() as adresar:
        a, b = Path(adresar) / "a.yaml", Path(adresar) / "b.yaml"
        a.write_text("nameCZ: A\ntype: bc\ngarantuco: '1'\n", encoding="utf-8")
        b.write_text("nameCZ: [\n", encoding="utf-8")  # pokazeny YAML sa preskoci
        over([x["subor"] for x in ine_programy([a, b])] == ["a.yaml"] and ine_programy([a, b], okrem=a) == [],
             "ine_programy: bez kontrolovaneho suboru, pokazeny preskoci")


for test in (test_xml, test_tituly, test_garant_programu, test_garanti_predmetov, test_jednoodborovy, test_variants,
             test_specializations, test_focs, test_subor_pravidiel, test_vedlajsi_plan, test_predmety_z, test_preklady,
             test_garant_programov):
    print(f"\n{test.__name__}")
    test()

print(f"\nzlyhani: {len(zlyhania)}")
sys.exit(1 if zlyhania else 0)
