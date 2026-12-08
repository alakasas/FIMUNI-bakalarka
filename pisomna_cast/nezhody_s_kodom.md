# Nezhody textu práce s implementáciou

Zoznam miest, kde `fi-pdflatex.tex` tvrdí niečo iné, než robí kód. Vedome sa neriešia priebežne —
praktická časť sa môže ešte zmeniť, takže sa na konci rozhodne, či sa upraví text alebo kód.
Stav: 2026-11-30.

## Kapitola 3 „Kontrola správnosti“, sekcia „Overovanie informácií“

1. ~~**`jednorázově` nie je chyba.**~~ Veta z textu vypadla 2026-11-30 (úprava kap. 3), bod platí, len keby sa vracala. Text: „Ak nájdeme predmet, ktorý bude mať výpis len jednorazovo,
   automaticky to vnímame ako chybu.“ Kód: `KONCIACE = {"již není vypisováno"}`
   (`functions/kontroly.py`) — chybou vždy je len táto pravidelnosť (`naposledy` pozri bod 2). `jednorázově` v `POSLEDNYCH_OBDOBI`
   nie je, takže sa posudzuje ako `jednou ročně` (musí byť v posledných 2 obdobiach).
   → doplniť `jednorázově` do `KONCIACE`, alebo prepísať vetu.

2. ~~**`naposledy` a `již není vypisováno` v texte chýbajú.**~~ Doplnené 2026-11-27 (za hlášku
   v odseku o pravidelnosti). Text necituje presné hlášky týchto dvoch chýb.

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
   - `VB000: predmet bol naposledy vypísaný pred podzim 2025 alebo neexistuje` — predmet v slovníku nie je
     (obdobie je prvé zo šablóny; časť „nie je na fakulte“ sa už nevypisuje)
   - `VB000: predmet sa v obdobiach "podzim 2025,jaro 2026,…" nevypisuje` — `vypsan != "Ano"`

   Ďalej: hláška o semestri má v kóde pred kódom predmetu aj názov bloku
   (`base/VB000: sem 3 nesedí: …`) a hláška o nevypisovaní má prefix `VB000: ` (v texte chýba).
   Predmet, ktorý XML pozná, má v hláškach za kódom aj názov
   (`base/VB000 - <názov z XML>: sem 3 nesedí: …`, upozornenia na kredity a ukončenie tiež).

7. **Výnimkou z kontroly semestra nie je len `každý semestr`.**
   `JEDNOU_ROCNE = {"jednou ročně", "jednou za dva roky", "jednou za tři roky", ""}`, takže
   `semester_nesedi` preskočí aj `každý semestr` aj `jednorázově`.

## Kapitola 3, sekcia „Zdroj pravdy“

8. **Zadané obdobia.** Text: „semestre aktuálneho a nasledujúceho akademického roka“.
   `subjects/sablona_na_vygenerovani_predmetu.txt` má
   `podzim 2025,jaro 2026,podzim 2026,jaro 2027`, čo je k 18. 11. 2026 predošlý + aktuálny rok.
   → buď prestaviť šablónu, alebo upraviť vetu.

## Mimo kapitoly 3

9. **Overfull hbox 17 pt v bibliografii** — dlhá URL v zázname `eriksson2011` prečnieva do okraja.
    Rieši sa `\usepackage{xurl}` alebo nastavením lámania URL v `biblatex`.

## Kapitola 3, sekcia „GitLab pipeline“

10. **Pipeline sa nespúšťa pri každom commite, ale po odoslaní zmien (`git push`).** `.gitlab-ci.yml`
    nemá `workflow`/`rules`, platí teda predvolené správanie GitLabu: viac commitov odoslaných naraz
    = jedna pipeline. Rovnako to opisuje aj citovaná stránka FI („following a git push“).

11. **Nie vždy sa vypíšu všetky problémy naraz.** Do konca dobehne každý skript zvlášť, no keď
    zlyhá stage `validate` (štruktúra, šablóny, XML), joby `content-check` sa vôbec nespustia.
    Text tiež hovorí o jednom skripte — sú štyri (`viable_yaml.py`, `viable_sablony.py`,
    `viable_xml.py`, `obsah.py`) a `obsah.py` beží ako samostatný job pre každý druh chyby.

