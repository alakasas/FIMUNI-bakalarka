"""Klikanie v editore YAML (Streamlit AppTest) a overenie, ze ulozeny subor aj katalog presne zodpovedaju.

    python tests/test_editor_gui.py          # vsetky scenare
    python tests/test_editor_gui.py presuny  # len scenare, ktorych nazov obsahuje "presuny"
    python tests/test_editor_gui.py nahodne -n40 -s3   # 40 nahodnych kombinacii, seed 3

Bezi na kopii projektu v docasnom priecinku - yaml/ sa nemenia. Kazdy scenar:
  - otvori YAML v editore a robi kroky cez widgety (bunky tabulky, `#`, polia volby, tlacidla),
  - po kazdom kroku porovna stav editora s ocakavanym programom, ktory si test sam upravi
    priamo v slovniku (nie funkciami editora),
  - ulozi a overi: subor sa nacita na ocakavany program, zmenili sa len riadky upravenych
    poloziek a katalog z tlacidla CONVERT sa rovna `ocakavany_katalog`.
"""
import copy
import difflib
import json
import shutil
import sys
import tempfile
import traceback
from pathlib import Path

import yaml
from streamlit.testing.v1 import AppTest

ZAKLAD = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ZAKLAD))
sys.path.insert(0, str(ZAKLAD / "tests"))
from test_yaml_to_json import ocakavany_katalog, vygeneruj, rozdiel  # noqa: E402


ZLY_KOD = "NEEXISTUJE1"


class Scenar:
    def __init__(self, koren: Path, relativny: str):
        self.koren = koren
        self.subor = koren / "yaml" / relativny
        self.text = self.subor.read_text(encoding="utf-8")
        self.ocak = yaml.safe_load(self.text)
        self.upravy_tabuliek = {}
        self.zatvorene = set()  # bloky editora, ktorych expander je zatvoreny
        self.at = AppTest.from_file(str(koren / "main.py"), default_timeout=120)
        self._spusti()
        self.at.selectbox(key="editor_subor").set_value(self.subor)
        self._spusti()
        self._spusti()  # az teraz su otvorene vsetky bloky (pred prvym behom so suborom nebol stav editora)
        self._chyby_behu()

    # --- pomocne ---

    def _chyby_behu(self):
        if self.at.exception:
            raise AssertionError(f"vynimka v aplikacii: {self.at.exception[0].value}")

    @property
    def stav(self):
        return self.at.session_state[f"editor_stav::{self.subor}"]

    def kl(self, blok):
        stav = self.stav
        return f"{self.subor}::{stav['gen']}::{blok}::{stav['ver'].get(blok, 0)}"

    def kl_polozky(self, blok, poradie):
        return f"{self.kl(blok)}::{poradie}"

    def poradie_polozky(self, blok, nazov):
        """Poradie volby / textu medzi nepredmetovymi polozkami bloku (tak ich cisluje editor)."""
        from functions.editor_predmety import nepredmety
        from functions.yaml_to_json import rozober
        for poradie, (_, polozka) in enumerate(nepredmety(self.stav["dict"][blok])):
            if polozka != "SKIPBASE" and (rozober(polozka)[1] == nazov or polozka == nazov):
                return poradie
        raise KeyError(nazov)

    def over(self, krok):
        self._chyby_behu()
        if self.stav["dict"] != self.ocak:
            r = rozdiel(self.ocak, self.stav["dict"])
            if "-v" in sys.argv:
                for blok in self.ocak:
                    if self.ocak.get(blok) != self.stav["dict"].get(blok):
                        print("OCAK ", blok, self.ocak.get(blok))
                        print("STAV ", blok, self.stav["dict"].get(blok))
            raise AssertionError(f"po kroku '{krok}' sa stav editora nerovna ocakavanemu: {r}")

    # --- akcie cez widgety ---

    def _spusti(self, zalozka="Editor YAML"):
        """Beh aplikacie. Prehliadac posiela stav tabuliek (data_editor), otvorenu zalozku a otvorene
        expandery pri kazdom behu, AppTest ich nepozna - bez toho by sa upravy buniek pri dalsom kliknuti
        stratili a zalozka / expandery by sa vratili na predvolene, co v prehliadaci nenastane.
        V editore su otvorene vsetky bloky okrem `self.zatvorene`."""
        for kluc, upravy in self.upravy_tabuliek.items():
            self.at.session_state[kluc] = {"edited_rows": copy.deepcopy(upravy), "added_rows": [], "deleted_rows": []}
        self.at.session_state["hlavne_zalozky"] = zalozka
        if f"editor_stav::{self.subor}" in self.at.session_state:
            for blok in ["base", *(self.stav["dict"].get("spec") or {}), "hlavicka", "nova_spec"]:
                self.at.session_state[f"expander::{self.subor}::{blok}"] = blok not in self.zatvorene
        self.at.run()

    def zatvor(self, bloky=(), zalozka="Editor YAML"):
        """Jeden beh so zatvorenymi `bloky` (alebo inou zalozkou), potom znova vsetko otvorene.
        Prehliadac zabudne stav tabuliek, ktore sa nevykreslili - test ho prestane posielat."""
        gen = self.stav["gen"]
        if zalozka != "Editor YAML":
            self.upravy_tabuliek.clear()
        for blok in bloky:
            predpona = f"tabulka::{self.subor}::{gen}::{blok}::"
            self.upravy_tabuliek = {k: v for k, v in self.upravy_tabuliek.items() if not k.startswith(predpona)}
        self.zatvorene = set(bloky)
        self._spusti(zalozka)
        self.zatvorene = set()
        self._spusti()

    def bunka(self, kl_zoznamu, riadok, stlpec, hodnota):
        """Prepise bunku tabulky predmetov (`kl_zoznamu` = kl bloku + `::predmety`, alebo polozky + `::list`)."""
        ver = self.at.session_state[f"ez::{kl_zoznamu}"]["ver"]
        kluc = f"tabulka::{kl_zoznamu}::{ver}"
        upravy = self.upravy_tabuliek.setdefault(kluc, {})
        upravy.setdefault(riadok, {})[stlpec] = hodnota  # tabulka si pamata vsetky upravy od nacitania
        self._spusti()

    def zmaz_riadok(self, kl_zoznamu, riadok):
        ver = self.at.session_state[f"ez::{kl_zoznamu}"]["ver"]
        kluc = f"tabulka::{kl_zoznamu}::{ver}"
        upravy = self.upravy_tabuliek.pop(kluc, {})
        self.at.session_state[kluc] = {"edited_rows": upravy, "added_rows": [], "deleted_rows": [riadok]}
        self._spusti()

    def pridaj_predmet(self, kl_zoznamu, kod):
        self.at.selectbox(key=self.at.session_state[f"ez::{kl_zoznamu}"]["kluc_vyberu"]).set_value(kod)
        self._spusti()
        self.at.button(key=f"tlacidlo::{kl_zoznamu}").click()
        self._spusti()

    def pole(self, kluc, hodnota):
        self.at.text_input(key=kluc).input(hodnota)
        self._spusti()

    def textove_pole(self, kluc, hodnota):
        self.at.text_area(key=kluc).input(hodnota)
        self._spusti()

    def poradie(self, blok, poradie, nova_pozicia):
        predpona = f"poradie::{self.kl(blok)}::{poradie}::"
        next(n for n in self.at.number_input if (n.key or "").startswith(predpona)).set_value(nova_pozicia)
        self._spusti()

    def tlacidlo(self, kluc):
        self.at.button(key=kluc).click()
        self._spusti()

    # --- ulozenie ---

    def uloz(self, ma_prejst=True):
        self.at.button(key=f"uloz::{self.subor}").click()
        self._spusti()
        self._chyby_behu()
        kluc_stavu = f"editor_stav::{self.subor}"
        if kluc_stavu in self.at.session_state and self.stav["cakajuce"]:
            cakajuce = self.stav["cakajuce"]
            if cakajuce["struktura"]:
                if ma_prejst:
                    raise AssertionError(f"ulozenie zastavila struktura: {cakajuce['struktura']}")
                if any(b.key == f"uloz_aj_tak::{self.subor}" for b in self.at.button):
                    raise AssertionError("pri chybe struktury sa da ulozit aj tak")
                if self.subor.read_text(encoding="utf-8") != self.text:
                    raise AssertionError("subor sa zmenil, hoci struktura nepresla")
                return cakajuce["struktura"]
            # problemy obsahu (predmet nie je v xml ...) - clovek potvrdi
            self.at.button(key=f"uloz_aj_tak::{self.subor}").click()
            self._spusti()
            self._chyby_behu()
        if not ma_prejst:
            raise AssertionError("zla hodnota sa ulozila")
        novy_text = self.subor.read_text(encoding="utf-8")
        nacitany = yaml.safe_load(novy_text)
        if nacitany != self.ocak:
            raise AssertionError(f"ulozeny subor sa nerovna ocakavanemu: {rozdiel(self.ocak, nacitany)}")
        # katalog cez tlacidlo CONVERT v aplikacii (s prepisanim existujucich JSONov)
        self._spusti("Konverzia")
        self.at.radio(key="pri_zhode").set_value("prepisat")
        self._spusti("Konverzia")
        self.at.button(key="convert_to_json").click()
        self._spusti("Konverzia")
        vystup = self.koren / "json" / self.subor.with_suffix(".json").name
        katalog = json.loads(vystup.read_text(encoding="utf-8"))
        r = rozdiel(ocakavany_katalog(self.ocak), katalog)
        if r:
            raise AssertionError(f"katalog z CONVERT nesedi: {r}")
        if rozdiel(vygeneruj(nacitany), katalog):
            raise AssertionError("CONVERT dal iny katalog ako generator")
        self.zmenene_riadky = [r for r in difflib.unified_diff(self.text.splitlines(), novy_text.splitlines(),
                                                                lineterm="", n=0)
                               if r[:1] in "+-" and not r.startswith(("+++", "---"))]
        return None


# --- pomocne na ocakavany program ---

def najdi(zoznam, nazov):
    """Index polozky s nazvom (kod predmetu / nazov volby) v zozname YAMLu."""
    for i, polozka in enumerate(zoznam):
        if polozka == nazov or (isinstance(polozka, dict) and nazov in polozka):
            return i
    raise KeyError(nazov)


def presun(zoznam, odkial, kam):
    zoznam.insert(kam, zoznam.pop(odkial))


# --- scenare ---

