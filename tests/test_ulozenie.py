"""Nahodne upravy programov tak, ako ich robi editor YAML, a overenie ulozenia aj katalogu.

    python tests/test_ulozenie.py              # 2000 nahodnych pripadov (seed 0)
    python tests/test_ulozenie.py 5000 7       # pocet pripadov, seed
    python tests/test_ulozenie.py -v           # vypis kazdeho zlyhania aj s krokmi

Kazdy pripad vezme YAML z yamls/, urobi na nom 1-4 upravy funkciami editora
(`presun`, `z_riadku`, `pridaj_predmet`, `volba_do_polozky`, `editor_spec` ...) a overi:
  1. `uprav_text` zmenu zapise a nacitany text sa rovna upravenemu programu,
  2. kluce najvyssej urovne, ktore sa nezmenili, ostali v texte bajt po bajte,
  3. ked `kontrola_struktury` zmenu pusti (= editor ju ulozi), generator nespadne
     a katalog sa rovna `ocakavany_katalog` z tests/test_yaml_to_json.py.
Upravy davaju len hodnoty, ktore editor pripusti (napr. `sem` pre bc 1-6); zle hodnoty
skusa `test_zle_hodnoty`, kde ich ma zastavit kontrola.
"""
import copy
import random
import sys
from pathlib import Path

import yaml

ZAKLAD = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ZAKLAD))
sys.path.insert(0, str(ZAKLAD / "tests"))
from functions import editor_spec  # noqa: E402
from functions.editor_predmety import (presun, z_riadku, do_riadku, pridaj_predmet, predmety_bloku,  # noqa: E402
                                       nepredmety, volba_do_polozky, text_do_polozky, nova_polozka,
                                       nazvy_volieb, UDAJE, obsahy_volieb, zjednot_volby)
from functions.kontroly import kontrola_struktury  # noqa: E402
from functions.ulozenie import uprav_text, _najdi_kluc, NepodporovanaZmena  # noqa: E402
from functions.yaml_to_json import rozober, SKIPBASE  # noqa: E402
from test_yaml_to_json import ocakavany_katalog, vygeneruj, rozdiel  # noqa: E402

KODY = ["IB000", "PB162", "PV080", "PřF:C1170", "FSpS:p9*", "*:CORE*", "XX123", "MA010", "IA014", "SZB"]
# texty, ktore YAML lahko pochopi inak (bool, null, cislo, kluc, komentar ...)
ZLUTE_TEXTY = ["yes", "no", "on", "off", "null", "~", "true", "1e3", "0:3", "08", "3.0", "a: b", "# nie komentar",
               "- polozka", "'apostrof'", '"uvodzovky"', " medzera na zaciatku", "koniec s medzerou ",
               "riadok\ndruhy riadok", "dvojbodka:", "{flow}", "[zoznam]", "&kotva", "*odkaz", "!tag", "%", "@",
               "`", "čeština ěščřžýáíé", "Předměty s prefixem CORE", "x" * 200, "tab\tznak", "100%", "a,b"]


def _sem(program, rnd):
    """Platny `sem` pre program (semestre podla typu, predpony len existujucich specializacii)."""
    pocet = 6 if program["type"] == "bc" else 4
    zoznam = editor_spec.kluc_specializacii(program)
    specializacie = list(program.get(zoznam) or []) if zoznam else []
    s = lambda: str(rnd.randint(1, pocet))  # noqa: E731
    moznosti = [s(), int(s()), f"{s()},{s()}", f"{s()},{s()}/{rnd.randint(1, 20)},{rnd.randint(1, 20)}",
                f"{s()}/{rnd.randint(1, 20)}"]
    if specializacie:
        vybrane = rnd.sample(specializacie, min(len(specializacie), rnd.randint(1, 2)))
        moznosti.append(" ".join(f"{n}:{s()}" for n in vybrane))
    return rnd.choice(moznosti)


def _bloky(program):
    return ["base"] + list(program.get("spec") or {})


def _volby(program):
    """[(blok, pozicia, nazov)] vsetkych volieb priamo v blokoch."""
    return [(b, i, rozober(p)[1]) for b in _bloky(program) for i, p in enumerate(program.get(b) or [])
            if p != SKIPBASE and rozober(p)[0] == "volba"]


