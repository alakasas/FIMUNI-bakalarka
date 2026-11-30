"""Streamlit vs. pipeline: vsetko, co aplikacia hlasi ako chybu, musi zhodit pipeline (a naopak).

`python tests/test_streamlit_ci.py [pocet] [seed]`

Na skutocnych YAMLoch porovna zalozku Kontrola s CI a na nahodnych upravach (funkcie z test_ulozenie
+ zle hodnoty, neexistujuce / nevypisovane kody, only_warning, len do rozvrhu) editor - priebezny panel,
dialog pri ulozeni a cerveny zoznam "Nesedí s XML" pod tabulkami - s tym, co by spravili joby CI:
`viable_yaml.py` (kontrola_struktury) a potom `obsah.py <druh>` pre kazdy druh z matice v .gitlab-ci.yml.
Pravidla mimo textu suboru (rovnaky nazov suboru, matica CI) testuje `test_only_warning.test_ci`.
"""
import copy
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tests"))
sys.stdout.reconfigure(encoding="utf-8")
import logging
logging.disable(logging.WARNING)  # streamlit mimo runtime (cache) vypisuje varovania uz pri importe
import yaml
from functions import editor_yaml
from functions.editor_predmety import predmety_bloku, do_riadku, obsahy_volieb, zjednot_volby
from functions.kontroly import (kontrola_struktury, kontrola_obsahu, nacitaj_xml, ine_programy, suhrny_garantov,
                                DRUHY_OBSAHU)
from functions.ulozenie import uprav_text, NepodporovanaZmena
from functions.yaml_to_json import rozober, SKIPBASE
from functions.zalozka_kontrola import skontroluj_subor
import test_ulozenie as tu

slovniky = nacitaj_xml()
editor_yaml._slovniky = lambda: slovniky
CI = yaml.safe_load((ROOT / ".gitlab-ci.yml").read_text(encoding="utf-8"))
MATICA = [druh for riadok in CI["content-check"]["parallel"]["matrix"] for druh in riadok["DRUH"]]


def pipeline(text, ine=None):
    """chyby, ktore zhodia pipeline (validate, potom joby content z matice); `ine` = ostatne programy ako v obsah.py"""
    s = kontrola_struktury(text)
    if s:
        return list(s)
    prog = yaml.safe_load(text)
    return [c for druh in MATICA for c in kontrola_obsahu(prog, slovniky, ine) if c.druh == druh]


def cervene_riadky(program):
    """(kod, problem) - cerveny zoznam 'Nesedi s XML' pod tabulkami editora"""
    out = []
    def zoznam(z, volba_ow=False):
        for _, p in predmety_bloku(z):
            r = do_riadku(p)
            if not r["kod"].strip() or volba_ow or r.get("only_warning"):
                continue
            out.extend((r["kod"].strip(), t) for t in editor_yaml._problemy_riadku(r["kod"], r, slovniky,
                                                                                       program.get("type")))
        for p in z or []:
            if p != SKIPBASE and rozober(p)[0] == "volba":
                u = rozober(p)[2]
                zoznam(u.get("list"), bool(u.get("only_warning")))
    for blok in ["base"] + list(program.get("spec") or {}):
        zoznam(program.get(blok))
    return out


KODY = ["IB000", "PV233", "NEEXISTUJE1", "XYZ:AB1", "PB152cv", "IV029", "MA010", "IA014", "*:CORE*"]


def zla_uprava(program, rnd, stav):
    bloky = [b for b in ["base"] + list(program.get("spec") or {}) if program.get(b)]
    if not bloky:
        return None
    blok = rnd.choice(bloky)
    zoznam = program[blok]
    i = rnd.randrange(len(zoznam))
    p = zoznam[i]
    if p == SKIPBASE:
        return None
    druh, nazov, udaje = rozober(p)
    co = rnd.choice(["kod", "completion", "sem", "only", "nobase", "volba_ow", "credits"])
    if co == "kod":
        zoznam.insert(i, {rnd.choice(KODY): {"sem": rnd.randint(1, 4)} if rnd.random() < .5 else {}})
    elif druh in ("predmet", "volba"):
        udaje = dict(udaje)
        if co == "completion": udaje["completion"] = rnd.choice(["asdf", "zk", "k", "z", "SZk", ""])
        elif co == "sem": udaje["sem"] = rnd.choice([1, 2, 3, "1,2", "2/5", 7, "x", "nikto:1"])
        elif co == "only": udaje["only_warning"] = rnd.choice([True, False])
        elif co == "nobase": udaje["nobase"] = True; udaje.pop("sem", None)
        elif co == "credits": udaje["credits"] = rnd.choice([3, "abc", 4.5])
        elif co == "volba_ow" and druh == "volba": udaje["only_warning"] = True
        zoznam[i] = {nazov: udaje}
    else:
        return None
    return f"{blok}[{i}] {co}"


