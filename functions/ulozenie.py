"""Ulozenie upraveneho programu do YAMLu tak, aby sa zmenil len zmeneny text.

YAML sa neprepisuje cely (stratili by sa komentare a zalomenie dlhych textov) -
v povodnom texte sa nahradia len zmenene polozky zoznamov `base:` a blokov
specializacii. Ostatne riadky, aj komentare medzi polozkami, zostanu bajt po bajte.
"""
from pathlib import Path
import difflib
import json
import re

import yaml

from .jazyk import t


class NepodporovanaZmena(Exception):
    """Zmena, ktoru uprav_text zatial nevie zapisat."""


class _Dumper(yaml.SafeDumper):
    """Dumper, ktoreho vystup sa podoba na ostatne YAMLy.

    Uvodzovky sa volia pri vypise (nie pri reprezentacii), inak by kolekcia s takym
    retazcom prestala byt v zlozenych zatvorkach (`list: [A, "PřF:B"]`).
    """

    def choose_scalar_style(self):
        styl = super().choose_scalar_style()
        if styl == "'":
            return '"'
        hodnota = self.event.value
        # semestre (`5,6/14,6`, `dev:2 ops:1`), `type` (`0:3`) a kody s prefixom (`PřF:C1170`,
        # `FSpS:p9*`) sa v YAMLoch pisu v uvodzovkach
        if not styl and (re.fullmatch(r"[\d,/:]*[,/:][\d,/:]*", hodnota)
                             or re.fullmatch(r"[^\s,:]+:[^\s,:]+", hodnota)
                             or re.fullmatch(r"[^\s:]+:[^\s:]+( [^\s:]+:[^\s:]+)+", hodnota)):
            return '"'
        return styl


def _zakoduj(polozka) -> list[str]:
    """Polozka zoznamu -> riadky YAMLu (`- IB002: {p: Z, sem: 1}`)."""
    nastavenia = dict(Dumper=_Dumper, allow_unicode=True, width=10**6)
    if isinstance(polozka, str):
        text = yaml.dump(polozka, **nastavenia).rstrip()
        return ["- " + text.removesuffix("\n...")]
    # texty sa v YAMLoch pisu po riadkoch, ostatne polozky s koncovymi mapami v zlozenych zatvorkach
    blokovo = isinstance(polozka, dict) and "textCZ" in polozka
    return yaml.dump([polozka], default_flow_style=False if blokovo else None, sort_keys=False,
                     indent=2, **nastavenia).splitlines()


def _kluc(polozka) -> str:
    return json.dumps(polozka, sort_keys=True, default=str, ensure_ascii=False)


def _najdi_kluc(riadky, kluc):
    """Index riadka `kluc:` na najvyssej urovni a index riadka za jeho blokom."""
    zaciatok = next((i for i, r in enumerate(riadky)
                     if re.match(rf"""^["']?{re.escape(kluc)}["']?\s*:""", r)), None)
    if zaciatok is None:
        return None, None
    # blok konci pred dalsim kluckom najvyssej urovne (nie `- `, nie komentar, nie odsadenie)
    koniec = next((i for i in range(zaciatok + 1, len(riadky))
                   if re.match(r"^[^\s#-]", riadky[i]) or riadky[i].startswith("---")), len(riadky))
    return zaciatok, koniec


def _polozky_textu(riadky):
    """Riadky bloku -> [(predpona, telo)]; predpona su komentare/prazdne riadky pred polozkou.

    Telo je riadok `- ...` s riadkami, ktore ho pokracuju (zacinaju medzerou).
    Komentare a prazdne riadky za poslednou polozkou nepatria nikomu (vrati ich
    ako druhy prvok).
    """
    polozky, predpona, telo = [], [], None
    for r in riadky:
        if re.match(r"^-(\s|$)", r):
            if telo is not None:
                polozky.append((predpona, telo))
                predpona = []
            telo = [r]
        elif telo is not None and r[:1] in (" ", "\t") and r.strip():
            telo.append(r)
        else:
            # komentar / prazdny riadok: patri nasledujucej polozke
            if telo is not None:
                polozky.append((predpona, telo))
                predpona, telo = [], None
            predpona.append(r)
    if telo is not None:
        polozky.append((predpona, telo))
        predpona = []
    return polozky, predpona