# --- upravy (kazda vrati popis alebo None, ked sa na program neda pouzit) ---

def u_presun(program, rnd, stav):
    blok = rnd.choice(_bloky(program))
    zoznam = program.get(blok) or []
    if len(zoznam) < 2:
        return None
    i, j = rnd.randrange(len(zoznam)), rnd.randrange(len(zoznam))
    program[blok] = presun(zoznam, {i: j})
    return f"presun {blok}[{i}] -> {j}"


def u_presun_vo_volbe(program, rnd, stav):
    volby = [(b, i, n) for b, i, n in _volby(program) if len(rozober(program[b][i])[2].get("list") or []) > 1]
    if not volby:
        return None
    blok, i, nazov = rnd.choice(volby)
    zoznam = program[blok][i][nazov]["list"]
    a, b = rnd.randrange(len(zoznam)), rnd.randrange(len(zoznam))
    program[blok][i][nazov]["list"] = presun(zoznam, {a: b})
    return f"presun vo volbe {nazov}[{a}] -> {b}"


def _uprav_predmet_v_zozname(zoznam, program, rnd):
    predmety = predmety_bloku(zoznam)
    if not predmety:
        return None
    pozicia, polozka = rnd.choice(predmety)
    riadok = do_riadku(polozka)
    stlpec = rnd.choice(UDAJE + ["kod"])
    hodnoty = {"p": ["Z", "P", ""], "sem": [_sem(program, rnd), ""], "credits": [str(rnd.randint(1, 20)), ""],
               "completion": ["zk", "k", "z", ""], "nobase": [True, False], "only_warning": [True, False],
               "kod": [rnd.choice(KODY)]}
    riadok[stlpec] = hodnota = rnd.choice(hodnoty[stlpec])
    zoznam[pozicia] = z_riadku(riadok, polozka)

    # zamer upravy, nezavisle od editora: zmeni sa prave tento udaj
    kod, udaje = rozober(polozka)[1], dict(rozober(polozka)[2])
    if stlpec == "kod":
        kod = hodnota
    elif stlpec in ("nobase", "only_warning"):
        udaje.pop(stlpec, None) if not hodnota else udaje.update({stlpec: True})
    elif hodnota == "":
        udaje.pop(stlpec, None)
    elif not (stlpec in udaje and str(udaje[stlpec]) == str(hodnota)):
        udaje[stlpec] = int(hodnota) if stlpec == "credits" else str(hodnota).strip()  # bunka je text
    ocakavana = {kod: udaje} if udaje else (polozka if polozka == {kod: None} else kod)
    if zoznam[pozicia] != ocakavana:
        raise ZlyZamer(f"bunka {stlpec} = {hodnota!r}: {polozka!r} -> {zoznam[pozicia]!r}, ocakavane {ocakavana!r}")
    return f"{riadok['kod']}.{stlpec} = {riadok[stlpec]!r}"


class ZlyZamer(Exception):
    """Funkcia editora urobila nieco ine, nez znamena uprava."""


def u_bunka(program, rnd, stav):
    blok = rnd.choice(_bloky(program))
    zoznam = program.get(blok) or []
    popis = _uprav_predmet_v_zozname(zoznam, program, rnd)
    return popis and f"bunka v {blok}: {popis}"


def u_bunka_vo_volbe(program, rnd, stav):
    volby = _volby(program)
    if not volby:
        return None
    blok, i, nazov = rnd.choice(volby)
    zoznam = program[blok][i][nazov].get("list") or []
    popis = _uprav_predmet_v_zozname(zoznam, program, rnd)
    return popis and f"bunka vo volbe {nazov}: {popis}"


def u_pridaj_predmet(program, rnd, stav):
    blok = rnd.choice(_bloky(program))
    kod = rnd.choice(KODY)
    if blok == "single" and not program.get("single"):
        return None  # editor zaklada blok `single` az s polozkou - to robi u_pridaj_do_noveho_bloku
    program[blok] = pridaj_predmet(program.get(blok), kod)
    return f"pridaj {kod} do {blok}"


