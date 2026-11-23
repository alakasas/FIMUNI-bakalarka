"""Katalog JSON -> YAML: opacny prevod k `yaml_to_json`.

Prevod nie je jednoznacny — ten isty katalog sa da zapisat viacerymi YAMLmi
(`sem: 1` pri polozke v `base:` vs. `sem: "dev:1 ops:1"`, predmet v bloku
specializacie vs. polozka `nobase: true`). Meritkom je preto **spatny prevod**:
`yaml_to_json` nad vygenerovanym YAMLom musi dat ten isty katalog
(`tests/test_json_to_yaml.py`).

Co sa z katalogu precita priamo
-------------------------------
- hlavicka (`HLAVICKA`), zoznam specializacii (`focs`/`variants`/`specializations`)
  a popisy v `spec:` sa kopiruju, ako su
- `base` programu -> zoznam `base:`, `spec/<X>/base` -> blok `X:`
- `choices` -> definicie volieb; `{"choice": X}` v `base` znamena, ze volba X
  patri do toho bloku

Co treba odvodit z `plan`
-------------------------
`plan` v katalogu je uz rozbaleny — ten isty predmet je v plane kazdej
specializacie zvlast. Prevod ho zbiera naspat do jedneho `sem:`:

1. ku kazdej polozke bloku sa najdu zaznamy planu, ktore by vyrobila
   (`_zaklad`: `{"code": X}` pri predmete, `{"choice": X}` pri volbe, cely text
   pri texte; `credits` zaznamu ide do zapisu `sem: "5,6/3,3"`)
2. ked je **stopa** (semestre a kredity) pre vsetky specializacie rovnaka, pise
   sa `sem: 1`, inak zapis s predponami `sem: "dev:2 ops:1"`
3. zaznamy, ktore neberie ziadna polozka bloku, sa pridaju ako polozky
   `nobase: true` (take v katalogu nie su v `base`, len v plane)
4. specializacia, ktorej plan polozky z `base:` nepreberá (`minor` v bc_inf,
   `visitors` v nmgr_diglin), dostane na zaciatok bloku znacku `SKIPBASE`
5. specializacia, ktora ma `plan`, ale v zozname nie je (`major` v bc_ucit, `alg`
   v nmgr_tei), sa do zoznamu doplni — inak by sa jej plan zahodil (`_doplni_zoznam`)

Co sa z katalogu precitat neda
------------------------------
- `only_warning:` — nie je to udaj o programe, ale pokyn pre kontroly
- zoznam specializacii **aj** plan specializacie, ktora v nom nie je, naraz:
  generator dava `plan` len specializaciam zo zoznamu a zoznam kopiruje do
  katalogu nezmeneny, takze taky katalog nevyrobi ziadny YAML. Prevod si vybera
  plan a zoznam doplni (bod 5 vyssie) — plan je desiatky poloziek, zoznam jedno
  slovo
- rozdelenie poloziek medzi `base:` a bloky specializacii tak, ako ho napisal
  clovek — zachovava sa len to, co je v katalogu vidno
"""

from pathlib import Path
import json
import yaml

from .jazyk import sprava
from .yaml_to_json import HLAVICKA, POPIS_SPEC, UDAJE_VOLBY, SKIPBASE

# kluc v katalogu -> kluc v YAMLe (opak `UDAJE_PREDMETU`)
KATALOG_DO_YAML = {"profile": "p", "completion": "completion", "credits": "credits",
                   "nazevCZ": "nazevCZ", "nazevEN": "nazevEN"}
# poradie udajov polozky vo vygenerovanom YAMLe
PORADIE_UDAJOV = ["p", "credits", "completion", "nazevCZ", "nazevEN", "sem", "nobase"]
# tri nazvy pre to iste: zoznam specializacii, ktorym sa generuje plan
ZOZNAMY_SPEC = ("focs", "variants", "specializations")


# ------------------------------------------------------------ zaznamy planu

def _zaklad(zaznam: dict) -> dict:
    """Zaznam planu bez `credits` — kredity dodava `sem:`, zvysok musi sedet presne."""
    return {k: v for k, v in zaznam.items() if k != "credits"}


def _kluc(hodnota) -> str:
    return json.dumps(hodnota, sort_keys=True, ensure_ascii=False)