def s_bunky_a_presuny(koren):
    """bc_prog: bunky predmetov, presun predmetu cez `#`, presun volby, zmazanie riadku."""
    s = Scenar(koren, "bc/bc_prog_cz.yaml")
    base = s.ocak["base"]
    tab = f"{s.kl('base')}::predmety"

    from functions.editor_predmety import predmety_bloku

    def riadok(kod):
        return [i for i, (_, p) in enumerate(predmety_bloku(s.stav["dict"]["base"])) if p == kod or kod in p][0]

    # PB111 nema `p` ani kredity: zmena `p` nesmie zapisat doporucene kredity/ukoncenie z xml
    s.bunka(tab, riadok("PB111"), "p", "P")
    base[najdi(base, "PB111")] = {"PB111": {"sem": 2, "p": "P"}}
    s.over("p = P pri PB111")

    s.bunka(tab, 1, "sem", "5,6/3,3")  # IB002
    base[1]["IB002"]["sem"] = "5,6/3,3"
    s.over("sem IB002")

    # IB015 ma v xml doporucene kredity 4+2 = 6 - bunka ich ukazuje; napisat 6 = nic nemenit
    s.bunka(tab, 2, "credits", "6")
    s.over("credits IB015 = doporucenych 6 (nezapise sa)")
    s.bunka(tab, 2, "credits", "7")
    base[2]["IB015"]["credits"] = 7
    s.over("credits IB015 = 7")

    # IB000 (pozicia 1) na poziciu 5 - presun zachova aj rozpracovane upravy
    s.bunka(tab, 0, "#", 5)
    presun(base, 0, 4)
    s.over("IB000 na poziciu 5")

    # volba `styl` na zaciatok bloku
    s.poradie("base", s.poradie_polozky("base", "styl"), 1)
    presun(base, najdi(base, "styl"), 0)
    s.over("styl na poziciu 1")

    # posledny predmet bloku pred prvu volbu ... a spat cez stlpec `#` (cislovanie spolocne s volbami)
    tab = f"{s.kl('base')}::predmety"
    posledny = len(predmety_bloku(s.stav["dict"]["base"])) - 1
    kod = next(iter(predmety_bloku(s.stav["dict"]["base"])[posledny][1]))
    s.bunka(tab, posledny, "#", 2)
    presun(base, najdi(base, kod), 1)
    s.over(f"{kod} na poziciu 2")

    # zmazanie riadku (PB156cv)
    tab = f"{s.kl('base')}::predmety"
    s.zmaz_riadok(tab, riadok("PB156cv"))
    del base[najdi(base, "PB156cv")]
    s.over("zmaz PB156cv")

    s.uloz()
    return s


def s_nazvy_predmetov(koren):
    """bc_prog: kod predmetu je tlacidlo s oknom informacii z xml (aj vo volbe); prepisat sa neda."""
    import pyarrow as pa
    s = Scenar(koren, "bc/bc_prog_cz.yaml")

    def riadky(proto):
        """Bunky kodu tak, ako ich dostane prehliadac: {kod: popis tlacidla}."""
        data = pa.ipc.open_stream(proto.arrow_data.data).read_pandas()
        stlpce = json.loads(proto.columns)
        assert stlpce["kod"]["disabled"] and stlpce["kod"]["type_config"]["type"] == "button", stlpce
        assert list(data.columns)[:2] == ["#", "kod"], list(data.columns)
        assert "nazov_xml" not in data.columns, "stlpec s nazvom z XML mal zmiznut"
        # v bunke je len kod (escapovany pre markdown), informacie z xml su az v okne po kliku
        return {r["kod"].replace("\\", ""): r["kod"] for r in data.to_dict("records")}

    def tabulka(kl_zoznamu):
        ver = s.at.session_state[f"ez::{kl_zoznamu}"]["ver"]
        return riadky(next(e.proto for e in s.at.main.get("dataframe")
                           if e.proto.id.endswith(f"tabulka::{kl_zoznamu}::{ver}")))

    tab = f"{s.kl('base')}::predmety"
    kody = list(tabulka(tab))
    assert kody[:2] == ["IB000", "IB002"] and all("\n" not in kod for kod in kody), kody[:5]

    # uprava inej bunky riadku: kod sa z escapovanej bunky vrati spravny
    base = s.ocak["base"]
    s.bunka(tab, 1, "sem", "3")
    base[1] = {"IB002": {**base[1]["IB002"], "sem": "3"}}
    s.over("sem pri IB002")

    # kod je len na citanie - aj keby prehliadac hodnotu poslal, v programe sa nic nezmeni
    s.bunka(tab, 1, "kod", "IB000")
    s.over("prepisany kod sa neprejavi")

    vo_volbe = [riadky(e.proto) for e in s.at.main.get("dataframe") if "::list::" in e.proto.id]
    bunky = {kod: bunka for tabulky in vo_volbe for kod, bunka in tabulky.items()}
    # zastupny kod s `*` je v bunke escapovany, nech z neho markdown neurobi kurzivu
    assert bunky["FSpS:p9*"] == "FSpS:p9\\*", bunky["FSpS:p9*"]
    assert bunky["PB174"] == "PB174", bunky["PB174"]

    # obsah okna, ktore otvori klik na kod (klik sa cez AppTest odsimulovat neda - hodnotu drzi widget)
    from functions.kontroly import nacitaj_xml
    from functions.editor_prvky import _info_predmetu  # cita len predane udaje, ziadne subory
    fi = nacitaj_xml(koren / "subjects" / "prezentator.xml")["fi"]
    xml = fi["IB002"]
    info = _info_predmetu(xml)
    assert xml["nazev"] in info, info
    for kluc in ("kr", "vsechna_ukonceni", "pravidelnost", "semester"):
        assert str(xml[kluc]) in info, f"{kluc} chyba v informaciach: {info}"
    # zastupny kod v xml nie je, nazov ma z YAMLu; predmet bez oboch nema co ukazat
    assert "Předměty povinné tělesné výchovy" in _info_predmetu({}, "Předměty povinné tělesné výchovy")
    assert "XML" in _info_predmetu({}), _info_predmetu({})
    return [f"IB002: {info.splitlines()}"]


def s_volby(koren):
    """bc_prog: polia volby, predmety v zozname volby (bunka, `#`, pridanie), nova volba, text, odkaz."""
    s = Scenar(koren, "bc/bc_prog_cz.yaml")
    base = s.ocak["base"]

    p = s.poradie_polozky("base", "prog")
    kl = s.kl_polozky("base", p)
    s.pole(f"{kl}::type", "1:0")
    base[najdi(base, "prog")]["prog"]["type"] = "1:0"
    s.over("prog type")

    s.pole(f"{kl}::refncz", "Nízkoúrovňové: programování")
    base[najdi(base, "prog")]["prog"]["refnCZ"] = "Nízkoúrovňové: programování"
    s.over("prog refnCZ s dvojbodkou")

    s.pole(f"{kl}::sem", "5,6/3,3")
    base[najdi(base, "prog")]["prog"]["sem"] = "5,6/3,3"
    s.over("prog sem")

    # predmety v zozname volby [PB160, PB161, PB162, PB174, PB178]: PB161 (pozicia 2) na poziciu 1, bunka, pridanie
    zoznam = base[najdi(base, "prog")]["prog"]["list"]
    s.bunka(f"{kl}::list", 1, "#", 1)
    presun(zoznam, 1, 0)
    s.over("PB161 na zaciatok zoznamu volby")

    s.bunka(f"{kl}::list", 2, "sem", "4")  # PB162
    zoznam[2] = {"PB162": {"sem": "4"}}
    s.over("sem PB162 vo volbe")

    s.pridaj_predmet(f"{kl}::list", "PB173")
    # novy predmet ide za posledny predmet zoznamu (zoznam nema odkaz na inu volbu, teda na koniec)
    zoznam.append("PB173")
    s.over("pridaj PB173 do volby")

    # nova volba, text a odkaz na koniec bloku
    s.tlacidlo(f"nova::volba::{s.kl('base')}")
    base.append({"nova_volba": {"type": "0:3", "list": []}})
    s.over("nova volba")
    p = s.poradie_polozky("base", "nova_volba")
    kl = s.kl_polozky("base", p)
    s.pole(f"{kl}::nazov", "extra")
    s.pole(f"{kl}::type", "1:0")
    s.pole(f"{kl}::refncz", "Extra")
    s.pridaj_predmet(f"{kl}::list", "PV080")
    base[-1] = {"extra": {"type": "1:0", "list": ["PV080"], "refnCZ": "Extra"}}
    s.over("vyplnena nova volba")

    s.tlacidlo(f"nova::text::{s.kl('base')}")
    base.append({"textCZ": "", "textEN": ""})
    s.over("novy text")
    from functions.editor_predmety import nepredmety
    p = len(nepredmety(s.stav["dict"]["base"])) - 1
    kl = s.kl_polozky("base", p)
    s.textove_pole(f"{kl}::cz", "Splnit: všechno # hned")
    s.textove_pole(f"{kl}::en", "yes")
    base[-1] = {"textCZ": "Splnit: všechno # hned", "textEN": "yes"}
    s.over("vyplneny text (dvojbodka, #, yes)")

    s.tlacidlo(f"nova::odkaz::{s.kl('base')}")
    base.append({"choice": ""})
    p = len(nepredmety(s.stav["dict"]["base"])) - 1
    s.pole(f"{s.kl_polozky('base', p)}::odkaz", "extra")
    base[-1] = {"choice": "extra"}
    s.over("odkaz na extra")

    s.uloz()
    katalog = vygeneruj(s.ocak)
    assert {"choice": "extra"} in katalog["base"], "odkaz v bloku nie je v katalogu"
    return s


def s_hlavicka_a_zmazanie(koren):
    """nmgr_swing: hlavicka (nazov, zoznam reqs, dlhy text), zmazanie volby, presun textu."""
    s = Scenar(koren, "nmgr/nmgr_swing_cz.yaml")
    gen = s.stav["gen"]
    s.pole(f"hl::{s.subor}::{gen}::nameCZ", "Softwarové inženýrství: nově")
    s.ocak["nameCZ"] = "Softwarové inženýrství: nově"
    s.over("nameCZ")
    s.pole(f"hl::{s.subor}::{gen}::reqs", "TXT_A, TXT_B")
    s.ocak["reqs"] = ["TXT_A", "TXT_B"]
    s.over("reqs")
    s.textove_pole(f"hl::{s.subor}::{gen}::descCZ", "Řádek 1\nŘádek 2: s dvojtečkou")
    s.ocak["descCZ"] = "Řádek 1\nŘádek 2: s dvojtečkou"
    s.over("descCZ viacriadkovy")

    blok = "dev"
    from functions.editor_predmety import nepredmety
    from functions.yaml_to_json import rozober
    volby = [(i, rozober(p)[1]) for i, (_, p) in enumerate(nepredmety(s.ocak[blok])) if rozober(p)[0] == "volba"]
    poradie, nazov = volby[0]
    s.tlacidlo(f"zmaz::{s.kl(blok)}::{poradie}")
    del s.ocak[blok][najdi(s.ocak[blok], nazov)]
    s.over(f"zmaz volbu {nazov} z {blok}")
    s.uloz()
    return s