def u_pridaj_do_noveho_bloku(program, rnd, stav):
    prazdne = [b for b in (program.get("spec") or {}) if not program.get(b)]
    if not prazdne:
        return None
    blok = rnd.choice(prazdne)
    program[blok] = pridaj_predmet(program.get(blok), rnd.choice(KODY))
    return f"pridaj predmet do prazdneho bloku {blok}"


def u_zmaz(program, rnd, stav):
    blok = rnd.choice(_bloky(program))
    zoznam = program.get(blok) or []
    if not zoznam:
        return None
    i = rnd.randrange(len(zoznam))
    polozka = zoznam.pop(i)
    if not zoznam and blok not in stav["povodny"] and blok not in stav["premenovania"].values():
        del program[blok]  # editor: blok, ktory v subore nebol, po zmazani poslednej polozky zmizne
    if rozober(polozka)[0] == "volba" and polozka != SKIPBASE:
        # editor nezmaze odkazy na zmazanu volbu - kontrola_volieb zmenu zastavi; tu nech odkazy nie su
        _zmaz_odkazy(program, rozober(polozka)[1])
    return f"zmaz {blok}[{i}]"


def _zmaz_odkazy(program, nazov):
    if any(n == nazov for _, _, n in _volby(program)):
        return  # rovnomenna volba je este inde
    for blok in _bloky(program):
        for polozka in program.get(blok) or []:
            if polozka != SKIPBASE and rozober(polozka)[0] == "volba":
                udaje = rozober(polozka)[2]
                if "list" in udaje:
                    udaje["list"] = [p for p in udaje["list"] if p != {"choice": nazov}]
        if program.get(blok) is not None:
            program[blok] = [p for p in program[blok] if p != {"choice": nazov}]


def u_pridaj_polozku(program, rnd, stav):
    blok = rnd.choice(_bloky(program))
    druh = rnd.choice(["volba", "text", "odkaz"])
    polozka = nova_polozka(druh, nazvy_volieb(program))
    volby = [n for _, _, n in _volby(program)]
    if druh == "odkaz":
        if not volby:
            return None
        polozka = {"choice": rnd.choice(volby)}  # clovek vyplni nazov existujucej volby
    elif druh == "text":
        polozka = text_do_polozky(polozka, rnd.choice(ZLUTE_TEXTY), rnd.choice(ZLUTE_TEXTY))
    if blok == "single" and not program.get("single"):
        return None
    program[blok] = (program.get(blok) or []) + [polozka]
    return f"pridaj {druh} do {blok}"


def u_skipbase(program, rnd, stav):
    bloky = [b for b in (program.get("spec") or {}) if program.get(b) and SKIPBASE not in program[b]]
    if not bloky:
        return None
    blok = rnd.choice(bloky)
    program[blok].insert(0, SKIPBASE)
    return f"SKIPBASE do {blok}"


def u_volba(program, rnd, stav):
    volby = _volby(program)
    if not volby:
        return None
    blok, i, nazov = rnd.choice(volby)
    udaje = program[blok][i][nazov]
    kluc = rnd.choice(["type", "sem", "credits", "refnCZ", "refnEN", "nobase", "only_warning", "nazov"])
    hodnoty = {"type": [f"{rnd.randint(0, 3)}:{rnd.randint(0, 12)}", ""], "sem": [_sem(program, rnd), ""],
               "credits": [str(rnd.randint(1, 12)), ""], "refnCZ": ZLUTE_TEXTY + [""],
               "refnEN": ZLUTE_TEXTY + [""], "nobase": [True, False], "only_warning": [True, False]}
    if kluc == "nazov":
        if sum(n == nazov for _, _, n in _volby(program)) > 1:
            return None  # rovnomenne volby (hwprog) by sa museli premenovat vsetky
        novy = nazov + "_x"
        if novy in nazvy_volieb(program):
            return None
        program[blok][i] = volba_do_polozky(novy, udaje, {}, udaje.get("list") or [])
        # editor premenuje len volbu; odkazy na nu musi clovek prepisat sam
        for b in _bloky(program):
            for polozka in program.get(b) or []:
                if polozka != SKIPBASE and rozober(polozka)[0] == "volba" and "list" in rozober(polozka)[2]:
                    zoz = rozober(polozka)[2]["list"]
                    zoz[:] = [{"choice": novy} if p == {"choice": nazov} else p for p in zoz]
            if program.get(b):
                program[b] = [{"choice": novy} if p == {"choice": nazov} else p for p in program[b]]
        return f"premenuj volbu {nazov} -> {novy}"
    hodnota = rnd.choice(hodnoty[kluc])
    program[blok][i] = volba_do_polozky(nazov, udaje, {kluc: hodnota}, udaje.get("list") or [])
    return f"volba {nazov}.{kluc} = {hodnota!r}"


