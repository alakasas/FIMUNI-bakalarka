"""JSON -> YAML -> JSON: overi, ze z katalogu vznikne YAML, z ktoreho je ten isty katalog.

Prevod katalogu na YAML nie je jednoznacny, nema sa teda s cim porovnavat text —
meritkom je, ze `yaml_to_json` nad vygenerovanym YAMLom da **ten isty katalog**,
z ktoreho YAML vznikol (na poradi poloziek pod tym istym uzlom nezalezi, ako
v `tests/compare.py`).

Testuje sa v troch castiach:

1. **referencne katalogy** (`support_jsons/`) — ozajstne vstupy; sem patria aj 4 akceptovane
   odchylky (specializacia doplnena do zoznamu, aby sa zachoval jej plan)
2. **katalogy, ktore vyrobil generator** z `yaml/` — tie su v obraze generatora,
   takze tu musi byt zhoda uplna, bez vynimiek
3. **umele katalogy** na zapisy, ktore v referenciach nie su (zmesane kredity,
   volba v plane specializacie so `SKIPBASE`, zaznam planu, ktory sa zapisat neda)

Navyse sa pri kazdom YAMLe kontroluje, ze prejde `kontrola_struktury` — tou istou
kontrolou, ktoru vola editor a CI.

    python tests/test_json_to_yaml.py          # suhrn
    python tests/test_json_to_yaml.py -v       # aj zoznam jednotlivych rozdielov

YAMLy z 1. casti zostanu v `generated_yamls/` (gitignore), aby sa dali pozriet.
"""

import json
import sys
import tempfile
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from compare import normalizuj, rozdiely
from functions.json_to_yaml import json_to_yaml
from functions.yaml_to_json import yaml_to_json
from functions.kontroly import kontrola_struktury

ZAKLAD = Path(__file__).resolve().parent.parent
REFERENCIE = ZAKLAD / "support_jsons"
YAMLY = ZAKLAD / "yaml"
VYGENEROVANE_YAMLY = ZAKLAD / "generated_yamls"

# Referencia ma `plan` pre specializaciu, ktora nie je v zozname (`variants`,
# `specializations`) - taky katalog nevyrobi ziadny YAML, lebo generator dava `plan` len
# specializaciam zo zoznamu a zoznam kopiruje do katalogu nezmeneny. Prevod radsej doplni
# zoznam (`_doplni_zoznam`), takze plan je cely a odchylkou je jedno slovo v zozname.
# Su to tie iste 4 programy, ktore vypisuje `run_tests.py`.
AKCEPTOVANE = {
    "bc_ucit_cz": ['/variants: NAVYSE "major"'],
    "nmgr_ucit_cz": ['/variants: NAVYSE "major"'],
    "nmgr_pskb_en": ['/specializations: NAVYSE "net"'],
    "nmgr_tei_cz": ['/specializations: NAVYSE "alg"'],
}


# ------------------------------------------------------------ umele katalogy

def _hlavicka(**kluce) -> dict:
    program = {"nameCZ": "T", "nameEN": "T", "trace_status": "ready", "type": "bc",
               "garantuco": "1", "garant": "G", "lang": "CZ", "reqs": ["TXT"]}
    program.update(kluce)
    return program


def _popis(nazov: str) -> dict:
    return {"nameCZ": nazov, "nameEN": nazov, "descCZ": "", "descEN": ""}


# nazov -> (katalog, kolko hlasok a kolko rozdielov sa ocakava)
UMELE = {
    # cast vyskytov ma kredity, cast nie - jeden zapis `sem:` bez predpony to neunesie
    "zmesane_kredity": (_hlavicka(
        focs=["a", "b"], base=[{"code": "X"}], choices={},
        spec={"a": dict(_popis("A"), base=[{"code": "X"}],
                        plan={"1": [{"code": "X"}], "2": [{"code": "X", "credits": 3}]}),
              "b": dict(_popis("B"), base=[],
                        plan={"1": [{"code": "X"}], "2": [{"code": "X", "credits": 3}]})}), 0, 0),
    # volba je v plane specializacie so SKIPBASE, pricom na nu odkazuje `base` programu:
    # definicia musi stat v bloku tej specializacie a do `base` ide odkaz
    "volba_v_skipbase": (_hlavicka(
        focs=["a", "b"], base=[{"code": "X"}, {"code": "Y"}, {"code": "Z"}, {"choice": "c"}],
        choices={"c": {"type": "1:0", "list": ["Q"], "refnCZ": "C", "refnEN": "C"}},
        spec={"a": dict(_popis("A"), base=[], plan={"1": [{"code": "X"}, {"code": "Y"}, {"code": "Z"}]}),
              "b": dict(_popis("B"), base=[], plan={"3": [{"choice": "c"}]})}), 0, 0),
    # text s kreditmi a predmet zo zoznamu volby, ktory do planu posiela aj `completion`
    "kredity_poloziek": (_hlavicka(
        focs=["a"], base=[{"textCZ": "t", "textEN": "t", "credits": 30}],
        choices={"c": {"type": "1:0", "list": [{"code": "Q", "completion": "zk", "credits": 4}],
                       "refnCZ": "C", "refnEN": "C"}},
        spec={"a": dict(_popis("A"), base=[{"textCZ": "t", "textEN": "t", "credits": 30}, {"choice": "c"}],
                        plan={"3": [{"textCZ": "t", "textEN": "t", "credits": 30},
                                    {"code": "Q", "completion": "zk", "credits": 4}],
                              "4": [{"code": "Q", "completion": "zk", "credits": 9}]})}), 0, 0),
    # `completion` v plane vie vyrobit len predmet zo zoznamu volby; taky tu nie je,
    # zaznam sa teda zapisat neda a prevod to ma povedat
    "nezapisatelny_zaznam": (_hlavicka(
        focs=["a"], base=[{"code": "X"}], choices={},
        spec={"a": dict(_popis("A"), base=[{"code": "X"}],
                        plan={"1": [{"code": "X", "completion": "zk"}]})}), 1, 1),
}