def _uprav_blok(riadky, kluc, povodny, novy):
    """Riadky celeho `kluc:` bloku s polozkami zmenenymi podla `novy`."""
    zaciatok, koniec = _najdi_kluc(riadky, kluc)
    if zaciatok is None:
        if povodny is not None or not novy:
            raise NepodporovanaZmena(t("kluc {kluc} v subore nenajdeny", kluc=kluc))
        # blok, ktory v subore nebol (napr. `single`), sa prida na koniec
        koniec_obsahu = len(riadky)
        while koniec_obsahu and not riadky[koniec_obsahu - 1].strip():
            koniec_obsahu -= 1
        pridane = [f"{kluc}:"] + [r for p in novy for r in _zakoduj(p)]
        return riadky[:koniec_obsahu] + pridane + riadky[koniec_obsahu:]

    hlavicka = riadky[zaciatok]
    vnutro = riadky[zaciatok + 1:koniec]
    prazdny_zoznam = re.match(rf"""^["']?{re.escape(kluc)}["']?\s*:\s*\[\s*\]\s*(#.*)?$""", hlavicka)
    if not prazdny_zoznam and not re.match(rf"""^["']?{re.escape(kluc)}["']?\s*:\s*(#.*)?$""", hlavicka):
        raise NepodporovanaZmena(t("{kluc}: zoznam nie je zapisany ako `{kluc}:` s polozkami `- `", kluc=kluc))

    polozky, zvysok = ([], vnutro) if prazdny_zoznam else _polozky_textu(vnutro)
    if len(polozky) != len(povodny or []):
        raise NepodporovanaZmena(t("{kluc}: nepodarilo sa priradit riadky k polozkam", kluc=kluc))
    if prazdny_zoznam and novy:
        hlavicka = re.sub(r"\s*\[\s*\]", "", hlavicka)
    elif not prazdny_zoznam and not novy:
        # `kluc:` -> `kluc: []` (prazdny blok by YAML nacital ako None)
        hlavicka = re.sub(r"^(.*?:)\s*(#.*)?$", lambda m: m.group(1) + " []" + (" " + m.group(2) if m.group(2) else ""),
                          hlavicka)

    stare, nove = [_kluc(p) for p in (povodny or [])], [_kluc(p) for p in novy]
    vysledok = []
    for operacia, i1, i2, j1, j2 in difflib.SequenceMatcher(None, stare, nove, autojunk=False).get_opcodes():
        if operacia == "equal":
            for predpona, telo in polozky[i1:i2]:
                vysledok += predpona + telo
        elif operacia == "delete":
            continue
        else:  # insert / replace: nahradene polozky si nechaju komentare pred sebou
            predpony = [p for p, _ in polozky[i1:i2]]
            for k, polozka in enumerate(novy[j1:j2]):
                vysledok += (predpony[k] if k < len(predpony) else []) + _zakoduj(polozka)
    return riadky[:zaciatok] + [hlavicka] + vysledok + zvysok + riadky[koniec:]


# klucove hodnoty hlavicky programu (skalary a `reqs`), ktore sa prepisuju cele
HLAVICKA = ["nameCZ", "nameEN", "trace_status", "note_status", "type", "garantuco", "garant",
            "lang", "descCZ", "descEN", "gradCZ", "gradEN", "reqs", "planId", "only_warning"]


# zoznam specializacii programu - prepisuje sa cely ako hodnota hlavicky
ZOZNAMY = ["focs", "variants", "specializations"]