def s_zatvorenie(koren):
    """bc_prog: upravy v zatvorenom bloku, v inej zalozke a po navrate k suboru ostanu a daju sa dalej upravovat."""
    s = Scenar(koren, "bc/bc_prog_cz.yaml")
    base = s.ocak["base"]
    s.bunka(f"{s.kl('base')}::predmety", 1, "sem", "4")  # IB002
    base[1]["IB002"]["sem"] = "4"
    s.over("sem IB002")
    s.zatvor(["base"])
    s.over("po zatvoreni a otvoreni base")
    s.bunka(f"{s.kl('base')}::predmety", 2, "p", "P")  # IB015 - nova tabulka po otvoreni
    base[2]["IB015"]["p"] = "P"
    s.over("p IB015 po otvoreni")

    kl = s.kl_polozky("base", s.poradie_polozky("base", "styl"))
    s.pole(f"{kl}::refnen", "Style")
    base[najdi(base, "styl")]["styl"]["refnEN"] = "Style"
    s.over("refnEN styl")
    s.bunka(f"{kl}::list", 0, "sem", "5")
    zoznam = base[najdi(base, "styl")]["styl"]["list"]
    kod = _kod(zoznam[0])
    zoznam[0] = _s_udajmi(zoznam[0], {**_udaje(zoznam[0]), "sem": "5"})
    s.over(f"sem {kod} vo volbe styl")
    s.zatvor(zalozka="Kontrola")
    s.over("po navrate z inej zalozky")

    gen = s.stav["gen"]
    s.pole(f"hl::{s.subor}::{gen}::nameCZ", "Programování: nově")
    s.ocak["nameCZ"] = "Programování: nově"
    s.zatvor(["hlavicka"])
    s.over("hlavicka po zatvoreni")
    s.uloz()
    return s


def s_rovnomenne_volby(koren):
    """nmgr_tei: uprava volby `sem6` v `ppj` sa prenesie do `dam` (okrem `sem`)."""
    s = Scenar(koren, "nmgr/nmgr_tei_cz.yaml")
    kl = s.kl_polozky("ppj", s.poradie_polozky("ppj", "sem6"))
    s.pole(f"{kl}::type", "0:9")
    s.pole(f"{kl}::sem", "3")
    for blok in ("ppj", "dam"):
        s.ocak[blok][najdi(s.ocak[blok], "sem6")]["sem6"]["type"] = "0:9"
    s.ocak["ppj"][najdi(s.ocak["ppj"], "sem6")]["sem6"]["sem"] = "3"
    s.over("sem6 v ppj (type sa prenesie do dam, sem nie)")
    # dalsia uprava v `dam` po prenose - widgety `dam` sa nacitali s novym obsahom
    kl = s.kl_polozky("dam", s.poradie_polozky("dam", "sem6"))
    s.pole(f"{kl}::refnen", "Seminars")
    for blok in ("ppj", "dam"):
        s.ocak[blok][najdi(s.ocak[blok], "sem6")]["sem6"]["refnEN"] = "Seminars"
    s.over("sem6 refnEN v dam (prenesie sa do ppj)")
    s.uloz()
    return s


def s_single(koren):
    """bc_kyber: program len so `single` - predmet pridany do bloku `single` musi byt v katalogu."""
    s = Scenar(koren, "bc/bc_kyber_cz.yaml")
    s.pridaj_predmet(f"{s.kl('single')}::predmety", "PV080")
    s.ocak["single"] = ["PV080"]
    s.over("PV080 do single")
    s.bunka(f"{s.kl('single')}::predmety", 0, "sem", "3")
    s.ocak["single"] = [{"PV080": {"sem": "3"}}]
    s.over("sem PV080 v single")
    s.uloz()
    katalog = vygeneruj(s.ocak)
    assert {"code": "PV080"} in katalog["spec"]["single"]["base"], "predmet zo single chyba v katalogu"
    assert {"code": "PV080"} in katalog["spec"]["single"]["plan"]["3"], "predmet zo single chyba v plane"
    return s


def s_specializacie(koren):
    """bc_inf: premenovanie specializacie (aj predpony v `sem`), SKIPBASE, presun v bloku specializacie."""
    s = Scenar(koren, "bc/bc_inf_cz.yaml")
    kl = f"spec::{s.subor}::{s.stav['gen']}::major"
    s.pole(f"{kl}::kluc", "hlavny")
    s.tlacidlo(f"{kl}::premenuj")
    import functions.editor_spec as editor_spec
    s.ocak = editor_spec.premenuj(s.ocak, "major", "hlavny")  # premenovanie je jedna z funkcii editora
    # nezavisla kontrola: ziadny `sem` uz nesmie mat predponu `major:`
    assert "major:" not in yaml.safe_dump(s.ocak, allow_unicode=True), "predpona major: ostala"
    s.over("premenuj major -> hlavny")

    s.tlacidlo(f"nova::SKIPBASE::{s.kl('robo')}")
    s.ocak["robo"].insert(0, "SKIPBASE")
    s.over("SKIPBASE do robo")

    s.bunka(f"{s.kl('robo')}::predmety", 0, "#", 4)
    presun(s.ocak["robo"], 1, 3)
    s.over("presun v robo")
    s.uloz()
    return s


def s_specializacie_sprava(koren):
    """bc_bio: pridanie specializacie (formular), popis, predmet do noveho bloku, clenstvo v zozname, focs, zmazanie."""
    s = Scenar(koren, "bc/bc_bio_cz.yaml")
    POPIS = ["nameCZ", "nameEN", "descCZ", "recoCZ", "descEN", "recoEN"]

    kl = f"nova_spec::{s.subor}::{s.stav['gen']}"
    s.pole(f"{kl}::nazov", "nova")
    s.tlacidlo(f"{kl}::pridaj")
    s.ocak["spec"]["nova"] = {k: "" for k in POPIS}
    s.ocak["focs"] = s.ocak["focs"] + ["nova"]
    s.over("pridaj specializaciu nova")

    s.pole(f"spec::{s.subor}::{s.stav['gen']}::nova::nameCZ", "Nová: specializace")
    s.ocak["spec"]["nova"]["nameCZ"] = "Nová: specializace"
    s.over("nameCZ novej")

    s.pridaj_predmet(f"{s.kl('nova')}::predmety", "PV080")
    s.ocak["nova"] = ["PV080"]
    s.over("predmet do bloku nova")
    s.bunka(f"{s.kl('nova')}::predmety", 0, "sem", "nova:3")
    s.ocak["nova"] = [{"PV080": {"sem": "nova:3"}}]
    s.over("sem s predponou novej specializacie")

    s.at.checkbox(key=f"spec::{s.subor}::{s.stav['gen']}::apl::v_zozname").uncheck()
    s._spusti()
    s.ocak["focs"] = [n for n in s.ocak["focs"] if n != "apl"]
    s.over("apl zo zoznamu")

    s.at.multiselect(key=f"spec::{s.subor}::{s.stav['gen']}::vyvoj::focs").select("nova")
    s._spusti()
    s.ocak["spec"]["vyvoj"]["focs"] = ["nova"]
    s.over("focs vyvoj = [nova]")

    s.uloz()
    katalog = vygeneruj(s.ocak)
    assert "plan" not in katalog["spec"]["apl"], "apl mimo zoznamu nema mat plan"
    assert {"code": "PV080"} in katalog["spec"]["nova"]["plan"]["3"], "PV080 chyba v plane novej"
    zmeny_pridania = s.zmenene_riadky

    # zmazanie novej specializacie vrati vsetko, co sa jej tykalo (aj focs vo vyvoj)
    s2 = Scenar(koren, "bc/bc_bio_cz.yaml")
    s2.tlacidlo(f"spec::{s2.subor}::{s2.stav['gen']}::nova::zmaz")
    del s2.ocak["spec"]["nova"], s2.ocak["nova"]
    s2.ocak["focs"] = [n for n in s2.ocak["focs"] if n != "nova"]
    del s2.ocak["spec"]["vyvoj"]["focs"]  # bol tam len kvoli novej
    s2.over("zmaz specializaciu nova")
    s2.uloz()
    s2.zmenene_riadky = zmeny_pridania + ["--- po zmazani ---"] + s2.zmenene_riadky
    return s2


def s_zle_hodnoty(koren):
    """bc_prog: `sem` mimo planu, zly `type` a kredity sa nesmu ulozit."""
    vysledky = []
    for popis, akcia in [
        ("sem 7 v bc", lambda s: s.bunka(f"{s.kl('base')}::predmety", 0, "sem", "7")),
        ("sem bez kreditov", lambda s: s.bunka(f"{s.kl('base')}::predmety", 0, "sem", "5,6/14")),
        ("sem s neznamou specializaciou", lambda s: s.bunka(f"{s.kl('base')}::predmety", 0, "sem", "nikto:2")),
        ("kredity text", lambda s: s.bunka(f"{s.kl('base')}::predmety", 0, "credits", "styri")),
        ("type volby", lambda s: s.pole(f"{s.kl_polozky('base', s.poradie_polozky('base', 'prog'))}::type", "jeden")),
        ("odkaz na neexistujucu volbu", lambda s: (s.tlacidlo(f"nova::odkaz::{s.kl('base')}"))),
    ]:
        s = Scenar(koren, "bc/bc_prog_cz.yaml")
        akcia(s)
        chyby = s.uloz(ma_prejst=False)
        vysledky.append(f"zastavene - {popis}: {chyby[0][:90]}")
    return vysledky


