# Nezhody textu práce s implementáciou

Zoznam miest, kde `fi-pdflatex.tex` tvrdí niečo iné, než robí kód. Vedome sa neriešia priebežne —
praktická časť sa môže ešte zmeniť, takže sa na konci rozhodne, či sa upraví text alebo kód.
Stav: 2026-11-24.

## Kapitola 3 „Kontrola správnosti“, sekcia „Overovanie informácií“

1. **`jednorázově` nie je chyba.** Text: „Ak nájdeme predmet, ktorý bude mať výpis len jednorazovo,
   automaticky to vnímame ako chybu.“ Kód: `KONCIACE = {"naposledy", "již není vypisováno"}`
   (`functions/kontroly.py`) — chybou vždy sú len tieto dve. `jednorázově` v `POSLEDNYCH_OBDOBI`
   nie je, takže sa posudzuje ako `jednou ročně` (musí byť v posledných 2 obdobiach).
   → doplniť `jednorázově` do `KONCIACE`, alebo prepísať vetu.

2. **`naposledy` a `již není vypisováno` v texte chýbajú** — pritom práve tie sú chybou vždy a majú
   vlastnú hlášku: `predmet má pravidelnosť „naposledy“ (naposledy v jaro 2026) - ďalej sa už
   nebude vypisovať`.

3. **`jednou za tři roky` výčet v texte nespomína.** Kód ju pozná
   (`POSLEDNYCH_OBDOBI["jednou za tři roky"] = 6`) a v `prezentator.xml` je 40×.

4. **Príklad s VB000 v prvom odstavci nemôže nastať.** Hláška
   `VB000: sem 3 nesedí: predmet je jednou ročně v období jaro` predpokladá pravidelnosť
   `jednou ročně`, ale VB000 (Základy odborného stylu) je v XML `každý semestr`, takže ho
   `semester_nesedi` preskočí. V druhom odstavci je VB000 použitý správne (ako príklad
   `každý semestr`). → zvoliť pre prvý odstavec iný predmet.

5. **Chýbajúci predmet je chyba, nie varovanie.** Text: „je o tejto nejasnosti informovaný
   varovaním“. Kód: druh `neexistuje` patrí do `DRUHY_OBSAHU`, takže zhodí job `content-check`;
   upozornením je len s `only_warning: true`.

6. **Presné znenie hlášok.** Text cituje jednu hlášku
   (`predmet nie je vypísaný v zadaných obdobiach alebo neexistuje`), kód má dve rôzne:
   - `VB000: predmet nie je na fakulte 'fi' alebo neexistuje` — predmet v slovníku nie je
   - `VB000: predmet sa v obdobiach "podzim 2025,jaro 2026,…" nevypisuje` — `vypsan != "Ano"`

   Ďalej: hláška o semestri má v kóde pred kódom predmetu aj názov bloku
   (`base/VB000: sem 3 nesedí: …`) a hláška o nevypisovaní má prefix `VB000: ` (v texte chýba).

7. **Výnimkou z kontroly semestra nie je len `každý semestr`.**
   `JEDNOU_ROCNE = {"jednou ročně", "jednou za dva roky", "jednou za tři roky", ""}`, takže
   `semester_nesedi` preskočí aj `každý semestr` aj `jednorázově`.

## Kapitola 3, sekcia „Zdroj pravdy“

8. **Zadané obdobia.** Text: „semestre aktuálneho a nasledujúceho akademického roka“.
   `subjects/sablona_na_vygenerovani_predmetu.txt` má
   `podzim 2025,jaro 2026,podzim 2026,jaro 2027`, čo je k 18. 11. 2026 predošlý + aktuálny rok.
   → buď prestaviť šablónu, alebo upraviť vetu.

## Mimo kapitoly 3

9. **`\ref{kap:overenie}`** (riadok ~171, v odstavci o referenčných katalógoch) ukazuje na kapitolu,
   ktorá bola zmazaná → v PDF sa vysádza `??`. Podľa konvencie v `CLAUDE.md` tam má byť zatiaľ
   „v poslednej kapitole“ a `\ref` sa doplní, až keď kapitola vznikne.

10. **Overfull hbox 17 pt v bibliografii** — dlhá URL v zázname `eriksson2011` prečnieva do okraja.
    Rieši sa `\usepackage{xurl}` alebo nastavením lámania URL v `biblatex`.

## Kapitola 3, sekcia „GitLab pipeline“

11. **Pipeline sa nespúšťa pri každom commite, ale po odoslaní zmien (`git push`).** `.gitlab-ci.yml`
    nemá `workflow`/`rules`, platí teda predvolené správanie GitLabu: viac commitov odoslaných naraz
    = jedna pipeline. Rovnako to opisuje aj citovaná stránka FI („following a git push“).

12. **Nie vždy sa vypíšu všetky problémy naraz.** Do konca dobehne každý skript zvlášť, no keď
    zlyhá stage `validate` (štruktúra, šablóny, XML), joby `content-check` sa vôbec nespustia.
    Text tiež hovorí o jednom skripte — sú štyri (`viable_yaml.py`, `viable_sablony.py`,
    `viable_xml.py`, `obsah.py`) a `obsah.py` beží ako samostatný job pre každý druh chyby.

13. **`only_warning` nepovolí akýkoľvek problém.** Neplatí, keď kvôli položke spadne generátor
    (napr. `sem: 7`), a nedajú sa ním označiť chyby celého programu (`type_programu`, `spec_popis`,
    `focs_kruh`, neplatný YAML) ani odkaz na voľbu priamo v bloku.

14. **Položka s `only_warning` sa neignoruje.** Kontroluje sa ako každá iná, nález sa len vypíše ako
    `WARNING` a job kvôli nemu nezlyhá; aplikácia ho ukazuje ako upozornenie.