def _kredity_sem(zaznam: dict, vlastne):
    """Kredity, ktore musi dodat `sem:`, aby polozka vyrobila tento zaznam planu.

    -> (da sa, kredity do zapisu). `vlastne` su kredity polozky samej — text
    a predmet v zozname volby ich do planu posielaju, predmet v bloku nie. Ked
    zaznam kredity nema a polozka ano, nevyrobi ho: `sem:` kredity len prepisuje,
    odobrat sa nedaju.
    """
    kredity = zaznam.get("credits")
    if kredity == vlastne:
        return True, None
    if kredity is None:
        return False, None
    return True, kredity


def _casti_sem(vyskyty: list) -> list:
    """[(semester, kredity)] -> casti zapisu `sem:`.

    Dve casti vzniknu, ked maju kredity len niektore vyskyty (`"5"` a `"6/3"`) —
    jeden zapis bez predpony to neunesie, lebo `pars_semester` cita kredity pre
    vsetky semestre naraz.
    """
    bez = sorted((s for s, k in vyskyty if k is None), key=int)
    s_kreditmi = sorted(((s, k) for s, k in vyskyty if k is not None), key=lambda x: (int(x[0]), x[1]))
    casti = []
    if bez:
        casti.append(",".join(bez))
    if s_kreditmi:
        casti.append(",".join(s for s, _ in s_kreditmi) + "/" + ",".join(str(k) for _, k in s_kreditmi))
    return casti


def _kluc_stopy(vyskyty: list) -> str:
    """Stopa v jednej specializacii ako kluc na porovnanie (na poradi vyskytov nezalezi)."""
    return _kluc(sorted((int(s), -1 if k is None else k) for s, k in vyskyty))