def _bez_chvosta(riadky, zaciatok, koniec):
    """Koniec bloku bez komentarov a prazdnych riadkov na jeho konci (patria dalsiemu klucu)."""
    while koniec > zaciatok + 1 and (not riadky[koniec - 1].strip() or riadky[koniec - 1].lstrip().startswith("#")):
        koniec -= 1
    return koniec


def _uprav_hodnotu(riadky, kluc, novy):
    """Riadky s hodnotou kluca hlavicky prepisane; komentare za nou ostanu.

    Kluc hlavicky, ktory v subore nie je (`only_warning`), sa vlozi za posledny kluc hlavicky; ostatne (novy zoznam
    specializacii) pred `base:`.
    """
    nastavenia = dict(Dumper=yaml.SafeDumper, allow_unicode=True, sort_keys=False)
    if isinstance(novy, list):  # `reqs: [A, B]` - hodnota v zlozenych zatvorkach, kluc nie
        nove = (f"{kluc}: " + yaml.dump(novy, default_flow_style=True, **nastavenia)).rstrip("\n").split("\n")
    else:
        nove = yaml.dump({kluc: novy}, default_flow_style=False, **nastavenia).rstrip("\n").split("\n")
    zaciatok, koniec = _najdi_kluc(riadky, kluc)
    if zaciatok is None and kluc in HLAVICKA:
        konce = [_bez_chvosta(riadky, z, k) for z, k in (_najdi_kluc(riadky, h) for h in HLAVICKA) if z is not None]
        if konce:
            return riadky[:max(konce)] + nove + riadky[max(konce):]
    if zaciatok is None:
        pred = next((z for z in (_najdi_kluc(riadky, k)[0] for k in ("base", "spec")) if z is not None), len(riadky))
        return riadky[:pred] + nove + riadky[pred:]
    koniec = _bez_chvosta(riadky, zaciatok, koniec)
    return riadky[:zaciatok] + nove + riadky[koniec:]


def _zmaz_kluc(riadky, kluc):
    """Riadky bez kluca najvyssej urovne aj s jeho hodnotou (blok zmazanej specializacie)."""
    zaciatok, koniec = _najdi_kluc(riadky, kluc)
    if zaciatok is None:
        raise NepodporovanaZmena(t("kluc {kluc} v subore nenajdeny", kluc=kluc))
    koniec = _bez_chvosta(riadky, zaciatok, koniec)
    # prazdny riadok za zmazanym blokom by po nom zostal navyse
    if koniec < len(riadky) and not riadky[koniec].strip() and (zaciatok == 0 or not riadky[zaciatok - 1].strip()):
        koniec += 1
    return riadky[:zaciatok] + riadky[koniec:]


def _polozky_spec(vnutro, odsadenie=None):
    """Riadky vnutri `spec:` -> (odsadenie, predpona, {nazov: (telo, chvost)}).

    Polozka je riadok `  nazov:` s odsadenim prvej polozky a vsetko pod nim; prazdne
    riadky a komentare na jej konci su `chvost` (ostanu aj po prepisani polozky).
    """
    if odsadenie is None:
        odsadenie = next((re.match(r"\s*", r).group() for r in vnutro
                          if r.strip() and not r.lstrip().startswith("#")), "  ")
    zaciatky = [i for i, r in enumerate(vnutro) if re.match(rf"^{odsadenie}[^\s#-]", r)]
    predpona = vnutro[:zaciatky[0]] if zaciatky else vnutro
    polozky = {}
    for i, z in enumerate(zaciatky):
        k = zaciatky[i + 1] if i + 1 < len(zaciatky) else len(vnutro)
        nazov = yaml.safe_load(vnutro[z].strip().split(":")[0])
        koniec_tela = _bez_chvosta(vnutro, z, k)
        polozky[str(nazov)] = (vnutro[z:koniec_tela], vnutro[koniec_tela:k])
    return odsadenie, predpona, polozky