def s_sablony_a_hladanie(koren):
    """Vytvor nový zo vsetkych sablon; potom hladanie predmetu, porovnanie a CONVERT s tymito subormi v yaml/."""
    at = AppTest.from_file(str(koren / "main.py"), default_timeout=120)

    def spusti(zalozka):
        at.session_state["hlavne_zalozky"] = zalozka
        at.run()
        if at.exception:
            raise AssertionError(f"vynimka v zalozke {zalozka}: {at.exception[0].value}")

    spusti("Vytvor nový")
    sablony = list(at.selectbox(key="novy_sablona").options)
    for sablona in sorted((koren / "sablony_yaml").rglob("*.yaml")):
        spusti("Vytvor nový")  # po predoslom vytvoreni je otvoreny editor
        at.selectbox(key="novy_sablona").set_value(sablona)
        spusti("Vytvor nový")
        at.text_input(key=f"novy_nazov::{sablona}").input(f"novy_{sablona.stem}")
        spusti("Vytvor nový")
        at.button(key=f"novy_vytvor::{sablona}").click()
        spusti("Vytvor nový")
        assert at.session_state["hlavne_zalozky"] == "Editor YAML", "po vytvoreni sa neprepol editor"
        spusti("Editor YAML")
        # sablona je rozpracovany program - chyby kreditov planu (a SUZ) a plan bez predmetu Z ma, ine nie
        chyby = [riadok for c in at.code for riadok in c.value.splitlines()] if any("Chyby" in e.value for e in at.error) else []
        assert all(" kr." in riadok or "(p: Z)" in riadok for riadok in chyby), \
            f"novy subor zo {sablona.name} ma chyby: {chyby}"

    spusti("Hľadanie predmetu")
    at.selectbox(key="subject_find").set_value("IB002")
    spusti("Hľadanie predmetu")
    nadpisy = [n.value for n in at.subheader]
    assert "Informatika" in nadpisy and not at.warning, f"hladanie so subormi zo sablon: {nadpisy}, {at.warning}"
    assert any(c.value.startswith("povinný") for c in at.caption), [c.value for c in at.caption]
    at.selectbox(key="subject_find").set_value("PV080")
    spusti("Hľadanie predmetu")
    volby = [c.value for c in at.caption if c.value.startswith("volitelný")]
    assert volby and all("PV080" in v.split("  \n")[1] for v in volby), f"zoznam volby nie je pod riadkom: {volby}"
    assert not any(c.help for c in at.caption), "zoznam volby ostal v napovede"
    # zameranie je mensi nadpis pod nazvom programu a nad riadkami, ktore k nemu patria
    at.selectbox(key="subject_find").set_value("IA014")
    spusti("Hľadanie predmetu")
    prvky = [(p.type, p.value) for p in at.main if p.type in ("subheader", "markdown", "caption")]
    nadpis = next(i for i, p in enumerate(prvky) if p == ("subheader", "Softwarové inženýrství"))
    assert prvky[nadpis + 1] == ("markdown", "##### Návrh a vývoj softwarových systémů"), prvky[nadpis:nadpis + 4]
    assert prvky[nadpis + 2][0] == "caption" and "IA014" in prvky[nadpis + 2][1], prvky[nadpis:nadpis + 4]
    at.selectbox(key="subject_find").set_value("IB002")
    spusti("Hľadanie predmetu")
    vsetky_yamly = "".join(p.read_text(encoding="utf-8") for p in (koren / "yaml").rglob("*.yaml"))
    kody = (moznost.split(" — ")[0] for moznost in at.selectbox(key="subject_find").options)
    nepouzity = next(kod for kod in kody if kod not in vsetky_yamly and kod.isalnum())
    at.selectbox(key="subject_find").set_value(nepouzity)
    spusti("Hľadanie predmetu")
    assert not at.subheader and any(nepouzity in i.value for i in at.info), "nenajdeny predmet"
    rozbity = koren / "yaml" / "bc" / "rozbity.yaml"
    rozbity.write_text("- a\n", encoding="utf-8")
    at.selectbox(key="subject_find").set_value("IB002")
    spusti("Hľadanie predmetu")
    assert [n.value for n in at.subheader] == nadpisy and any("rozbity" in w.value for w in at.warning), "pokazeny YAML"
    rozbity.unlink()
    inf = koren / "yaml" / "bc" / "bc_inf_cz.yaml"
    povodny = inf.read_text(encoding="utf-8")
    inf.write_text(povodny.replace("nameCZ: Informatika\n", "nameCZ: Nova *inf* [x]\n", 1), encoding="utf-8")
    spusti("Hľadanie predmetu")  # zmena suboru sa prejavi, znaky markdownu ostanu textom
    assert r"Nova \*inf\* \[x\]" in [n.value for n in at.subheader], [n.value for n in at.subheader]
    inf.write_text(povodny, encoding="utf-8")

    spusti("Porovnanie štúdií")
    subory = at.selectbox(key="subor_a").options
    at.selectbox(key="subor_a").set_value(subory[0])
    at.selectbox(key="subor_b").set_value(subory[-1])
    spusti("Porovnanie štúdií")  # podobory sa ponuknu az k vybranemu suboru
    at.selectbox(key="studium_a").set_value(at.selectbox(key="studium_a").options[0])
    at.selectbox(key="studium_b").set_value(at.selectbox(key="studium_b").options[-1])
    at.button(key="porovnaj_studia").click()
    spusti("Porovnanie štúdií")
    vypis = at.session_state["vysledok_porovnania"]["vypis"]
    assert vypis["spolocne"] or vypis["oddelene"], vypis
    vykreslene = next(p.value for p in at.main if p.type == "html")
    # farebny vypis je HTML; v oddelenej sekcii je zafarbena cela strana (`pv-cela`)
    assert "Společné" in vykreslene and "pv-s1" in vykreslene and "pv-cela" in vykreslene, vykreslene[-300:]
    # semester je dalsi porovnavany udaj predmetu (stlpec `pv-sem` so zahlavim)
    assert "pv-sem" in vykreslene and "semestr" in vykreslene, vykreslene[:400]
    # riadok spolocnej casti, v ktorom nieco nesedi, ma znacku; oddelena sekcia ziadnu
    telo_dvoch = vykreslene.split("</style>")[1]
    rozdielne = [r for r in vypis["spolocne"] if r["odlisne"] or r["a"] is None or r["b"] is None]
    assert telo_dvoch.count("pv-znacka") >= len(rozdielne), (len(rozdielne), telo_dvoch.count("pv-znacka"))
    assert "pv-znacka" not in telo_dvoch.split("Oddělen")[1], "znacka je aj v oddelenej sekcii"

    # jedno vybrane studium sa vypise samo: prehlad v jednom stlpci a bez farieb strany
    at.selectbox(key="subor_b").set_value(None)
    spusti("Porovnanie štúdií")
    assert at.button(key="porovnaj_studia").label == "ZOBRAZIT", at.button(key="porovnaj_studia").label
    at.button(key="porovnaj_studia").click()
    spusti("Porovnanie štúdií")
    jedno = at.session_state["vysledok_porovnania"]["vypis"]
    assert len(jedno["hlavicka"]) == 1 and jedno["spolocne"] and not jedno["oddelene"], jedno["hlavicka"]
    telo = next(p.value for p in at.main if p.type == "html").split("</style>")[1]
    assert 'class="pv-m1"' in telo and "pv-s1" not in telo, telo[:300]
    assert "pv-znacka" not in telo, "prehlad jedneho studia nema s cim porovnavat, znacku mat nema"

    # polozka len v plane (`nobase`): SDIPR je vo vypise s poznamkou a jeho kredity su v sucte
    swing = next(s for s in at.selectbox(key="subor_a").options if "nmgr_swing" in s)
    at.selectbox(key="subor_a").set_value(swing)
    spusti("Porovnanie štúdií")
    at.selectbox(key="studium_a").set_value(at.selectbox(key="studium_a").options[0])
    at.button(key="porovnaj_studia").click()
    spusti("Porovnanie štúdií")
    vypis_swing = at.session_state["vysledok_porovnania"]["vypis"]
    sdipr = [r["a"] for r in vypis_swing["spolocne"] if r["druh"] == "predmet" and r["a"]["kod"] == "SDIPR"]
    assert sdipr and sdipr[0]["nobase"] and sdipr[0]["credits"] == 20, sdipr
    kredity = vypis_swing["kredity_spolu"][0][0]
    assert kredity > 20, kredity  # SDIPR sa pocita spolu s povinnymi predmetmi
    vykreslene = next(p.value for p in at.main if p.type == "html")
    assert "jen do rozvrhu" in vykreslene, vykreslene[:400]

    spusti("Konverzia")
    at.radio(key="pri_zhode").set_value("prepisat")
    konverzie = []
    for kluc, cakane in (("convert_to_json", "yaml_json"), ("convert_to_yaml", "json_yaml")):
        at.button(key=kluc).click()
        spusti("Konverzia")
        vysledok = at.session_state["vysledok_konverzie"]
        assert vysledok["smer"] == cakane and not vysledok["chyby"], f"{kluc}: {vysledok}"
        assert vysledok["nove"] + vysledok["zmenene"] + vysledok["nezmenene"], f"{kluc}: nic sa nepreviedlo"
        konverzie.append(f"{kluc}: {vysledok['nove']} novych, {vysledok['zmenene']} zmenenych, "
                         f"{vysledok['nezmenene']} bez zmeny")

    # rovnaky nazov v inom priecinku by mal rovnaky katalog (json/<nazov>.json) - nevytvori sa
    sablona = koren / "sablony_yaml" / "nmgr_specializations.yaml"
    spusti("Vytvor nový")
    at.selectbox(key="novy_sablona").set_value(sablona)
    spusti("Vytvor nový")
    at.text_input(key=f"novy_nazov::{sablona}").input("bc_inf_cz")
    spusti("Vytvor nový")
    at.button(key=f"novy_vytvor::{sablona}").click()
    spusti("Vytvor nový")
    assert not (koren / "yaml" / "nmgr" / "bc_inf_cz.yaml").exists(), "vznikol subor s nazvom, ktory uz je v bc/"
    assert any("bc_inf_cz" in e.value for e in at.error), "rovnaky nazov v inom priecinku bez chyby"
    return [f"sablony: {', '.join(sablony)}", f"hladanie IB002: {', '.join(nadpisy)}",
            *konverzie, "rovnaky nazov v inom priecinku odmietnuty"]