def u_text(program, rnd, stav):
    texty = [(b, i) for b in _bloky(program) for i, p in enumerate(program.get(b) or [])
             if p != SKIPBASE and rozober(p)[0] == "text"]
    if not texty:
        return None
    blok, i = rnd.choice(texty)
    program[blok][i] = text_do_polozky(program[blok][i], rnd.choice(ZLUTE_TEXTY), rnd.choice(ZLUTE_TEXTY))
    return f"text {blok}[{i}]"


def u_hlavicka(program, rnd, stav):
    kluc = rnd.choice(["nameCZ", "nameEN", "descCZ", "gradEN", "garant", "reqs"])
    if kluc not in program:
        return None
    if kluc == "reqs":
        program[kluc] = rnd.sample(ZLUTE_TEXTY[:12], 3)
    else:
        program[kluc] = rnd.choice(ZLUTE_TEXTY)
    return f"hlavicka {kluc}"


def u_spec_premenuj(program, rnd, stav):
    spec = list(program.get("spec") or {})
    if not spec:
        return None
    stare = rnd.choice(spec)
    if stare == "single" and not editor_spec.kluc_specializacii(program):
        return None
    nove = stare + "n"
    if editor_spec.chyba_nazvu(nove, program):
        return None
    novy = editor_spec.premenuj(program, stare, nove)
    novy = dict(novy)  # funkcie editor_spec mozu vratit ten isty objekt
    program.clear()
    program.update(novy)
    editor_spec.zloz_premenovania(stav["premenovania"], stare, nove, stav["povodny"].get("spec") or {})
    return f"premenuj spec {stare} -> {nove}"


def u_spec_pridaj(program, rnd, stav):
    nazov = f"nova{rnd.randint(0, 99)}"
    if editor_spec.chyba_nazvu(nazov, program):
        return None
    spec = list(program.get("spec") or {})
    if spec and rnd.random() < 0.3:
        novy = editor_spec.pridaj(program, nazov, rodic=rnd.choice(spec))
    else:
        novy = editor_spec.pridaj(program, nazov, novy_kluc=editor_spec.kluc_specializacii(program) or "specializations")
    novy = dict(novy)  # funkcie editor_spec mozu vratit ten isty objekt
    program.clear()
    program.update(novy)
    return f"pridaj spec {nazov}"


def u_spec_zmaz(program, rnd, stav):
    spec = list(program.get("spec") or {})
    if len(spec) < 2:
        return None
    nazov = rnd.choice(spec)
    editor_spec.zmaz(program, nazov)
    editor_spec.zabudni_premenovanie(stav["premenovania"], nazov)
    return f"zmaz spec {nazov}"


def u_spec_clenstvo(program, rnd, stav):
    spec = list(program.get("spec") or {})
    kluc = editor_spec.kluc_specializacii(program)
    if not spec or not kluc:
        return None
    nazov = rnd.choice(spec)
    v_zozname = nazov not in (program.get(kluc) or [])
    editor_spec.nastav_v_zozname(program, nazov, v_zozname)
    return f"{nazov} {'do' if v_zozname else 'zo'} zoznamu {kluc}"