def _zakoduj_v_spec(kluc, hodnota, odsadenie):
    """`kluc: hodnota` ako riadky s odsadenim; dlhe texty sa zalomia na 80 znakov ako v YAMLoch."""
    text = yaml.dump({kluc: hodnota}, Dumper=yaml.SafeDumper, allow_unicode=True, sort_keys=False,
                     default_flow_style=False, width=max(80 - len(odsadenie), 20))
    return [odsadenie + r for r in text.rstrip("\n").split("\n")]


def _uprav_polozku_spec(telo, odsadenie, povodny, novy):
    """Riadky jednej specializacie, v ktorych sa prepisu len zmenene udaje (nameCZ, descEN, focs...)."""
    vnutorne = odsadenie + "  "
    if not re.match(r"^\s*[^:]+:\s*(#.*)?$", telo[0]) or not isinstance(povodny, dict) or not isinstance(novy, dict):
        return None  # hlavicka s hodnotou na tom istom riadku - prepise sa cela polozka
    _, predpona, udaje = _polozky_spec(telo[1:], vnutorne)
    if set(udaje) != set(povodny):
        return None
    vysledok = [telo[0]] + list(predpona)
    for kluc, hodnota in novy.items():
        riadky, chvost = udaje.get(kluc, (None, []))
        if riadky is None or povodny[kluc] != hodnota:
            riadky = _zakoduj_v_spec(kluc, hodnota, vnutorne)
        vysledok += riadky + chvost
    return vysledok


def _uprav_spec(riadky, povodny, novy):
    """Riadky `spec:` so zmenenymi, pridanymi a zmazanymi specializaciami v poradi `novy`."""
    zaciatok, koniec = _najdi_kluc(riadky, "spec")
    if zaciatok is None:
        raise NepodporovanaZmena(t("kluc {kluc} v subore nenajdeny", kluc="spec"))
    if re.match(r"^spec\s*:\s*\{\s*\}\s*(#.*)?$", riadky[zaciatok]) and not povodny:
        # `spec: {}` (program bez specializacii) -> blok s polozkami
        riadky = riadky[:zaciatok] + ["spec:"] + riadky[zaciatok + 1:]
        odsadenie, predpona, polozky = "  ", riadky[zaciatok + 1:koniec], {}
    elif re.match(r"^spec\s*:\s*(#.*)?$", riadky[zaciatok]):
        odsadenie, predpona, polozky = _polozky_spec(riadky[zaciatok + 1:koniec])
    else:
        raise NepodporovanaZmena(t("`spec:` nie je zapisany ako blok s polozkami"))
    if set(polozky) != set(povodny or {}):
        raise NepodporovanaZmena(t("spec: nepodarilo sa priradit riadky k specializaciam"))
    if not novy:  # prazdny blok by YAML nacital ako None
        return riadky[:zaciatok] + ["spec: {}"] + predpona + riadky[koniec:]
    # nova polozka dostane rovnaky chvost ako ostatne (zvycajne prazdny riadok medzi nimi)
    chvosty = [chvost for _, chvost in polozky.values()]
    predvoleny_chvost = [r for r in chvosty[0] if not r.strip()] if len(chvosty) > 1 else []
    vysledok = list(predpona)
    for i, (nazov, popis) in enumerate(novy.items()):
        telo, chvost = polozky.get(nazov, (None, None))
        if telo is not None and povodny[nazov] != popis:
            telo = _uprav_polozku_spec(telo, odsadenie, povodny[nazov], popis)
        if telo is None:
            telo = _zakoduj_v_spec(nazov, popis, odsadenie)
        if chvost is None:
            chvost = predvoleny_chvost if i < len(novy) - 1 else []
        vysledok += telo + chvost
    return riadky[:zaciatok + 1] + vysledok + riadky[koniec:]