UPRAVY = tu.UPRAVY + [zla_uprava] * 8


def main():
    pocet = int(sys.argv[1]) if len(sys.argv) > 1 else 500
    rnd = random.Random(int(sys.argv[2]) if len(sys.argv) > 2 else 0)
    subory = sorted((ROOT / "yaml").rglob("*.yaml"))
    texty = {s: s.read_text(encoding="utf-8") for s in subory}
    suhrny = suhrny_garantov(subory)
    ine = {s: ine_programy(subory, okrem=s, suhrny=suhrny) for s in subory}
    nesedi, statistika = [], {"st_chyba": 0, "pipeline_chyba": 0, "ok": 0, "nezapisatelne": 0}
    # 0) nezmenene subory: zalozka Kontrola vs pipeline
    for s in subory:
        v = skontroluj_subor(s, slovniky, ine=ine[s])
        st_chyby = set(v["struktura"]) | set(v["obsah"])
        pl = set(pipeline(texty[s], ine[s]))
        if st_chyby != pl:
            nesedi.append(("Kontrola", s.name, [], sorted(st_chyby ^ pl)[:3]))
    for c in range(pocet):
        s = rnd.choice(subory)
        povodny = yaml.safe_load(texty[s])
        novy = copy.deepcopy(povodny)
        stav = {"premenovania": {}, "povodny": povodny, "volby": obsahy_volieb(povodny)}
        kroky = []
        for _ in range(rnd.randint(1, 4)):
            for _p in range(10):
                try:
                    popis = rnd.choice(UPRAVY)(novy, rnd, stav)
                except Exception:
                    popis = None
                if popis:
                    kroky.append(popis); break
            zjednot_volby(novy, stav["volby"])
        try:
            text = uprav_text(texty[s], povodny, novy, stav["premenovania"])
        except (NepodporovanaZmena, AssertionError):
            statistika["nezapisatelne"] += 1
            continue
        pl = pipeline(text, ine[s])
        panel, _ = editor_yaml._aktualne_zistenia(novy, ine[s])              # priebezny panel
        ulozenie = list(kontrola_struktury(text)) or list(kontrola_obsahu(novy, slovniky, ine[s]))  # dialog pri ulozeni
        riadky = [] if kontrola_struktury(text) else cervene_riadky(novy)
        st_chyby = set(panel) | set(ulozenie)
        problem = sorted(st_chyby - set(pl))
        for kod, t in riadky:
            if not any(kod in x and t in x for x in pl):
                problem.append(f"riadok {kod}: {t}")
        if (st_chyby or riadky) and not pl:
            problem.append("Streamlit hlasi chybu, pipeline prejde")
        if pl and not st_chyby:
            problem.append("pipeline zlyha, Streamlit chybu nehlasi")
        if problem:
            nesedi.append(("editor", s.name, kroky, problem[:3]))
        statistika["st_chyba" if st_chyby else "ok"] += 1
        statistika["pipeline_chyba"] += bool(pl)
    if set(MATICA) != set(DRUHY_OBSAHU):
        nesedi.append(("matica CI", ".gitlab-ci.yml", [], [f"matica {MATICA} != DRUHY_OBSAHU {list(DRUHY_OBSAHU)}"]))
    print(statistika)
    print(f"NESEDI: {len(nesedi)}")
    for n in nesedi[:15]:
        print(" ", n)
    return len(nesedi)


if __name__ == "__main__":
    sys.exit(main())