class Prevod:
    """Stav jedneho prevodu: katalog, nevyuzite zaznamy planu a rozpracovane bloky."""

    def __init__(self, katalog: dict):
        self.katalog = katalog
        self.spec = katalog.get("spec") or {}
        self.choices = katalog.get("choices") or {}
        self.kluc_zoznamu = next((k for k in ZOZNAMY_SPEC if k in katalog), None)
        self.zoznam = list(katalog.get(self.kluc_zoznamu) or []) if self.kluc_zoznamu else ["single"]
        # specializacie, ktorym generator vyrobi plan (su v zozname aj v `spec:`)
        self.v_zozname = [s for s in self.spec if s in self.zoznam]
        self._doplni_zoznam()
        self.nedosiahnutelne = []  # zaznamy planu, ktore sa zapisat nedaju
        self.pool = {s: [{"sem": sem, "zaznam": zaznam, "obsadene": False}
                         for sem, zaznamy in ((self.spec[s] or {}).get("plan") or {}).items()
                         for zaznam in zaznamy]
                     for s in self.spec}
        self.skipbase = self._skipbase()
        # specializacie, do ktorych dosiahne `sem:` polozky v `base:`
        self.ciele = [s for s in self.v_zozname if s not in self.skipbase]
        self.bloky = {blok: [] for blok in ["base"] + list(self.spec)}

    def _doplni_zoznam(self) -> None:
        """Specializaciu, ktora ma v katalogu `plan` a v zozname nie je, prida do zoznamu.

        Generator vyraba `plan` len specializaciam zo zoznamu a zoznam kopiruje do
        katalogu, ako je — katalog, kde `plan` ma specializacia mimo zoznamu
        (`major` v bc_ucit, `alg` v nmgr_tei), teda nevyrobi ziadny YAML. Zo dvoch
        moznosti (zahodit plan, alebo doplnit zoznam) sa dopisuje zoznam: plan je
        desiatky poloziek, zoznam jedno slovo.
        """
        chybaju = [s for s in self.spec if s not in self.v_zozname and "plan" in (self.spec[s] or {})]
        if not chybaju:
            return
        if not self.kluc_zoznamu:  # bez kluca zoznamu je zoznam vzdy ["single"]
            self.nedosiahnutelne += [sprava("{miesto}: plan specializacie, ktora nie je v zozname", miesto=f"spec/{s}")
                                     for s in chybaju]
            return
        self.zoznam += chybaju
        self.v_zozname = [s for s in self.spec if s in self.zoznam]

    # ------------------------------------------------------------ SKIPBASE

    def _skipbase(self) -> set:
        """Specializacie, ktorych plan polozky z `base:` nepreberaju.

        Rozhoduje sa podla toho, kolko poloziek `base:` je v ich plane: ked menej
        nez polovica, je zapis so znackou `SKIPBASE` kratsi (a blizsi tomu, co
        pise clovek) nez predpona pri kazdej polozke `base:`. Vysledny katalog je
        rovnaky tak ci tak, ide len o podobu YAMLu.
        """
        if len(self.v_zozname) < 2:
            return set()
        v_plane = {s: {_kluc(_zaklad(z["zaznam"])) for z in self.pool[s]} for s in self.v_zozname}
        pocet, ma = 0, {s: 0 for s in self.v_zozname}
        for polozka in self.katalog.get("base") or []:
            identita = _kluc(_zaklad(polozka)) if isinstance(polozka, dict) else _kluc({"code": polozka})
            kde = [s for s in self.v_zozname if identita in v_plane[s]]
            pocet += bool(kde)
            for s in kde:
                ma[s] += 1
        return {s for s in self.v_zozname if 2 * ma[s] < pocet}

    # ------------------------------------------------------------ dosah a zapis `sem:`

    def _dosah(self, blok: str) -> list:
        """Specializacie, do ktorych plan vie polozka v tomto bloku zapisat.

        Z `base:` su to specializacie zo zoznamu bez tych so `SKIPBASE`. Z bloku
        specializacie dosiahne predpona na kazdu specializaciu zo zoznamu (znacka
        `SKIPBASE` tam neplati) a zapis bez predpony na blok sam.
        """
        if blok == "base":
            return list(self.ciele)
        return list(dict.fromkeys(self.v_zozname + [blok]))

    def _ciele_bez_predpony(self, blok: str) -> list:
        """Specializacie, ktore zasahne `sem:` bez predpony."""
        return list(self.ciele) if blok == "base" else [blok]

    def _zapis_sem(self, stopa: dict, blok: str):
        """{specializacia: [(semester, kredity)]} -> hodnota `sem:`, pri prazdnej stope None."""
        stopa = {s: vyskyty for s, vyskyty in stopa.items() if vyskyty}
        if not stopa:
            return None
        bez_predpony = self._ciele_bez_predpony(blok)
        rovnaka = (len({_kluc_stopy(v) for v in stopa.values()}) == 1
                   and set(stopa) == set(bez_predpony))
        if rovnaka:
            casti = _casti_sem(next(iter(stopa.values())))
            if len(casti) == 1:
                return int(casti[0]) if casti[0].isdigit() else casti[0]
            # cast vyskytov ma kredity a cast nie - do jedneho zapisu bez predpony sa to
            # nevojde, predpona sa ale smie zopakovat
            predpona = "base" if blok == "base" else blok
            return " ".join(f"{predpona}:{cast}" for cast in casti)
        return " ".join(f"{s}:{cast}" for s in self.spec if s in stopa
                        for cast in _casti_sem(stopa[s]))

    # ------------------------------------------------------------ zaberanie zaznamov planu

    def _obsad(self, zaklad: dict, vlastne_kredity, specializacie: list) -> dict:
        """Zabere vsetky nevyuzite zaznamy planu, ktore by polozka vyrobila."""
        kluc_zakladu, stopa = _kluc(zaklad), {}
        for s in specializacie:
            for zapis in self.pool.get(s) or []:
                if zapis["obsadene"] or _kluc(_zaklad(zapis["zaznam"])) != kluc_zakladu:
                    continue
                da_sa, kredity = _kredity_sem(zapis["zaznam"], vlastne_kredity)
                if not da_sa:
                    continue
                zapis["obsadene"] = True
                stopa.setdefault(s, []).append((zapis["sem"], kredity))
        return stopa

    # ------------------------------------------------------------ miesta definicii volieb

    def _zoznam_bloku(self, blok: str) -> list:
        return self.katalog.get("base") if blok == "base" else (self.spec[blok] or {}).get("base")

    def _miesta_volieb(self) -> dict:
        """Volba -> (blok, kde sa definuje; je definicia zaroven clenstvom v `base`?).

        Volba sa definuje tam, kde na nu odkazuje `base` (dalsie vyskyty dostanu
        odkaz `{choice: X}`). Ked ju plan potrebuje v specializacii, kam `sem:`
        z `base:` nedosiahne (`SKIPBASE` alebo specializacia mimo zoznamu), musi
        definicia stat v bloku specializacie — vtedy ma `nobase: true` a do `base`
        ide odkaz.
        """
        odkazy = {}
        for blok in self.bloky:
            for polozka in self._zoznam_bloku(blok) or []:
                if isinstance(polozka, dict) and list(polozka) == ["choice"]:
                    odkazy.setdefault(polozka["choice"], []).append(blok)

        miesta = {}
        for nazov in self.choices:
            v_plane = {s for s, zapisy in self.pool.items()
                       if any(_zaklad(z["zaznam"]) == {"choice": nazov} for z in zapisy)}
            mimo_dosahu = v_plane - set(self._dosah("base"))
            kandidati = [b for b in odkazy.get(nazov, []) if not (mimo_dosahu and b == "base")]
            if kandidati:
                miesta[nazov] = (kandidati[0], True)
            elif mimo_dosahu:
                miesta[nazov] = (min(mimo_dosahu, key=list(self.spec).index), False)
            else:
                miesta[nazov] = ("base", False)
        return miesta

    # ------------------------------------------------------------ prevod

    def preved(self) -> dict:
        miesta = self._miesta_volieb()

        # 1. polozky blokov v poradi, v akom su v katalogu (volba na svojom mieste,
        #    inde odkaz na nu)
        for blok in self.bloky:
            for polozka in self._zoznam_bloku(blok) or []:
                self.bloky[blok].append(self._zaznam_polozky(polozka, blok, miesta))

        # volby, na ktore ziadny `base` neodkazuje (mrtve volby, vnorene volby,
        # volby len do planu)
        for nazov, (blok, v_base) in miesta.items():
            if not v_base:
                self.bloky[blok].append({"druh": "volba", "nazov": nazov, "nobase": True})

        # 2. semestre: najprv predmety a texty blokov, potom volby a ich zoznamy
        for blok, polozky in self.bloky.items():
            specializacie = self._dosah(blok) if blok == "base" else [blok]
            for polozka in polozky:
                if polozka["druh"] == "predmet":
                    polozka["stopa"] = self._obsad({"code": polozka["nazov"]}, None, specializacie)
                elif polozka["druh"] == "text":
                    polozka["stopa"] = self._obsad(_zaklad(polozka["udaje"]),
                                                   polozka["udaje"].get("credits"), specializacie)
        for blok, polozky in self.bloky.items():
            for polozka in polozky:
                if polozka["druh"] == "volba":
                    self._volba(polozka, blok)

        # 3. zaznamy planu, ktore nezabrala ziadna polozka bloku -> polozky `nobase: true`
        self._zvysky()
        return self._program()

    def _zaznam_polozky(self, polozka, blok: str, miesta: dict) -> dict:
        """Polozka zoznamu `base` z katalogu -> rozpracovany zaznam prevodu."""
        if not isinstance(polozka, dict):  # holy kod, do katalogu by sa tak nemal dostat
            return {"druh": "predmet", "nazov": polozka, "udaje": {}}
        if list(polozka) == ["choice"]:
            nazov = polozka["choice"]
            if miesta.get(nazov) == (blok, True):
                return {"druh": "volba", "nazov": nazov}
            if nazov not in self.choices:
                self.nedosiahnutelne.append(sprava("{blok}: odkaz na volbu '{nazov}', ktora v choices nie je",
                                                   blok=blok, nazov=nazov))
            return {"druh": "odkaz", "nazov": nazov}
        if "textCZ" in polozka or "textEN" in polozka:
            return {"druh": "text", "udaje": dict(polozka)}
        return {"druh": "predmet", "nazov": polozka["code"],
                "udaje": {KATALOG_DO_YAML[k]: v for k, v in polozka.items() if k in KATALOG_DO_YAML}}

    def _volba(self, polozka: dict, blok: str) -> None:
        """Doplni volbe udaje z `choices`, jej `sem:` a semestre predmetov v jej zozname."""
        volba = self.choices.get(polozka["nazov"]) or {}
        polozka["stopa"] = self._obsad({"choice": polozka["nazov"]}, None, self._dosah(blok))
        polozka["blok"] = blok
        udaje = {k: volba[k] for k in UDAJE_VOLBY if k in volba and k != "list"}
        if "list" in volba:
            udaje["list"] = [self._v_zozname_volby(v, blok) for v in volba["list"]]
        polozka["udaje"] = udaje

    def _v_zozname_volby(self, polozka, blok: str) -> dict:
        """Polozka zoznamu volby; predmet v nej posiela do planu aj `completion` a `credits`."""
        if isinstance(polozka, dict) and list(polozka) == ["choice"]:
            return {"druh": "odkaz", "nazov": polozka["choice"]}
        if isinstance(polozka, str):
            zaznam = {"druh": "predmet", "nazov": polozka, "udaje": {}}
        else:
            zaznam = {"druh": "predmet", "nazov": polozka["code"],
                      "udaje": {KATALOG_DO_YAML[k]: v for k, v in polozka.items() if k in KATALOG_DO_YAML}}
        zaklad = {"code": zaznam["nazov"]}
        if "completion" in zaznam["udaje"]:
            zaklad["completion"] = zaznam["udaje"]["completion"]
        zaznam["stopa"] = self._obsad(zaklad, zaznam["udaje"].get("credits"), self._dosah(blok))
        return zaznam

    def _zvysky(self) -> None:
        """Nezabrane zaznamy planu -> polozky `nobase: true`.

        Zaznam, ktory je rovnako vo vsetkych specializaciach v dosahu `base:`, sa
        pise raz do `base:`, zvysok do bloku svojej specializacie.
        """
        zvysky = {}
        for s, zapisy in self.pool.items():
            for zapis in zapisy:
                if not zapis["obsadene"]:
                    zvysky.setdefault(_kluc(_zaklad(zapis["zaznam"])), {}) \
                        .setdefault(s, []).append((zapis["sem"], zapis["zaznam"].get("credits")))

        for identita, stopa in zvysky.items():
            zaklad = json.loads(identita)
            if "choice" in zaklad or set(zaklad) - {"code", "textCZ", "textEN"}:
                # volbu do planu dostane len jej definicia a predmet z bloku posiela do
                # planu iba svoj kod - zaznam s `completion` by sa dal vyrobit len zo
                # zoznamu volby, ktory ho nema
                self.nedosiahnutelne.append(
                    sprava("plan {specializacie}: zaznam {zaznam} sa do planu nema odkial dostat",
                           specializacie=sorted(stopa), zaznam=identita))
                continue
            v_dosahu = {s: vyskyty for s, vyskyty in stopa.items() if s in self.ciele}
            if len(v_dosahu) > 1:  # viac specializacii naraz unesie len zapis v `base:`
                self.bloky["base"].append(self._zvysok(zaklad, v_dosahu))
                v_dosahu = {}
            for s, vyskyty in stopa.items():
                if s not in self.ciele or s in v_dosahu:
                    self.bloky[s].append(self._zvysok(zaklad, {s: vyskyty}))

    def _zvysok(self, zaklad: dict, stopa: dict) -> dict:
        if "code" in zaklad:
            return {"druh": "predmet", "nazov": zaklad["code"], "udaje": {},
                    "stopa": stopa, "nobase": True}
        return {"druh": "text", "udaje": dict(zaklad), "stopa": stopa, "nobase": True}

    # ------------------------------------------------------------ zapis programu

    def _program(self) -> dict:
        program = {k: self.katalog[k] for k in HLAVICKA if k in self.katalog}
        if isinstance(program.get("reqs"), list):
            program["reqs"] = FlowList(program["reqs"])
        if self.kluc_zoznamu:
            program[self.kluc_zoznamu] = FlowList(self.zoznam)

        for blok, polozky in self.bloky.items():
            zapisane = [self._polozka(p, blok) for p in polozky]
            if blok in self.skipbase:
                zapisane.insert(0, SKIPBASE)
            if zapisane:
                program[blok] = zapisane

        # `spec:` musi byt vzdy, aj prazdne - generator ho cita bez `get`
        program["spec"] = {nazov: self._popis(popis or {}) for nazov, popis in self.spec.items()}
        return program

    def _popis(self, popis: dict) -> dict:
        zapis = {k: popis[k] for k in POPIS_SPEC if k in popis}
        if isinstance(zapis.get("focs"), list):
            zapis["focs"] = FlowList(zapis["focs"])
        return zapis

    def _polozka(self, polozka: dict, blok: str):
        """Zaznam prevodu -> polozka zoznamu v YAMLe."""
        if polozka["druh"] == "odkaz":
            return Flow({"choice": polozka["nazov"]})

        udaje = dict(polozka.get("udaje") or {})
        zoznam = udaje.pop("list", None)
        if polozka["druh"] == "volba":
            blok = polozka.get("blok", blok)
        sem = self._zapis_sem(polozka.get("stopa") or {}, blok)
        if sem is not None:
            udaje["sem"] = sem
        if polozka.get("nobase"):
            udaje["nobase"] = True

        if polozka["druh"] == "text":
            poradie = list(polozka["udaje"]) + PORADIE_UDAJOV
            return {k: udaje[k] for k in dict.fromkeys(poradie) if k in udaje}

        if polozka["druh"] == "volba":
            poradie = ["type", "credits", "sem", "nobase"] + [k for k in UDAJE_VOLBY if k != "list"]
            volba = {k: udaje[k] for k in dict.fromkeys(poradie) if k in udaje}
            if zoznam is not None:
                volba["list"] = [self._polozka(p, blok) for p in zoznam]
            return {polozka["nazov"]: volba}

        udaje = {k: udaje[k] for k in PORADIE_UDAJOV if k in udaje}
        return {polozka["nazov"]: _mapa(polozka["nazov"], udaje)} if udaje else polozka["nazov"]