def _premenuj_kluce(riadky, povodny, premenovania):
    """Premenuje kluce blokov a `spec:` v texte aj v `povodny`; hodnoty (zoznamy, `sem`) nie.

    Ide cez docasne nazvy, aby sa dali aj vymenit (a->b, b->a).
    """
    premenovania = {s: n for s, n in (premenovania or {}).items() if s != n and s in (povodny.get("spec") or {})}
    if not premenovania:
        return riadky, povodny
    docasne = {s: f"__premenuj_{i}__" for i, s in enumerate(premenovania)}
    for krok in (docasne, {docasne[s]: n for s, n in premenovania.items()}):
        for stare, nove in krok.items():
            zaciatok, _ = _najdi_kluc(riadky, stare)
            if zaciatok is not None:
                riadky[zaciatok] = re.sub(rf"""^["']?{re.escape(stare)}["']?""", nove, riadky[zaciatok])
            z_spec, k_spec = _najdi_kluc(riadky, "spec")
            odsadenie, _, _ = _polozky_spec(riadky[z_spec + 1:k_spec])
            for i in range(z_spec + 1, k_spec):
                if re.match(rf"""^{odsadenie}["']?{re.escape(stare)}["']?\s*:""", riadky[i]):
                    riadky[i] = re.sub(rf"""^{odsadenie}["']?{re.escape(stare)}["']?""", odsadenie + nove, riadky[i])
                    break
            povodny = {(nove if k == stare else k): v for k, v in povodny.items()}
            povodny["spec"] = {(nove if k == stare else k): v for k, v in povodny["spec"].items()}
    assert yaml.safe_load("\n".join(riadky)) == povodny, t("premenovanie klucov zmenilo obsah")
    return riadky, povodny


def uprav_text(text: str, povodny: dict, novy: dict, premenovania: dict | None = None) -> str:
    """Povodny text YAMLu s premietnutymi zmenami z `novy`.

    `premenovania` su {povodny nazov specializacie: novy}: ich bloky a polozky v `spec:`
    sa premenuju na mieste (inak by sa zmazali a pridali na koniec). Vyhodi
    NepodporovanaZmena, ked sa zmenilo nieco, co zapisat nevieme, a AssertionError,
    ked by vysledok nebol rovny `novy` - to sa nema stat, vtedy sa nezapisuje nic.
    """
    riadky, povodny = _premenuj_kluce(text.split("\n"), povodny, premenovania)
    # `site:` bez poloziek ma hodnotu None - jeho zmazanie by sa porovnanim hodnot neprejavilo
    zmenene = [k for k in {*povodny, *novy} if (k in povodny) != (k in novy) or povodny.get(k) != novy.get(k)]
    for kluc in zmenene:
        if kluc == "only_warning" and kluc not in novy:  # posledny druh odznaceny - kluc zmizne cely
            riadky = _zmaz_kluc(riadky, kluc)
        elif kluc in HLAVICKA or kluc in ZOZNAMY:
            riadky = _uprav_hodnotu(riadky, kluc, novy.get(kluc))
        elif kluc == "spec":
            riadky = _uprav_spec(riadky, povodny.get("spec"), novy.get("spec") or {})
        elif kluc not in novy:
            riadky = _zmaz_kluc(riadky, kluc)
        elif isinstance(povodny.get(kluc), (list, type(None))) and isinstance(novy.get(kluc), list):
            riadky = _uprav_blok(riadky, kluc, povodny.get(kluc), novy[kluc])
        else:
            raise NepodporovanaZmena(t("zmena kluca `{kluc}` sa zatial neda zapisat", kluc=kluc))

    vysledok = "\n".join(riadky)
    assert yaml.safe_load(vysledok) == novy, t("upraveny text sa nerovna upravenemu programu")
    return vysledok


def rozdiel(povodny: str, novy: str) -> str:
    return "\n".join(difflib.unified_diff(povodny.splitlines(), novy.splitlines(),
                                          t("povodny"), t("novy"), lineterm="", n=1))


def zapis(subor: Path, text: str) -> None:
    """Zapise text po casti, aby pri zlyhani nezostal polovicny subor."""
    docasny = subor.with_name(subor.name + ".tmp")
    docasny.write_text(text, encoding="utf-8", newline="")
    docasny.replace(subor)
