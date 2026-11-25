"""Preklady rozhrania: kazdy text v kode ma cesky aj anglicky preklad a ziadny text nie je mimo prekladov.

`python tests/test_preklady.py`

1. texty v `t("...")` / `sprava("...")` a nepriamo prekladane konstanty == kluce v `functions/preklady.py`,
   parametre v prekladoch su rovnake ako v originali,
2. popisy prvkov streamlitu (`st.button("...")`, `help=`) nie su v kode natvrdo,
3. zistenia kontrol sa daju vypisat v kazdom jazyku (`preloz`), mimo aplikacie ostavaju slovensky.
"""
import ast
import copy
import string
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")
import logging
logging.disable(logging.WARNING)
import yaml
from functions import editor_prvky, jazyk, zalozka_kontrola
from functions.jazyk import JAZYKY, preloz, sprava, spoj, t
from functions.kontroly import (DRUHY_OBSAHU, DRUHY_STRUKTURY, DRUHY_UPOZORNENI, Zistenie, kontrola_obsahu,
                                kontrola_struktury, kontrola_upozorneni, nacitaj_xml)
from functions.preklady import PREKLADY
from functions.zalozka_novy import ZALOZKY

# texty, ktore sa prekladaju cez premennu (`t(popis)`); `main.py` sa neda importovat (spustil by aplikaciu)
NEPRIAME = {*DRUHY_STRUKTURY.values(), *DRUHY_OBSAHU.values(), *DRUHY_UPOZORNENI.values(), *ZALOZKY,
            editor_prvky.POPIS_NOBASE, editor_prvky.POPIS_ONLY_WARNING, zalozka_kontrola.POPIS_ONLY_WARNING,
            "Spoločné a samostatné", "Najpodobnejší priechod"}
# moduly aplikacie; ostatne vo `functions/` nepouziva
MODULY = [ROOT / "main.py", *(ROOT / "functions" / f"{nazov}.py" for nazov in (
    "editor_predmety", "editor_prvky", "editor_spec", "editor_yaml", "json_to_yaml", "kontroly", "oznacenie",
    "porovnanie", "ulozenie", "yaml_to_json", "zalozka_hladanie", "zalozka_kontrola",
    "zalozka_konverzia", "zalozka_novy", "zalozka_porovnanie"))]
# prvky, ktorych prvy argument (a `help`, `placeholder`, `label`) je text pre cloveka
PRVKY = {"button", "caption", "checkbox", "code", "error", "expander", "info", "markdown", "metric", "multiselect",
         "number_input", "popover", "radio", "selectbox", "subheader", "success", "text", "text_area", "text_input",
         "toast", "warning", "write", "title", "header", "TextColumn", "CheckboxColumn", "NumberColumn", "SelectboxColumn"}
# rovnake v kazdom jazyku: kluce a znacky z YAMLu
NEPREKLADANE = {"YAML", "SKIPBASE", "p", "sem", "credits", "refnCZ", "refnEN", "textCZ", "textEN", "only warning", "red",
                "orange"}
chyby = []


def over(podmienka, popis):
    print(("ok    " if podmienka else "CHYBA ") + popis)
    if not podmienka:
        chyby.append(popis)


def parametre(text):
    return sorted({(nazov, konverzia) for _, nazov, _, konverzia in string.Formatter().parse(text) if nazov is not None},
                  key=str)


def bez_parametrov(text):
    return "".join(cast for cast, *_ in string.Formatter().parse(text))


def ma_slova(text):
    return any(znak.isalpha() for znak in text)