12. **`only_warning` nepovolí akýkoľvek problém.** Neplatí, keď kvôli položke spadne generátor
    (napr. `sem: 7`), a nedajú sa ním označiť ostatné chyby celého programu (`type_programu`,
    `spec_popis`, `focs_kruh`, neplatný YAML) ani odkaz na voľbu priamo v bloku. Chyby z `PROGRAMOVE`
    (garant programu, kredity plánov, SUZ) sa označiť dajú v hlavičke — to už text opisuje.

14. **`only_warning` v hlavičke je pre kredity a SUZ po študijných plánoch.** Text (kap. 3, odsek
    o hlavičke) uvádza `only_warning: [kredity_planu, suz]` pre celý program. Kód takýto zápis
    odmieta (chyba štruktúry `only_warning_programu`); celý program sa týka len `garant_programu`,
    kredity a SUZ sa píšu so štúdiom: `only_warning: ['kredity_planu:uni+fundmat', 'suz:single']`
    (`PLANOVE`, `oznacenie_programu` v `kontroly.py`). Dá sa tak umlčať napr. jednoodborové štúdium
    so zameraním Fundamenty matematiky v `bc_inf` bez major a minor.

15. ~~**Záložka Kontrola už nemá políčka pre chyby celého programu.**~~ Veta z textu vypadla 2026-11-30 (zjednodušenie kap. 4). Text (kap. 4, záložka Kontrola):
    „Navrchu každého súboru sú navyše políčka pre chyby celého programu…“. Kód: chyba celého
    programu aj plánu sa prepína len tlačidlom pri samotnom zistení („→ only warning“ / „→ chyba“);
    políčka (garant) a výber štúdií (kredity, SUZ) ostali len v „Upraviť hlavičku“ v editore.

16. ~~**Hlavička v editore nemá tri políčka.**~~ Text od 2026-11-30 (zjednodušenie kap. 4) počet políčok neuvádza. Text (kap. 4, editor): „Pri hlavičke sú aj tri zaškrtávacie
    políčka, ktorými sa chyby celého programu --- garant programu, kredity študijných plánov a SUZ ---
    znížia na upozornenie.“ Kód (`_uprav_only_warning` v `editor_yaml.py`): políčko je len pre garanta
    programu, kredity a SUZ majú výber štúdií, v ktorých sa hlásia len ako upozornenie (dnes 4 políčka celého
    programu a 3 výbery štúdií — pozri bod 18).

17. **SUZ sa kontroluje v troch častiach, nie v dvoch.** Text (kap. 3, „Pravidlá smernice“): „Kontrolujeme preto
    dve časti: všeobecný prehľad za 9 kreditov … a základ za 6 kreditov z telesnej výchovy, angličtiny a predmetu
    VB001.“ Kód (`suz/casti` v `pravidla.yaml`): všeobecný prehľad 9, cudzí jazyk 4 (angličtina a VB001),
    telesná výchova 2 — presne podľa smernice čl. 5 písm. l.

18. **Kontroly, o ktorých text nehovorí.** Kód kontroluje aj vedľajší plán bez jednoodborového/hlavného plánu
    (`vedlajsi_plan`, smernica čl. 11 ods. 3), plán bez predmetu Z (`predmety_z`), text len v jednom jazyku
    (`preklad`, Rád kvality čl. 4 ods. 1) a garanta viacerých programov rovnakého typu (`garant_programov`, nariadenie
    vlády 274/2016). Rád kvality ani nariadenie nie sú v bibliografii. Hlavička `only_warning` má preto aj tieto druhy
    (v editore políčka a výber štúdií pri `predmety_z`).

13. **Položka s `only_warning` sa neignoruje.** Kontroluje sa ako každá iná, nález sa len vypíše ako
    `WARNING` a job kvôli nemu nezlyhá; aplikácia ho ukazuje ako upozornenie.

19. **`nobase` a odkaz na voľbu sú v kóde, v texte zámerne nie.** Rozhodnutie 2026-12-08: sú to zložité veci,
    ktoré v práci nemajú byť opísané ani ukázané v príklade. Kód ich má v plnom rozsahu (kľúč `nobase`,
    `{choice: X}` v bloku aj v zozname voľby, kontroly `rozvrh` a `kontrola_volieb`, v editore stĺpec
    „len do rozvrhu“, tlačidlá „＋ Odkaz na voľbu“ a `SKIPBASE`). Preto aj **obrázky `editor.png`
    a `editor_volba.png` (2026-12-08) sú snímané nad kópiou projektu, v ktorej sa tieto prvky
    nevykresľujú** — editor v aplikácii má o stĺpec a o tlačidlá viac než obrázok v práci.