def s_konverzia_zhoda(koren):
    """Konverzia, ked vystup uz existuje: preskocit (predvolene), novy subor s cislom, prepisat - oba smery."""
    at = AppTest.from_file(str(koren / "main.py"), default_timeout=120)

    def spusti(zalozka="Konverzia"):
        at.session_state["hlavne_zalozky"] = zalozka
        at.run()
        if at.exception:
            raise AssertionError(f"vynimka v zalozke {zalozka}: {at.exception[0].value}")

    def preved(tlacidlo, pri_zhode=None):
        if pri_zhode:
            at.radio(key="pri_zhode").set_value(pri_zhode)
        at.button(key=tlacidlo).click()
        spusti()
        v = at.session_state["vysledok_konverzie"]
        assert not v["chyby"], v["chyby"]
        return v["nove"], v["zmenene"], v["nezmenene"], v["preskocene"], len(v["premenovane"])

    def obsah(priecinok):
        # v yaml/ su aj podpriecinky so zdrojmi; vystup prevodu je vzdy priamo v priecinku
        return {p.name: p.read_bytes() for p in (koren / priecinok).iterdir() if p.is_file()}

    spusti()
    zdroje = {p: p.read_bytes() for p in (koren / "yaml").rglob("*.*")}
    assert at.radio(key="pri_zhode").value == "preskocit", "predvolene sa ma preskocit"
    assert not at.text_input, "v zalozke ostal vyber priecinka"
    # yaml/ a json/ su jedna dvojica priecinkov: JSON -> YAML cita katalogy, ktore vyrobil prvy smer
    for tlacidlo, zdroj, ciel, pripona in (("convert_to_json", "yaml", "json", ".json"),
                                           ("convert_to_yaml", "json", "yaml", ".yaml")):
        if zdroj == "json":  # prvy smer nechal v json/ aj kopie s cislom; zdrojom ma byt jeden katalog na program
            for p in (koren / "json").iterdir():
                p.unlink()
            assert preved("convert_to_json", "prepisat")[0] == len(zdroje), "json/ sa nepodarilo vyrobit znova"
        vstup = ".yaml" if zdroj == "yaml" else ".json"
        pocet = sum(1 for p in (koren / zdroj).rglob(f"*{vstup}") if p.is_file())
        assert preved(tlacidlo, "preskocit") == (pocet, 0, 0, 0, 0), "prvy prevod ma vytvorit vsetko"
        spravne = obsah(ciel)
        prog = f"bc_prog_cz{pripona}"

        (koren / ciel / prog).write_text("moje", encoding="utf-8")
        (koren / ciel / f"bc_inf_cz{pripona}").unlink()
        assert preved(tlacidlo) == (1, 0, 0, pocet - 1, 0) and (koren / ciel / prog).read_text() == "moje"

        # novy subor: povodne ostanu, cislo je prve volne
        pred = obsah(ciel)
        assert preved(tlacidlo, "premenovat") == (pocet, 0, 0, 0, pocet)
        po = obsah(ciel)
        assert {n: b for n, b in po.items() if n in pred} == pred, "novy nazov zmenil existujuci subor"
        assert {n: b for n, b in po.items() if n not in pred} == {
            f"{Path(n).stem}_1{pripona}": b for n, b in spravne.items()}, sorted(set(po) - set(pred))
        assert any(f"`bc_prog_cz_1{pripona}`" in c.value for c in at.caption), "novy nazov sa neukazal"
        (koren / ciel / f"bc_prog_cz_1{pripona}").unlink()
        (koren / ciel / f"bc_inf_cz{pripona}").unlink()
        assert preved(tlacidlo) == (pocet, 0, 0, 0, pocet - 1)  # bc_inf uz v ciele nie je - vznikne pod svojim nazvom
        assert (koren / ciel / f"bc_prog_cz_1{pripona}").exists() and not (koren / ciel / f"bc_prog_cz_2{pripona}").exists()
        assert (koren / ciel / f"bc_bio_cz_2{pripona}").exists() and (koren / ciel / f"bc_inf_cz{pripona}").exists()

        spusti("Hľadanie predmetu")  # vyber prezije inu zalozku
        spusti()
        assert at.radio(key="pri_zhode").value == "premenovat", "vyber neprezil prepnutie zalozky"
        assert preved(tlacidlo, "prepisat") == (0, 1, pocet - 1, 0, 0)
        assert {n: b for n, b in obsah(ciel).items() if n in spravne} == spravne

    # JSON -> YAML zapisal svoje YAMLy priamo do yaml/ (podpriecinky zdroja sa neprenasaju) - uprac ich
    vzniknute = sorted(p.name for p in (koren / "yaml").iterdir() if p.is_file())
    assert all(p.suffix == ".yaml" for p in (koren / "yaml").iterdir() if p.is_file()), vzniknute
    for p in (koren / "yaml").iterdir():
        if p.is_file():
            p.unlink()

    # rovnaky nazov v dvoch podpriecinkoch zdroja: ziadny katalog sa ticho nestrati
    shutil.copy(koren / "yaml/bc/bc_bio_cz.yaml", koren / "yaml/nmgr/bc_inf_cz.yaml")
    at.button(key="convert_to_json").click()
    spusti()
    v = at.session_state["vysledok_konverzie"]
    assert len(v["chyby"]) == 1 and "bc_inf_cz" in v["chyby"][0], v
    assert (koren / "json/bc_inf_cz.json").read_bytes() != (koren / "json/bc_bio_cz.json").read_bytes()
    (koren / "yaml/nmgr/bc_inf_cz.yaml").unlink()
    assert zdroje == {p: p.read_bytes() for p in zdroje}, "konverzia zmenila zdrojove subory"
    return ["preskocit, novy nazov a prepisat v oboch smeroch; rovnake nazvy v zdroji hlasene ako chyba",
            f"JSON -> YAML zapisal do yaml/ {len(vzniknute)} suborov, zdroje v bc/ a nmgr/ ostali"]


def s_jazyk(koren):
    """Prepinac jazyka: texty vo vsetkych zalozkach, rozpracovane upravy a vybery prepnutie prezije."""
    from functions.preklady import PREKLADY
    s = Scenar(koren, "bc/bc_prog_cz.yaml")
    at = s.at

    def texty():
        """Vsetko, co clovek v zalozke vidi: popisy, napovedy a obsah prvkov."""
        for prvok in at.main:
            for atribut in ("label", "help", "placeholder", "value"):
                hodnota = getattr(prvok, atribut, None)
                if isinstance(hodnota, str) and hodnota and not (prvok.type == "radio" and atribut == "value"):
                    yield hodnota
            if prvok.type in ("radio", "selectbox") and len(prvok.options) < 50:
                yield from prvok.options  # `value` je vnutorna hodnota, clovek vidi moznosti
        for stlpce in at.main.get("dataframe"):
            yield from (text for text in json.loads(stlpce.proto.columns or "{}").values()
                        for text in (text.get("label"), text.get("help")) if text)

    def cudzie(kod):
        """Texty v inom jazyku nez `kod` (cele texty bez parametrov)."""
        ine = {x for text, p in PREKLADY.items() for x in (text, *p.values()) if x != p[kod] and "{" not in x}
        ine -= {p[kod] for p in PREKLADY.values()} | {"credits", "completion"}  # kluce z YAMLu sa neprekladaju
        return sorted(ine & set(texty()))

    def prepni(kod, zalozka="Editor YAML"):
        at.button_group(key="jazyk_vyber").set_value(kod)
        if zalozka == "Editor YAML":
            s._spusti()
        else:
            at.session_state["hlavne_zalozky"] = zalozka
            at.run()
        s._chyby_behu()
        assert at.session_state["jazyk"] == kod, f"jazyk sa neprepol na {kod}"

    def spusti(zalozka):
        at.session_state["hlavne_zalozky"] = zalozka
        at.run()
        s._chyby_behu()

    assert at.session_state["jazyk"] == "cs" and at.button(key=f"uloz::{s.subor}").label == "Uložit", "predvolena je cestina"
    assert not cudzie("cs"), f"v ceskom rozhrani: {cudzie('cs')}"

    # rozpracovana uprava prezije prepnutie - aj ta, ktora pride v tom istom behu ako kliknutie na jazyk
    i = next(i for i, p in enumerate(s.ocak["base"]) if _je_predmet(p))
    s.bunka(f"{s.kl('base')}::predmety", 0, "credits", "11")
    s.ocak["base"][i] = _s_udajmi(s.ocak["base"][i], {**_udaje(s.ocak["base"][i]), "credits": 11})
    s.over("uprava pred prepnutim")
    kluc = f"hl::{s.subor}::{s.stav['gen']}::nameEN"
    at.text_input(key=kluc).input("Renamed")
    tabulka = f"tabulka::{s.kl('base')}::predmety::{at.session_state[f'ez::' + s.kl('base') + '::predmety']['ver']}"
    s.upravy_tabuliek[tabulka][0]["completion"] = "k"
    prepni("en")
    s.upravy_tabuliek.clear()
    s.ocak["nameEN"] = "Renamed"
    s.ocak["base"][i] = _s_udajmi(s.ocak["base"][i], {**_udaje(s.ocak["base"][i]), "completion": "k"})
    s.over("uprava spolu s prepnutim")
    assert at.session_state["hlavne_zalozky"] == "YAML editor", "po prepnuti nie je otvorena ta ista zalozka"
    assert at.button(key=f"uloz::{s.subor}").label == "Save" and at.query_params["lang"] in ("en", ["en"])
    assert not cudzie("en"), f"v anglickom rozhrani editora: {cudzie('en')}"

    # dalsie upravy v novom jazyku; hlasenia v otvorenom dialogu ulozenia sa prelozia
    s.bunka(f"{s.kl('base')}::predmety", 0, "sem", "7")
    s.tlacidlo(f"uloz::{s.subor}")
    assert any("is not in the plan" in c.value for c in at.code), [c.value for c in at.code]
    prepni("cs")
    s.upravy_tabuliek.clear()  # tabulky maju nove kluce
    assert any("není v plánu" in c.value for c in at.code) and not any("is not in" in c.value for c in at.code)
    assert any(b.key == f"zrusit::{s.subor}" for b in at.button), "prepnutie zavrelo dialog ulozenia"
    s.tlacidlo(f"zrusit::{s.subor}")
    s.bunka(f"{s.kl('base')}::predmety", 0, "sem", "1")
    # zaklad tabulky mal po prepnuti `sem: "7"` (ako po zatvoreni bloku), povodny typ cisla uz nepozna
    s.ocak["base"][i] = _s_udajmi(s.ocak["base"][i], {**_udaje(s.ocak["base"][i]), "sem": "1"})
    s.over("uprava po prepnuti spat")

    # ostatne zalozky: ziadny text v inom jazyku, vybery ostanu, ulozene vysledky sa prelozia
    spusti("Hľadanie predmetu")
    at.selectbox(key="subject_find").set_value("IB002")
    spusti("Hľadanie predmetu")
    nadpisy = [n.value for n in at.subheader]
    prepni("en", "Hľadanie predmetu")
    assert at.selectbox(key="subject_find").value == "IB002" and [n.value for n in at.subheader] == nadpisy
    assert any(c.value.startswith("compulsory") for c in at.caption), [c.value for c in at.caption]
    spusti("Porovnanie štúdií")
    subory = at.selectbox(key="subor_a").options
    at.selectbox(key="subor_a").set_value(subory[0])
    at.selectbox(key="subor_b").set_value(subory[-1])
    spusti("Porovnanie štúdií")  # podobory sa ponuknu az k vybranemu suboru
    podobory = at.selectbox(key="studium_b").options
    at.selectbox(key="studium_a").set_value(at.selectbox(key="studium_a").options[0])
    at.selectbox(key="studium_b").set_value(podobory[-1])
    at.radio(key="sposob_porovnania").set_value("Najpodobnejší priechod")
    at.button(key="porovnaj_studia").click()
    spusti("Porovnanie štúdií")
    vykreslene = next(p.value for p in at.main if p.type == "html")
    assert "Separate" in vykreslene and "Odděleně" not in vykreslene, vykreslene[-200:]
    prepni("cs", "Porovnanie štúdií")
    assert at.radio(key="sposob_porovnania").value == "Najpodobnejší priechod", "vyber neprezil prepnutie jazyka"
    assert (at.selectbox(key="subor_b").value, at.selectbox(key="studium_b").value) == (subory[-1], podobory[-1])
    # vypis sa ulozil bez jazyka, po prepnuti sa vykresli po cesky
    vykreslene = next(p.value for p in at.main if p.type == "html")
    assert "Odděleně" in vykreslene and "Separate" not in vykreslene, vykreslene[-200:]

    spusti("Konverzia")
    at.radio(key="pri_zhode").set_value("premenovat")
    assert not (koren / "json").exists(), "json/ ma vzniknut az prevodom"  # chyba o chybajucom priecinku
    at.button(key="convert_to_yaml").click()
    spusti("Konverzia")
    assert any("složka json/ neexistuje" in e.value for e in at.error), [e.value for e in at.error]
    prepni("en", "Konverzia")
    assert any("folder json/ does not exist" in e.value for e in at.error), [e.value for e in at.error]
    assert at.radio(key="pri_zhode").value == "premenovat", "vyber neprezil prepnutie jazyka"
    assert [m.label for m in at.metric] == ["New", "Changed", "Unchanged", "Errors"]

    pokazeny = koren / "yaml" / "bc" / "bc_inf_cz.yaml"
    povodny = pokazeny.read_text(encoding="utf-8")
    pokazeny.write_text("- a\n", encoding="utf-8")
    spusti("Kontrola")
    at.button(key="kontrola_spusti").click()
    spusti("Kontrola")
    assert any("not a mapping" in c.value for c in at.code)
    at.checkbox(key="kontrola_druh::sem").uncheck()
    prepni("cs", "Kontrola")
    assert any("není mapa" in c.value for c in at.code) and not at.checkbox(key="kontrola_druh::sem").value

    pokazeny.write_text(povodny, encoding="utf-8")

    spusti("Vytvor nový")
    sablona = koren / "sablony_yaml" / "bc_single.yaml"
    at.selectbox(key="novy_sablona").set_value(sablona)
    spusti("Vytvor nový")
    at.text_input(key=f"novy_nazov::{sablona}").input("rozpisany")
    at.selectbox(key=f"novy_priecinok::{sablona}").set_value(koren / "yaml" / "nmgr")
    prepni("en", "Vytvor nový")
    assert at.text_input(key=f"novy_nazov::{sablona}").value == "rozpisany"
    assert at.selectbox(key=f"novy_priecinok::{sablona}").value == koren / "yaml" / "nmgr"

    for kod in ("en", "cs"):
        for zalozka in ("Konverzia", "Hľadanie predmetu", "Porovnanie štúdií", "Kontrola", "Vytvor nový"):
            spusti(zalozka)
            if at.session_state["jazyk"] != kod:
                prepni(kod, zalozka)
            assert not cudzie(kod), f"{kod}, {zalozka}: {cudzie(kod)}"
    s._spusti()
    s.over("editor po prechode vsetkymi zalozkami")

    # ulozeny subor a katalog nezavisia od jazyka; jazyk z adresy plati pre novu relaciu
    spusti("Konverzia")
    prepni("en", "Konverzia")
    s._spusti()
    s.uloz()
    nova = AppTest.from_file(str(koren / "main.py"), default_timeout=120)
    nova.query_params["lang"] = "en"
    nova.run()
    assert not nova.exception and nova.session_state["jazyk"] == "en" and nova.button(key="convert_to_json").label == "YAML → JSON"
    assert nova.radio(key="pri_zhode").options[0] == "Skip"
    zla = AppTest.from_file(str(koren / "main.py"), default_timeout=120)
    zla.query_params["lang"] = "xx"
    zla.run()
    assert not zla.exception and zla.session_state["jazyk"] == "cs", "neznamy jazyk v adrese"
    return s