def u_spec_popis(program, rnd, stav):
    spec = list(program.get("spec") or {})
    if not spec:
        return None
    nazov = rnd.choice(spec)
    popis = program["spec"][nazov] if isinstance(program["spec"][nazov], dict) else {}
    kluc = rnd.choice(["nameCZ", "nameEN", "descCZ", "descEN", "recoCZ", "recoEN"])
    editor_spec.nastav_text(popis, kluc, rnd.choice(ZLUTE_TEXTY + [""]))
    if popis or program["spec"][nazov] is not None:
        program["spec"][nazov] = popis
    return f"spec {nazov}.{kluc}"


UPRAVY = [u_presun, u_presun, u_presun_vo_volbe, u_bunka, u_bunka, u_bunka_vo_volbe, u_pridaj_predmet,
          u_pridaj_do_noveho_bloku, u_zmaz, u_pridaj_polozku, u_skipbase, u_volba, u_volba, u_text, u_hlavicka,
          u_spec_premenuj, u_spec_pridaj, u_spec_zmaz, u_spec_clenstvo, u_spec_popis]


def over(text, povodny, novy, premenovania):
    """-> (problem alebo None, kontrola struktury pustila zmenu)."""
    try:
        vysledok = uprav_text(text, povodny, novy, premenovania)
    except NepodporovanaZmena as e:
        return f"NepodporovanaZmena: {e}", False
    except AssertionError as e:
        return f"AssertionError: {e}", False
    if yaml.safe_load(vysledok) != novy:
        return "ulozeny text sa nerovna upravenemu programu", False

    # nezmenene kluce najvyssej urovne (okrem premenovanych) musia ostat v texte bajt po bajte
    stare_riadky, nove_riadky = text.split("\n"), vysledok.split("\n")
    premenovane = set(premenovania or {}) | set((premenovania or {}).values())
    for kluc in povodny:
        if kluc in novy and povodny[kluc] == novy[kluc] and kluc not in premenovane and kluc != "spec":
            z1, k1 = _najdi_kluc(stare_riadky, kluc)
            z2, k2 = _najdi_kluc(nove_riadky, kluc)
            if z1 is None:
                continue
            a = [r for r in stare_riadky[z1:k1]]
            b = [r for r in nove_riadky[z2:k2]] if z2 is not None else None
            # koncove prazdne riadky / komentare patria k dalsiemu klucu a mozu sa posunut
            while a and (not a[-1].strip() or a[-1].lstrip().startswith("#")):
                a.pop()
            while b and (not b[-1].strip() or b[-1].lstrip().startswith("#")):
                b.pop()
            if a != b:
                return f"nezmeneny kluc `{kluc}` sa v texte zmenil", False

    chyby = kontrola_struktury(vysledok)
    if chyby:
        return None, False
    try:
        katalog = vygeneruj(novy)
    except Exception as e:  # noqa: BLE001
        return f"generator spadol, hoci kontrola presla: {type(e).__name__}: {e}", True
    try:
        ocakavany = ocakavany_katalog(novy)
    except Exception as e:  # noqa: BLE001
        return f"referencna implementacia spadla: {type(e).__name__}: {e}", True
    r = rozdiel(ocakavany, katalog)
    return (f"katalog nesedi: {r}" if r else None), True


# zle hodnoty, ktore sa daju do editora napisat; kontrola_struktury ich musi zastavit
ZLE_SEM = ["7", 7, "0", "5, 6", "5,6/14", "5/14,6", "x", "5/abc", "nikto:2", "uni:", "3/", "", "5,,6", "uni:2  major:3"]
ZLE_INE = [("type", "abc"), ("type", "1"), ("type", "1:x"), ("credits", "abc"), ("credits", "4.5"),
           ("p", "X"), ("p", "z")]