# ------------------------------------------------------------ YAML vystup

# najdlhsi riadok, na ktory sa polozka este pise na jeden riadok (`{p: Z, sem: 1}`);
# dlhsia by sa lamala v strede mapy, co sa cita horsie nez blokovy zapis
SIRKA = 88


def _mapa(nazov: str, udaje: dict):
    """Udaje polozky na jeden riadok, ked sa tam vojdu, inak blokovo."""
    dlzka = len(f"- {nazov}: ") + sum(len(k) + len(str(v)) + 4 for k, v in udaje.items())
    return Flow(udaje) if dlzka <= SIRKA else dict(udaje)


class Flow(dict):
    """Mapa, ktora sa ma zapisat na jeden riadok (`{p: Z, sem: 1}`)."""


class FlowList(list):
    """Zoznam, ktory sa ma zapisat na jeden riadok (`[uni, major, minor]`)."""


class Dumper(yaml.SafeDumper):
    pass


def _flow(dumper, hodnota):
    uzol = (dumper.represent_dict(hodnota) if isinstance(hodnota, dict)
            else dumper.represent_list(hodnota))
    uzol.flow_style = True
    return uzol


Dumper.add_representer(Flow, _flow)
Dumper.add_representer(FlowList, _flow)


def zapis_yaml(program: dict) -> str:
    return yaml.dump(program, Dumper=Dumper, allow_unicode=True, sort_keys=False,
                     default_flow_style=False, width=SIRKA, explicit_start=True)


def program_z_katalogu(katalog: dict):
    """Katalog -> (program pre YAML, zaznamy planu, ktore sa zapisat nedali)."""
    prevod = Prevod(katalog)
    return prevod.preved(), prevod.nedosiahnutelne


def json_to_yaml(input: Path, output: Path) -> list:
    """Napise YAML, z ktoreho `yaml_to_json` vyrobi ten isty katalog.

    Vrati zoznam zaznamov planu, ktore sa do YAMLu zapisat nedali — pri uplnom
    prevode je prazdny.
    """
    with open(input, "r", encoding="utf-8") as subor:
        katalog = json.load(subor)

    program, nedosiahnutelne = program_z_katalogu(katalog)
    text = zapis_yaml(program)
    if yaml.safe_load(text) != program:
        nedosiahnutelne.append(sprava("zapisany YAML sa necita naspat ako ten isty program"))

    output.parent.mkdir(parents=True, exist_ok=True)
    with open(output, "w", encoding="utf-8") as subor:
        subor.write(text)
    return nedosiahnutelne