def s_hromadne_only_warning(koren):
    """Kontrola: oznacit chyby ako only warning (podla filtra druhov), zapisat, zrusit vsetky only warning."""
    subory = sorted((koren / "yaml").rglob("*.yaml"))
    # chyba druhu `neexistuje` do kopie: filter ho vypne, takze po oznaceni ma ostat nenulovy pocet chyb
    # (skutocne YAMLy taku chybu mat nemusia - zavisi to od aktualneho XML)
    bio = koren / "yaml" / "nmgr" / "nmgr_bio_cz.yaml"
    bio.write_text(bio.read_text(encoding="utf-8").replace("\nbase:\n", "\nbase:\n- NEEXISTUJE1\n", 1), encoding="utf-8")
    s = Scenar(koren, "nmgr/nmgr_bio_cz.yaml")  # editor so suborom, ktory sa oznacenim zmeni
    at = s.at

    def spusti():
        at.session_state["hlavne_zalozky"] = "Kontrola"
        at.run()
        if at.exception:
            raise AssertionError(f"vynimka: {at.exception[0].value}")

    def chyby():
        """Chyby vsetkych suborov podla samotnej zalozky Kontrola (jej moduly su z kopie projektu; vlastny
        import `functions` by mohol byt z kopie predosleho scenara, ktora uz neexistuje)."""
        at.button(key="kontrola_spusti").click()
        spusti()
        return sum(len(v["struktura"]) + len(v["obsah"]) for v in at.session_state["kontrola_vysledky"].values())

    spusti()
    pred = chyby()
    assert pred, "projekt nema ziadne chyby - scenar nema co oznacit"
    # filter: s vypnutym druhom `neexistuje` sa predmety, ktore neexistuju, neoznacia
    at.checkbox(key="kontrola_druh::neexistuje").uncheck()
    spusti()
    at.button(key="kontrola_oznac").click()
    spusti()
    navrh = at.session_state["kontrola_hromadne"]["navrh"]
    assert all(subor.read_text(encoding="utf-8") == zmena["text"] for subor in subory
               for zmena in navrh.values() if zmena["subor"] == subor), "navrh nieco zapisal pred potvrdenim"
    at.button(key="kontrola_hromadne_zrus").click()
    spusti()
    assert "kontrola_hromadne" not in at.session_state and chyby() == pred, "zrusenie navrhu nieco zmenilo"

    at.button(key="kontrola_oznac").click()
    spusti()
    at.button(key="kontrola_hromadne_zapis").click()
    spusti()
    po_filtri = chyby()
    assert 0 < po_filtri < pred, f"s vypnutym druhom malo ostat menej chyb, ale nie 0: {pred} -> {po_filtri}"
    at.checkbox(key="kontrola_druh::neexistuje").check()
    spusti()
    at.button(key="kontrola_oznac").click()
    spusti()
    at.button(key="kontrola_hromadne_zapis").click()
    spusti()
    assert any("Zapsáno" in x.value for x in at.success), "chyba hlasenie o zapisani"
    stav = at.session_state[f"editor_stav::{s.subor}"] if f"editor_stav::{s.subor}" in at.session_state else None
    assert chyby() == 0, f"po oznaceni vsetkych druhov ostali chyby: {chyby()}"
    # editor bez rozpracovanych zmien sa nacita znova - ukazuje oznaceny subor
    assert stav is None, "editor drzi stary obsah suboru, ktory sa zmenil"

    at.button(key="kontrola_odznac").click()
    spusti()
    at.button(key="kontrola_hromadne_zapis").click()
    spusti()
    zostali = sum("only_warning" in subor.read_text(encoding="utf-8") for subor in subory)
    assert zostali == 0, f"po zruseni ostalo only_warning v {zostali} suboroch"
    assert chyby() >= pred, f"po zruseni sa chyby nevratili: {pred} -> {chyby()}"
    return [f"chyby {pred} -> s filtrom {po_filtri} -> 0 -> po zruseni {chyby()}"]


def s_chyby_v_editore(koren):
    """bc_prog, bc_plin: chyby obsahu editor ukaze hned (bez ulozenia) - v paneli aj pod tabulkou."""
    def v_paneli(s, text):
        return any("Chyby" in e.value for e in s.at.error) and any(text in c.value for c in s.at.code)
    def pod_tabulkou(s, text):
        return any(":red[" in m.value and text in m.value for m in s.at.markdown)

    # chyba, ktora v subore uz je (neexistujuci predmet), sa ukaze hned po otvoreni
    subor = koren / "yaml" / "bc" / "bc_prog_cz.yaml"
    povodny = subor.read_text(encoding="utf-8")
    subor.write_text(povodny.replace("\nbase:\n", f"\nbase:\n- {ZLY_KOD}: {{sem: 1}}\n", 1), encoding="utf-8")
    s = Scenar(koren, "bc/bc_prog_cz.yaml")
    assert v_paneli(s, f"base/{ZLY_KOD}"), "editor po otvoreni neukazal chybu, ktora v subore uz je"
    assert pod_tabulkou(s, f"**{ZLY_KOD}**"), "neexistujuci predmet nie je cerveno pod tabulkou bloku"
    subor.write_text(povodny, encoding="utf-8")

    # bc_plin ma v yaml/ len chyby celeho programu a planu (predmety Z, preklady), v kopii sa oznacia ako only warning
    plin = koren / "yaml" / "bc" / "bc_plin_cz.yaml"
    text = plin.read_text(encoding="utf-8")
    assert "only_warning: ['kredity_planu:single', 'suz:single']\n" in text, "bc_plin ma inu hlavicku - scenar upravit"
    plin.write_text(text.replace("only_warning: ['kredity_planu:single', 'suz:single']\n", "only_warning: "
                                 "['kredity_planu:single', 'suz:single', 'predmety_z:single', preklad]\n"), encoding="utf-8")
    s = Scenar(koren, "bc/bc_plin_cz.yaml")
    assert not any("Chyby" in e.value for e in s.at.error), "bc_plin nema chyby, editor ich hlasi"
    s.bunka(f"{s.kl('base')}::predmety", 0, "completion", "asdf")
    assert v_paneli(s, "ukončení asdf"), "neponukane ukoncenie sa v paneli neukazalo pred ulozenim"
    assert pod_tabulkou(s, "ukončení asdf"), "neponukane ukoncenie nie je cerveno pod tabulkou"
    s.bunka(f"{s.kl('base')}::predmety", 0, "completion", "")
    assert not any("Chyby" in e.value for e in s.at.error), "po oprave chyba v paneli ostala"
    return ["neexistujuci predmet po otvoreni v paneli aj pod tabulkou", "completion asdf hned, po oprave zmizne"]