def texty_v_kode():
    texty, dynamicke = set(), []
    for modul in MODULY:
        for uzol in ast.walk(ast.parse(modul.read_text(encoding="utf-8"))):
            if not (isinstance(uzol, ast.Call) and isinstance(uzol.func, ast.Name) and uzol.func.id in ("t", "sprava")):
                continue
            prvy = uzol.args[0]
            if isinstance(prvy, ast.Constant):
                texty.add(prvy.value)
                zadane = {k.arg for k in uzol.keywords}
                if zadane != {nazov for nazov, _ in parametre(prvy.value)}:
                    dynamicke.append(f"{modul.name}:{uzol.lineno}: parametre nesedia s textom {prvy.value!r}")
            elif not isinstance(prvy, ast.Name):
                dynamicke.append(f"{modul.name}:{uzol.lineno}: {ast.unparse(uzol)}")
    return texty, dynamicke


def natvrdo():
    """Texty v prvkoch streamlitu, ktore nejdu cez `t`."""
    def volne(uzol):
        """Doslovne texty vo vyraze; do volani (`t(...)`, `.get(...)`), indexov a porovnani sa nevnara."""
        if isinstance(uzol, ast.Constant):
            return [uzol.value] if isinstance(uzol.value, str) else []
        if isinstance(uzol, ast.JoinedStr):
            return [x for v in uzol.values for x in volne(v.value if isinstance(v, ast.FormattedValue) else v)]
        if isinstance(uzol, ast.BinOp):
            return volne(uzol.left) + volne(uzol.right)
        if isinstance(uzol, ast.IfExp):
            return volne(uzol.body) + volne(uzol.orelse)
        return []

    najdene = []
    for modul in MODULY:
        for uzol in ast.walk(ast.parse(modul.read_text(encoding="utf-8"))):
            if not (isinstance(uzol, ast.Call) and isinstance(uzol.func, ast.Attribute) and uzol.func.attr in PRVKY):
                continue
            argumenty = uzol.args[:1] + [k.value for k in uzol.keywords if k.arg in ("help", "placeholder", "label")]
            najdene += [f"{modul.name}:{uzol.lineno}: {text!r}" for a in argumenty for text in volne(a)
                        if ma_slova(text) and text.strip() not in NEPREKLADANE]
    return najdene


def test_uplnost():
    texty, dynamicke = texty_v_kode()
    over(not dynamicke, f"t() / sprava() dostavaju doslovny text a spravne parametre {dynamicke}")
    potrebne = {x for x in texty | NEPRIAME if ma_slova(bez_parametrov(x))}
    over(not potrebne - set(PREKLADY), f"kazdy text ma preklad {sorted(potrebne - set(PREKLADY))}")
    over(not set(PREKLADY) - potrebne, f"ziadny preklad nie je navyse {sorted(set(PREKLADY) - potrebne)}")
    zle = [(text, kod) for text, preklady in PREKLADY.items() for kod in JAZYKY
           if not preklady.get(kod) or parametre(preklady[kod]) != parametre(text)
           or (text[:1] == " ") != (preklady[kod][:1] == " ") or (text[-1:] == " ") != (preklady[kod][-1:] == " ")]
    over(not zle, f"preklady su neprazdne, s rovnakymi parametrami a okrajovymi medzerami {zle}")
    anglicke = [p["en"] for p in PREKLADY.values() if set(p["en"].lower().replace("jednou ročně", "")) & set("áäčďéíĺľňóôŕšťúýžěřů")]
    over(not anglicke, f"anglicke preklady su bez diakritiky {anglicke}")
    slovenske = [p["cs"] for p in PREKLADY.values() if set(p["cs"].lower()) & set("ľĺŕôä")]
    over(not slovenske, f"ceske preklady su bez slovenskych pismen {slovenske}")
    over(not natvrdo(), f"popisy prvkov nie su v kode natvrdo {natvrdo()}")