def test_zle_hodnoty() -> int:
    """Kazda zla hodnota v predmete / volbe musi zastavit ulozenie (a generator nesmie ticho prejst)."""
    subor = ZAKLAD / "yamls" / "bc" / "bc_inf_cz.yaml"
    text = subor.read_text(encoding="utf-8")
    povodny = yaml.safe_load(text)
    zlyhania = 0
    pripady = [("sem", s) for s in ZLE_SEM] + ZLE_INE
    for kluc, hodnota in pripady:
        for ciel in ("predmet", "volba", "predmet vo volbe"):
            if (ciel == "volba" and kluc == "p") or (ciel != "volba" and kluc == "type"):
                continue
            novy = copy.deepcopy(povodny)
            if ciel == "predmet":
                i, polozka = predmety_bloku(novy["base"])[0]
                riadok = do_riadku(polozka)
                riadok[kluc] = hodnota
                novy["base"][i] = z_riadku(riadok, polozka)
                if hodnota == "" and kluc == "sem":
                    continue  # prazdna bunka = bez `sem`, to je v poriadku
            else:
                b, i, nazov = _volby(novy)[0]
                udaje = novy[b][i][nazov]
                if ciel == "volba":
                    if hodnota == "":
                        continue
                    udaje[kluc] = hodnota
                else:
                    zoznam = udaje["list"]
                    j, polozka = predmety_bloku(zoznam)[0]
                    riadok = do_riadku(polozka)
                    riadok[kluc] = hodnota
                    if hodnota == "":
                        continue
                    zoznam[j] = z_riadku(riadok, polozka)
            vysledok = uprav_text(text, povodny, novy)
            chyby = kontrola_struktury(vysledok)
            if not chyby:
                zlyhania += 1
                print(f"  NEZASTAVENE: {ciel} {kluc} = {hodnota!r}")
    print(f"zle hodnoty: {len(pripady)} hodnot, nezastavenych {zlyhania}")
    return zlyhania


def main() -> int:
    argumenty = [a for a in sys.argv[1:] if not a.startswith("-")]
    pocet = int(argumenty[0]) if argumenty else 2000
    rnd = random.Random(int(argumenty[1]) if len(argumenty) > 1 else 0)
    podrobne = "-v" in sys.argv

    subory = sorted((ZAKLAD / "yamls").rglob("*.yaml"))
    texty = {s: s.read_text(encoding="utf-8") for s in subory}
    problemy, pustene, zastavene = {}, 0, {}
    for cislo in range(pocet):
        subor = rnd.choice(subory)
        povodny = yaml.safe_load(texty[subor])
        novy = copy.deepcopy(povodny)
        stav = {"premenovania": {}, "povodny": povodny, "volby": obsahy_volieb(povodny)}
        kroky = []
        for _ in range(rnd.randint(1, 4)):
            for _pokus in range(10):
                try:
                    popis = rnd.choice(UPRAVY)(novy, rnd, stav)
                except ZlyZamer as e:
                    problemy.setdefault(f"zly zamer: {str(e)[:40]}", []).append((cislo, subor.name, kroky, str(e)))
                    popis = None
                    break
                if popis:
                    kroky.append(popis)
                    break
            zjednot_volby(novy, stav["volby"])  # to robi editor po kazdom behu
        problem, presla = over(texty[subor], povodny, novy, stav["premenovania"])
        pustene += presla
        if not presla and not problem:
            for chyba in kontrola_struktury(uprav_text(texty[subor], povodny, novy, stav["premenovania"])):
                zastavene.setdefault(chyba.split("'")[0], []).append((subor.name, kroky))
        if problem:
            kluc = problem.split(":")[0] + ":" + problem.split(":")[1][:60] if ":" in problem else problem
            problemy.setdefault(kluc, []).append((cislo, subor.name, kroky, problem))

    print(f"pripadov: {pocet}, kontrola pustila: {pustene}, zastavila: {sum(map(len, zastavene.values()))}")
    for chyba, vyskyty in sorted(zastavene.items(), key=lambda x: -len(x[1])):
        print(f"  zastavene {len(vyskyty)}x: {chyba}  napr. {vyskyty[0][0]}: {vyskyty[0][1]}")
    print(f"\nPROBLEMY: {sum(map(len, problemy.values()))}")
    for kluc, vyskyty in problemy.items():
        cislo, nazov, kroky, problem = vyskyty[0]
        print(f"- {len(vyskyty)}x {problem[:300]}\n    napr. #{cislo} {nazov}: {kroky}")
        if podrobne:
            for c, n, k, p in vyskyty[1:6]:
                print(f"    #{c} {n}: {k} -> {p[:200]}")
    print()
    return sum(map(len, problemy.values())) + test_zle_hodnoty()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(0 if main() == 0 else 1)