# ------------------------------------------------------------ jedno porovnanie

def _tam_a_spat(katalog_subor: Path, yaml_subor: Path, spat: Path, nazov: str, podrobne: bool):
    """Katalog -> YAML -> katalog. -> (neocakavane rozdiely, akceptovane rozdiely, hlasky)."""
    yaml_subor.unlink(missing_ok=True)
    try:
        hlasky = [f"NEZAPISATELNE {h}" for h in json_to_yaml(katalog_subor, yaml_subor)]
        yaml_to_json(yaml_subor, spat)
    except Exception:
        return [f"ZLYHALO - {traceback.format_exc().strip().splitlines()[-1]}"], [], []

    hlasky += [f"KONTROLA {z}" for z in kontrola_struktury(yaml_subor.read_text(encoding="utf-8"))]
    zoznam = rozdiely(normalizuj(json.loads(katalog_subor.read_text(encoding="utf-8"))),
                      normalizuj(json.loads(spat.read_text(encoding="utf-8"))))
    cesty = AKCEPTOVANE.get(nazov, [])
    zle = [r for r in zoznam if not any(r.startswith(c) for c in cesty)]
    if podrobne:
        for riadok in hlasky:
            print("    ", riadok)
        for riadok in zoznam:
            print("     " if riadok in zle else "   ~ ", riadok)
    return zle, [r for r in zoznam if r not in zle], hlasky


def _cast(nazov_casti: str, vstupy: list, podrobne: bool) -> int:
    """`vstupy` su (nazov, katalog, kolko hlasok a rozdielov sa ocakava, kam s YAMLom).

    -> pocet rozdielov a hlasok, ktore sa necakali (0 = cast presla).
    """
    print(f"=== {nazov_casti} ===")
    neocakavane = 0
    with tempfile.TemporaryDirectory() as adresar:
        for nazov, katalog, ocakavane_hlasky, ocakavane_rozdiely, yaml_subor in vstupy:
            vstup = Path(adresar) / f"{nazov}.json"
            vstup.write_text(json.dumps(katalog, ensure_ascii=False, indent=4), encoding="utf-8")
            zle, akceptovane, hlasky = _tam_a_spat(vstup, yaml_subor, Path(adresar) / f"{nazov}.spat.json",
                                                   nazov, podrobne)
            navyse = len(hlasky) - ocakavane_hlasky
            neocakavane += abs(len(zle) - ocakavane_rozdiely) + abs(navyse)
            stav = f"{len(zle)} rozdielov" + (f" (ocakavanych {ocakavane_rozdiely})"
                                              if ocakavane_rozdiely or len(zle) != ocakavane_rozdiely else "")
            if akceptovane:
                stav += f" (+{len(akceptovane)} akceptovanych)"
            if hlasky:
                stav += f", {len(hlasky)} hlasok" + (f" (ocakavanych {ocakavane_hlasky})" if navyse else "")
            elif ocakavane_hlasky:
                stav += f", 0 hlasok (ocakavanych {ocakavane_hlasky})"
            print(f"    {nazov}: {stav}")
    return neocakavane


def preved_a_porovnaj(podrobne: bool = True) -> int:
    VYGENEROVANE_YAMLY.mkdir(parents=True, exist_ok=True)

    referencne = [(r.stem, json.loads(r.read_text(encoding="utf-8")), 0, 0,
                   VYGENEROVANE_YAMLY / r.with_suffix(".yaml").name)
                  for r in sorted(REFERENCIE.glob("*.json"))]
    neocakavane = _cast("referencne katalogy (support_jsons)", referencne, podrobne)

    with tempfile.TemporaryDirectory() as adresar:
        vygenerovane = []
        for yaml_subor in sorted(YAMLY.rglob("*.yaml")):
            katalog = Path(adresar) / f"{yaml_subor.stem}.json"
            yaml_to_json(yaml_subor, katalog)
            vygenerovane.append((yaml_subor.stem, json.loads(katalog.read_text(encoding="utf-8")), 0, 0,
                                 Path(adresar) / f"{yaml_subor.stem}.yaml"))
        neocakavane += _cast("katalogy vyrobene generatorom (yaml)", vygenerovane, podrobne)

        umele = [(nazov, katalog, hlasky, rozdielov, Path(adresar) / f"{nazov}.yaml")
                 for nazov, (katalog, hlasky, rozdielov) in UMELE.items()]
        neocakavane += _cast("umele katalogy", umele, podrobne)

    print(f"\n{'=' * 40}")
    print(f"neocakavane rozdiely a hlasky: {neocakavane}")
    print(f"YAMLy z referencnych katalogov su v {VYGENEROVANE_YAMLY}")
    return neocakavane


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(0 if preved_a_porovnaj("-v" in sys.argv) == 0 else 1)