def s_only_warning(koren):
    """bc_prog: checkbox only warning pri predmete a volbe; zlu hodnotu pusti, po vypnuti ju znova zastavi."""
    s = Scenar(koren, "bc/bc_prog_cz.yaml")
    base = s.ocak["base"]
    i = next(i for i, p in enumerate(base) if _je_predmet(p))
    s.bunka(f"{s.kl('base')}::predmety", 0, "only_warning", True)
    base[i] = _s_udajmi(base[i], {**_udaje(base[i]), "only_warning": True})
    s.over("only warning pri predmete")
    s.bunka(f"{s.kl('base')}::predmety", 0, "credits", "styri")
    base[i] = _s_udajmi(base[i], {**_udaje(base[i]), "credits": "styri"})
    s.over("zle kredity pri predmete s only warning")

    kl = s.kl_polozky("base", s.poradie_polozky("base", "prog"))
    s.at.checkbox(key=f"{kl}::only_warning").check()
    s._spusti()
    base[najdi(base, "prog")]["prog"]["only_warning"] = True
    s.over("only warning pri volbe")
    s.pole(f"{kl}::type", "jeden")
    base[najdi(base, "prog")]["prog"]["type"] = "jeden"
    s.over("zly type pri volbe s only warning")
    s.uloz()  # struktura s oznacenymi polozkami ulozenie nezastavi
    zmeny = s.zmenene_riadky

    # editor: po ulozeni (a pri otvoreni suboru) su medzi upozorneniami, nie chybami
    s._spusti()
    assert any("only warning" in w.value for w in s.at.warning), "editor neukazal upozornenie only warning"
    assert any("styri" in c.value for c in s.at.code), "editor nevypisal zistenie only warning"
    assert not any("Struktura" in e.value for e in s.at.error), "only warning sa v editore ukazal ako chyba"

    # zalozka Kontrola: subor nema chybu struktury, zistenia su v skupine Upozornenia
    s._spusti("Kontrola")
    s.at.button(key="kontrola_spusti").click()
    s._spusti("Kontrola")
    vysledok = s.at.session_state["kontrola_vysledky"]["bc/bc_prog_cz.yaml"]
    assert not vysledok["struktura"], f"kontrola hlasi only warning ako chybu: {vysledok['struktura']}"
    assert {z.druh for z in vysledok["only_warning"]} >= {"credits", "type_volby"}, vysledok["only_warning"]
    assert any("styri" in c.value and "(only warning)" in c.value for c in s.at.code), "kontrola nevypisala upozornenie"
    s.at.toggle(key="kontrola_druh::varovania").set_value(False)
    s._spusti("Kontrola")
    assert not any("styri" in c.value for c in s.at.code), "prepinac varovani zistenia neskryl"
    s.at.toggle(key="kontrola_druh::varovania").set_value(True)
    s.at.checkbox(key="kontrola_druh::credits").uncheck()
    s._spusti("Kontrola")
    assert not any("styri" in c.value for c in s.at.code), "varovanie vypnuteho druhu sa vypisalo"

    # tabulka: semester nesedi - cerveny, po oznaceni volby oranzovy (plati aj pre predmety v jej zozname)
    # IA014 je len v jari - `sem: 1` (podzim) mu nesedi; do kopie suboru sa vlozi tu, nech test nezavisi od obsahu
    swing = koren / "yaml" / "nmgr" / "nmgr_swing_cz.yaml"
    text = swing.read_text(encoding="utf-8")
    zaciatok = text.index("- progdev:")
    assert "    - IA014\n" in text[zaciatok:], "nmgr_swing: progdev uz nema IA014 bez udajov"
    swing.write_text(text[:zaciatok] + text[zaciatok:].replace("    - IA014\n", "    - IA014: {sem: 1}\n", 1),
                     encoding="utf-8")
    s3 = Scenar(koren, "nmgr/nmgr_swing_cz.yaml")
    def farby():
        return {f for m in s3.at.markdown for f in ("red", "orange") if f":{f}[**IA014" in m.value}
    assert farby() == {"red"}, f"IA014 ma mat cerveny problem: {farby()}"
    kl = s3.kl_polozky("dev", s3.poradie_polozky("dev", "progdev"))
    s3.at.checkbox(key=f"{kl}::only_warning").check()
    s3._spusti()
    assert farby() == {"orange"}, f"IA014 vo volbe s only warning ma byt oranzovy: {farby()}"
    s3.at.checkbox(key=f"{kl}::only_warning").uncheck()
    s3._spusti()
    assert farby() == {"red"}, f"IA014 po vypnuti ma byt znova cerveny: {farby()}"
    s3.bunka(f"{kl}::list", 0, "only_warning", True)
    assert farby() == {"orange"}, f"IA014 s vlastnym only warning ma byt oranzovy: {farby()}"

    s2 = Scenar(koren, "bc/bc_prog_cz.yaml")
    assert s2.ocak == s.ocak, "only_warning sa do suboru nezapisal"
    kl = s2.kl_polozky("base", s2.poradie_polozky("base", "prog"))
    s2.at.checkbox(key=f"{kl}::only_warning").uncheck()
    s2._spusti()
    del s2.ocak["base"][najdi(s2.ocak["base"], "prog")]["prog"]["only_warning"]
    s2.over("vypnute only warning pri volbe")
    chyby = s2.uloz(ma_prejst=False)
    assert any("type" in c for c in chyby), f"zly type mal po vypnuti zastavit ulozenie: {chyby}"
    s2.zmenene_riadky = zmeny
    return s2


# --- nahodne kombinacie ---

def _udaje(polozka):
    """Udaje predmetu / volby (`{kod: {...}}`); text a odkaz ich nemaju."""
    if isinstance(polozka, dict) and len(polozka) == 1 and "choice" not in polozka:
        hodnota = next(iter(polozka.values()))
        return dict(hodnota) if isinstance(hodnota, dict) else {}
    return {}


def _kod(polozka):
    return polozka if isinstance(polozka, str) else next(iter(polozka))


def _je_predmet(polozka):
    if polozka == "SKIPBASE" or (isinstance(polozka, dict) and ("textCZ" in polozka or list(polozka) == ["choice"])):
        return False
    return not ({"list", "type", "refnCZ", "refnEN", "add_to_kontrolni_sablona"} & set(_udaje(polozka)))


def _s_udajmi(polozka, udaje):
    """Predmet s novymi udajmi; bez udajov ostane holy kod (ako ho zapisuje editor)."""
    kod = _kod(polozka)
    if udaje:
        return {kod: udaje}
    if isinstance(polozka, dict) and list(polozka) == [kod] and polozka[kod] is None:
        return polozka  # `PA221:` bez hodnoty sa neprepisuje
    return kod


class NahodnyScenar:
    """Nahodne akcie cez widgety; ocakavany program sa pocita priamo v slovniku podla toho, co akcia znamena."""

    def __init__(self, s: Scenar, rnd):
        self.s, self.rnd = s, rnd
        from functions.editor_yaml import _slovniky
        from functions.editor_predmety import z_xml
        slovniky = _slovniky()
        self.doporucene = lambda kod: z_xml(kod, slovniky)[:2] if slovniky else ("", "")
        self.kroky = []

    def _bloky(self):
        return ["base"] + list(self.s.ocak.get("spec") or {})

    def _semestre(self):
        n = 6 if self.s.ocak["type"] == "bc" else 4
        r = self.rnd
        return [str(r.randint(1, n)), f"{r.randint(1, n)},{r.randint(1, n)}",
                f"{r.randint(1, n)},{r.randint(1, n)}/{r.randint(1, 9)},{r.randint(1, 9)}"]

    def _zoznam(self):
        """Nahodny zoznam predmetov: (popis, zoznam v ocakavanom programe, kl zoznamu pre widgety)."""
        s, r = self.s, self.rnd
        blok = r.choice(self._bloky())
        zoznam = s.ocak.get(blok)
        def rovnomenna(nazov):  # zmenu v nej editor prenesie aj do inych blokov - skusa s_rovnomenne_volby
            return sum(1 for b in self._bloky() for p in s.ocak.get(b) or [] if isinstance(p, dict) and nazov in p) > 1
        volby = [(i, p) for i, p in enumerate(zoznam or []) if not _je_predmet(p) and isinstance(p, dict)
                 and "list" in _udaje(p) and not rovnomenna(_kod(p))]
        if volby and r.random() < 0.35:
            from functions.editor_predmety import nepredmety
            i, polozka = r.choice(volby)
            poradie = [j for j, _ in nepredmety(zoznam)].index(i)
            nazov = _kod(polozka)
            return f"{blok}/{nazov}", polozka[nazov]["list"], f"{s.kl_polozky(blok, poradie)}::list", blok
        if zoznam is None:
            return None
        return blok, zoznam, f"{s.kl(blok)}::predmety", blok

    def akcia(self):
        r = self.rnd
        moznosti = [self.bunka, self.bunka, self.presun_predmetu, self.presun_polozky, self.zmaz_riadok,
                    self.pridaj, self.pole_volby, self.zatvor]
        for _ in range(20):
            popis = r.choice(moznosti)()
            if popis:
                self.kroky.append(popis)
                self.s.over(popis)
                return

    def zatvor(self):
        """Zatvori nahodne bloky alebo prepne na inu zalozku a spat - upravy sa nesmu stratit."""
        if self.rnd.random() < 0.3:
            self.s.zatvor(zalozka=self.rnd.choice(["Konverzia", "Kontrola"]))
            return "ina zalozka a spat"
        bloky = self.rnd.sample(self._bloky(), self.rnd.randint(1, len(self._bloky())))
        self.s.zatvor(bloky)
        return f"zatvor {', '.join(bloky)}"

    def bunka(self):
        vyber = self._zoznam()
        if not vyber:
            return None
        popis, zoznam, kl, _ = vyber
        predmety = [i for i, p in enumerate(zoznam) if _je_predmet(p)]
        if not predmety:
            return None
        riadok = self.rnd.randrange(len(predmety))
        i = predmety[riadok]
        kod = _kod(zoznam[i])
        if kod == "SKIPBASE":
            return None
        stlpec = self.rnd.choice(["p", "sem", "credits", "completion", "nobase", "only_warning"])
        udaje = _udaje(zoznam[i])
        doporucene = dict(zip(("credits", "completion"), self.doporucene(kod)))
        hodnota = {"p": self.rnd.choice(["Z", "P", None]), "sem": self.rnd.choice(self._semestre() + [""]),
                   "credits": self.rnd.choice(["1", "5", "11", ""]), "completion": self.rnd.choice(["zk", "k", "z", ""]),
                   "nobase": self.rnd.choice([True, False]), "only_warning": self.rnd.choice([True, False])}[stlpec]
        if stlpec in doporucene and not udaje.get(stlpec) and hodnota == doporucene[stlpec]:
            hodnota = ""  # doporucena hodnota z xml sa (zamerne) nezapisuje - v tabulke ju clovek uz vidi
        if stlpec in doporucene and not udaje.get(stlpec) and hodnota == "" and doporucene[stlpec]:
            return None  # zmazat doporucenu hodnotu = zostava prazdna bunka, nic sa nemeni
        self.s.bunka(kl, riadok, stlpec, hodnota)
        if stlpec in ("nobase", "only_warning"):
            if hodnota:
                udaje[stlpec] = True
            else:
                udaje.pop(stlpec, None)
        elif hodnota in ("", None):
            udaje.pop(stlpec, None)
        elif stlpec in udaje and str(udaje[stlpec]) == str(hodnota):
            pass  # rovnaky text - povodna hodnota aj typ ostanu
        else:
            udaje[stlpec] = int(hodnota) if stlpec == "credits" else hodnota
        zoznam[i] = _s_udajmi(zoznam[i], udaje)
        return f"{popis}: {kod}.{stlpec} = {hodnota!r}"

    def presun_predmetu(self):
        vyber = self._zoznam()
        if not vyber:
            return None
        popis, zoznam, kl, _ = vyber
        predmety = [i for i, p in enumerate(zoznam) if _je_predmet(p)]
        if not predmety or len(zoznam) < 2:
            return None
        riadok = self.rnd.randrange(len(predmety))
        i, kam = predmety[riadok], self.rnd.randrange(len(zoznam))
        if i == kam:
            return None
        self.s.bunka(kl, riadok, "#", kam + 1)
        zoznam.insert(kam, zoznam.pop(i))
        return f"{popis}: predmet z {i + 1} na {kam + 1}"

    def presun_polozky(self):
        blok = self.rnd.choice(self._bloky())
        zoznam = self.s.ocak.get(blok) or []
        from functions.editor_predmety import nepredmety
        ine = nepredmety(zoznam)
        if not ine or len(zoznam) < 2:
            return None
        poradie = self.rnd.randrange(len(ine))
        i, kam = ine[poradie][0], self.rnd.randrange(len(zoznam))
        if i == kam:
            return None
        self.s.poradie(blok, poradie, kam + 1)
        zoznam.insert(kam, zoznam.pop(i))
        return f"{blok}: polozka z {i + 1} na {kam + 1}"

    def zmaz_riadok(self):
        vyber = self._zoznam()
        if not vyber:
            return None
        popis, zoznam, kl, blok = vyber
        predmety = [i for i, p in enumerate(zoznam) if _je_predmet(p)]
        if len(predmety) < 2:
            return None
        riadok = self.rnd.randrange(len(predmety))
        kod = _kod(zoznam[predmety[riadok]])
        self.s.zmaz_riadok(kl, riadok)
        del zoznam[predmety[riadok]]
        return f"{popis}: zmaz {kod}"

    def pridaj(self):
        vyber = self._zoznam()
        if not vyber:
            return None
        popis, zoznam, kl, _ = vyber
        kod = self.rnd.choice(["PB162", "PV080", "IB000", "MA010", "PřF:C1170"])
        self.s.pridaj_predmet(kl, kod)
        predmety = [i for i, p in enumerate(zoznam) if _je_predmet(p)]
        zoznam.insert(predmety[-1] + 1 if predmety else len(zoznam), kod)
        return f"{popis}: pridaj {kod}"

    def pole_volby(self):
        blok = self.rnd.choice(self._bloky())
        zoznam = self.s.ocak.get(blok) or []
        from functions.editor_predmety import nepredmety
        volby = [(poradie, i) for poradie, (i, p) in enumerate(nepredmety(zoznam))
                 if isinstance(p, dict) and not _je_predmet(p) and "textCZ" not in p and list(p) != ["choice"]]
        if not volby:
            return None
        poradie, i = self.rnd.choice(volby)
        nazov = _kod(zoznam[i])
        if sum(1 for b in self._bloky() for p in self.s.ocak.get(b) or [] if isinstance(p, dict) and nazov in p) > 1:
            return None  # rovnomenne volby skusa s_rovnomenne_volby
        kluc, pole = self.rnd.choice([("type", "type"), ("refnCZ", "refncz"), ("refnEN", "refnen"), ("sem", "sem")])
        hodnota = {"type": f"{self.rnd.randint(0, 3)}:{self.rnd.randint(0, 9)}", "sem": self.rnd.choice(self._semestre()),
                   "refnCZ": self.rnd.choice(["Volba: nová", "yes", "# x", "Ščř"]),
                   "refnEN": self.rnd.choice(["Choice", "no", "a: b"])}[kluc]
        self.s.pole(f"{self.s.kl_polozky(blok, poradie)}::{pole}", hodnota)
        udaje = zoznam[i][nazov]
        if not (kluc in udaje and str(udaje[kluc]) == hodnota):
            udaje[kluc] = hodnota
        return f"{blok}/{nazov}.{kluc} = {hodnota!r}"