def test_prepinanie():
    over(t("Uložiť") == "Uložiť", "mimo aplikacie (CI, skripty) ostava slovencina")
    vnorena = sprava("{miesto}: {problem}", miesto="base/IB000", problem=sprava(
        "sem {sem} nesedí: predmet je {pravidelnost} v období {obdobie} ({parita} semestre)", sem="2", parita=sprava("nepárne"),
        pravidelnost=sprava("jednou ročně (neuvedené)"), obdobie="podzim"))
    over(preloz(vnorena, "en") == "base/IB000: sem 2 does not match: the course is offered jednou ročně (not specified) "
         "in podzim (odd semesters)", f"vnorena sprava sa prelozi cela: {preloz(vnorena, 'en')}")
    over(preloz(spoj(sprava(" alebo "), ["jaro 2026", "jaro 2027"]), "cs") == "jaro 2026 nebo jaro 2027", "spoj prelozi oddelovac")
    over(preloz("obycajny {text}", "en") == "obycajny {text}", "obycajny text so zatvorkami ostane, ako je")
    over(t("CHYBA: {chyba}", chyba="{x} {}") == "CHYBA: {x} {}", "zatvorky v hodnote parametra sa nedosadzuju")
    z = Zistenie(sprava("focs tvoria kruh: {kruh}", kruh="a -> b"), "focs_kruh", True, ("base", 1))
    kopia = copy.deepcopy(z)
    over((kopia.druh, kopia.only_warning, kopia.polozka, preloz(kopia, "en")) == ("focs_kruh", True, ("base", 1),
         "focs form a cycle: a -> b") and kopia == z, "kopia zistenia si drzi vlastnosti aj sablonu")
    jazyk.nastav_zdroj(lambda: "en")
    over(t("Uložiť") == "Save" and preloz(z) == "focs form a cycle: a -> b", "aktualny jazyk urcuje nastaveny zdroj")
    jazyk.nastav_zdroj(lambda: jazyk.ZDROJOVY)


def test_zistenia():
    """Zistenia vsetkych druhov na pokazenom programe: v inom jazyku rovnaka vec (druh, polozka), iny text."""
    slovniky = nacitaj_xml()
    program = {"nameCZ": "x", "type": "bc", "specializations": ["a", "chyba"], "spec": {"a": {"focs": ["a", "nema"]}}, "base": [
        {"IB000": {"sem": "a:1 b:2", "credits": "styri", "p": "X"}}, {"IB002": {"sem": "1/2,3"}}, {"IB003": {"sem": 9}},
        {"v": {"type": "zle", "list": [{"choice": "nikde"}, "IB000"]}}, {"v": {"type": "1:0", "list": []}}, {"": {}}],
        "a": [{"IB000": {"sem": "1/x"}}, {"IB002": {"sem": [1]}}, {"IB005": {"sem": "a:1:2"}}]}
    obsah = {"nameCZ": "x", "type": "bc", "spec": {}, "base": [
        {"IB000": {"completion": "asdf", "credits": 99, "sem": 2}}, "NEEXISTUJE1", "XYZ:AB1", {"IB002": {"nobase": True}},
        {"v": {"type": "1:0", "list": [], "nobase": True}}, {"textCZ": "abc", "textEN": "abc", "nobase": True}]}
    zistenia = (kontrola_struktury(yaml.safe_dump(program)) + kontrola_struktury("- a") + kontrola_obsahu(obsah, slovniky)
                + kontrola_upozorneni(obsah, slovniky))
    druhy = {z.druh for z in zistenia}
    over({"sem", "credits", "p", "odkaz", "volba_obsah", "type_volby", "spec_popis", "focs_kruh", "kod", "yaml", "ukoncenie",
          "neexistuje", "slovnik", "rozvrh", "ine_kredity"} <= druhy, f"program ma zistenia roznych druhov: {sorted(druhy)}")
    for kod in JAZYKY:
        rovnake = [z for z in zistenia if preloz(z, kod) == z]
        over(not rovnake, f"{kod}: kazde zistenie je prelozene {rovnake}")
    over(all(preloz(z, "sk") == z for z in zistenia), "zistenia sa vypisuju (aj v CI) slovensky")


def main():
    test_uplnost()
    test_prepinanie()
    test_zistenia()
    print(f"\nneuspesnych overeni: {len(chyby)}")
    return len(chyby)


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