def s_nahodne(koren, pocet=int(next((a[2:] for a in sys.argv if a.startswith("-n")), 12)),
              krokov=8, seed=int(next((a[2:] for a in sys.argv if a.startswith("-s")), 0))):
    """Nahodne kombinacie akcii v roznych programoch, ulozenie a katalog po kazdej kombinacii."""
    import random
    rnd = random.Random(seed)
    subory = sorted(str(p.relative_to(koren / "yaml")) for p in (koren / "yaml").rglob("*.yaml"))
    vysledky = []
    for cislo in range(pocet):
        relativny = rnd.choice(subory)
        s = Scenar(koren, relativny)
        n = NahodnyScenar(s, rnd)
        try:
            for _ in range(krokov):
                n.akcia()
            s.uloz()
        except Exception as e:
            raise AssertionError(f"kombinacia {cislo} ({relativny}): {n.kroky}\n{e}") from e
        vysledky.append(f"{relativny}: {len(n.kroky)} krokov, zmenenych riadkov {len(s.zmenene_riadky)} - "
                        + "; ".join(n.kroky))
        # dalsia kombinacia zacina od povodneho suboru
        (koren / "yaml" / relativny).write_text(s.text, encoding="utf-8")
    return vysledky


def s_prepnutie_v_kontrole(koren):
    """bc_prog: v Kontrole sa jedno zistenie (aj chyba celeho programu) prepne na only warning a spat, v hlavicke editora tiez."""
    nazov = "bc/bc_prog_cz.yaml"
    subor = koren / "yaml" / nazov
    povodny = subor.read_text(encoding="utf-8")
    assert "only_warning: ['suz:single']\n" in povodny, "bc_prog uz nema only_warning: ['suz:single'] - scenar treba upravit"
    subor.write_text(povodny.replace("\nbase:\n", f"\nbase:\n- {ZLY_KOD}: {{sem: 1}}\n", 1), encoding="utf-8")
    vlozeny = subor.read_text(encoding="utf-8")
    at = AppTest.from_file(str(koren / "main.py"), default_timeout=120)

    def spusti():
        at.session_state["hlavne_zalozky"] = "Kontrola"
        at.run()
        if at.exception:
            raise AssertionError(f"vynimka: {at.exception[0].value}")

    def vysledok():
        return at.session_state["kontrola_vysledky"][nazov]

    def index(zoznam, text):
        return next(i for i, z in enumerate(zoznam) if text in z)

    spusti()
    at.multiselect(key="kontrola_subory").set_value([subor])
    spusti()
    at.button(key="kontrola_spusti").click()
    spusti()
    i = index(vysledok()["obsah"], ZLY_KOD)
    at.button(key=f"kontrola_prepni::{nazov}::obsah::{i}").click()
    spusti()
    assert f"- {ZLY_KOD}: {{sem: 1, only_warning: true}}\n" in subor.read_text(encoding="utf-8"), "only warning sa nezapisalo"
    assert not any(ZLY_KOD in z for z in vysledok()["obsah"]) and any(ZLY_KOD in z for z in vysledok()["only_warning"]), \
        "po prepnuti sa subor neskontroloval znova"
    assert any(ZLY_KOD in c.value and "(only warning)" in c.value for c in at.code), "zistenie nie je medzi upozorneniami"
    j = index(vysledok()["only_warning"], ZLY_KOD)
    at.button(key=f"kontrola_prepni::{nazov}::only_warning::{j}").click()
    spusti()
    assert subor.read_text(encoding="utf-8") == vlozeny, "prepnutie spat nevratilo subor"
    assert any(ZLY_KOD in z for z in vysledok()["obsah"]), "po prepnuti spat to nie je chyba"

    # chyba planu: tlacidlo pri zisteni meni zoznam v hlavicke (checkboxy celeho programu v Kontrole uz nie su)
    assert not any(c.key.startswith("kontrola_ow_programu::") for c in at.checkbox), "checkboxy celeho programu ostali"
    k = index(vysledok()["only_warning"], "SUZ")
    at.button(key=f"kontrola_prepni::{nazov}::only_warning::{k}").click()
    spusti()
    assert "\nonly_warning:" not in subor.read_text(encoding="utf-8"), "→ chyba pri SUZ nezmazalo kluc z hlavicky"
    k = index(vysledok()["obsah"], "SUZ")
    at.button(key=f"kontrola_prepni::{nazov}::obsah::{k}").click()
    spusti()
    assert subor.read_text(encoding="utf-8") == vlozeny, "tlacidlo pri chybe SUZ nevratilo hlavicku"
    subor.write_text(povodny, encoding="utf-8")

    # editor: checkboxy v hlavicke
    s = Scenar(koren, nazov)
    gen = s.stav["gen"]
    s.at.multiselect(key=f"hl::{s.subor}::{gen}::only_warning::kredity_planu").set_value(["single"])
    s._spusti()
    s.ocak["only_warning"] = ["kredity_planu:single", "suz:single"]
    s.over("only warning kredity planu v hlavicke")
    s.uloz()
    assert "only_warning: ['kredity_planu:single', 'suz:single']" in s.subor.read_text(encoding="utf-8"), \
        "hlavicka sa nezapisala"
    s._spusti()  # ulozenie skoncilo v zalozke Konverzia
    s._spusti()
    s.text, gen = s.subor.read_text(encoding="utf-8"), s.stav["gen"]
    for druh in ("kredity_planu", "suz"):
        s.at.multiselect(key=f"hl::{s.subor}::{gen}::only_warning::{druh}").set_value([])
        s._spusti()
    del s.ocak["only_warning"]
    s.over("bez only warning v hlavicke")
    s.uloz()  # chyba SUZ - ulozi sa az po potvrdeni
    assert "\nonly_warning:" not in s.subor.read_text(encoding="utf-8"), "odznacene druhy ostali v subore"
    return s


SCENARE = [s_bunky_a_presuny, s_nazvy_predmetov, s_volby, s_zatvorenie, s_hlavicka_a_zmazanie, s_rovnomenne_volby, s_single, s_specializacie,
           s_specializacie_sprava, s_zle_hodnoty, s_chyby_v_editore, s_sablony_a_hladanie, s_konverzia_zhoda, s_jazyk,
           s_hromadne_only_warning, s_only_warning, s_prepnutie_v_kontrole,
           s_nahodne]


def main() -> int:
    argumenty = [a for a in sys.argv[1:] if not a.startswith("-")]
    filter_ = argumenty[0] if argumenty else ""
    zlyhania = 0
    for scenar in SCENARE:
        if filter_ not in scenar.__name__:
            continue
        with tempfile.TemporaryDirectory() as adresar:
            koren = Path(adresar)
            for cast in ("main.py", "functions", "yaml", "subjects", "sablony_yaml", "pravidla"):
                zdroj = ZAKLAD / cast
                (shutil.copytree if zdroj.is_dir() else shutil.copy)(zdroj, koren / cast)
            try:
                vysledok = scenar(koren)
                print(f"OK    {scenar.__name__}: {scenar.__doc__.strip().splitlines()[0]}")
                if isinstance(vysledok, Scenar):
                    for riadok in vysledok.zmenene_riadky:
                        print(f"        {riadok[:150]}")
                else:
                    for riadok in vysledok:
                        print(f"        {riadok}")
            except Exception:  # noqa: BLE001
                zlyhania += 1
                print(f"CHYBA {scenar.__name__}:")
                print("        " + traceback.format_exc().strip().replace("\n", "\n        ")[-1500:])
    print(f"\nzlyhanych scenarov: {zlyhania}")
    return zlyhania


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(0 if main() == 0 else 1)
