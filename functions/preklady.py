"""Preklady textov rozhrania: slovensky text v kode -> (cesky, anglicky). Pouziva ich `jazyk.py`.

Nazvy klucov a priecinkov (`sem`, `nobase`, `focs`, `yaml/` ...) a hodnoty z YAMLov a XML sa neprekladaju.
Parametre v zlozenych zatvorkach musia byt v kazdom preklade rovnake; uplnost strazi `tests/test_preklady.py`.
"""

_TEXTY = {
    # --- zalozky ---
    "Konverzia": ("Konverze", "Conversion"),
    "Hľadanie predmetu": ("Hledání předmětu", "Course search"),
    "Porovnanie štúdií": ("Porovnání studií", "Compare studies"),
    "Editor YAML": ("Editor YAML", "YAML editor"),
    "Kontrola": ("Kontrola", "Check"),
    "Vytvor nový": ("Vytvořit nový", "Create new"),

    # --- spolocne ---
    "Vyber možnosť": ("Vyberte možnost", "Choose an option"),
    "Vyber možnosti": ("Vyberte možnosti", "Choose options"),
    "Vyber alebo napíš kód": ("Vyberte nebo napište kód", "Choose or type a code"),
    "CHYBA: {chyba}": ("CHYBA: {chyba}", "ERROR: {chyba}"),
    "CHYBA v {subor}: {typ}: {chyba}": ("CHYBA v {subor}: {typ}: {chyba}", "ERROR in {subor}: {typ}: {chyba}"),
    "kr.": ("kr.", "cr."),
    "kód": ("kód", "code"),
    "názov": ("název", "name"),
    "kredity": ("kredity", "credits"),
    "ukončenie": ("ukončení", "completion"),

    # --- konverzia ---
    "Keď súbor s rovnakým názvom už existuje": (
        "Když soubor se stejným názvem už existuje", "When a file with the same name already exists"),
    "Preskočiť": ("Přeskočit", "Skip"),
    "Premenovať": ("Přejmenovat", "Rename"),
    "Prepísať": ("Přepsat", "Overwrite"),
    "Platí pre oba smery. Nový súbor dostane prvé voľné číslo, napr. `bc_prog_cz_1.yaml`; pôvodný ostane bez zmeny.": (
        "Platí pro oba směry. Nový soubor dostane první volné číslo, např. `bc_prog_cz_1.yaml`; původní zůstane beze změny.",
        "Applies to both directions. The new file gets the first free number, e.g. `bc_prog_cz_1.yaml`; the original is left unchanged."),
    "Nové": ("Nové", "New"),
    "ktoré?": ("které?", "which?"),
    "preskočený": ("přeskočený", "skipped"),
    "Zmenené": ("Změněné", "Changed"),
    "Bez zmeny": ("Beze změny", "Unchanged"),
    "Chyby": ("Chyby", "Errors"),
    "súborov: {pocet}": ("souborů: {pocet}", "files: {pocet}"),
    "vybraných súborov: {pocet}": ("vybraných souborů: {pocet}", "selected files: {pocet}"),
    "Súbory {co} na prevod (nič nevybrané = všetky)": (
        "Soubory {co} k převodu (nic nevybráno = všechny)", "{co} files to convert (nothing selected = all)"),
    "Preskočené existujúce súbory: {pocet} — čo sa s nimi má stať, sa dá zmeniť nad tlačidlami.": (
        "Přeskočené existující soubory: {pocet} — co se s nimi má stát, lze změnit nad tlačítky.",
        "Existing files skipped: {pocet} — what happens to them can be changed above the buttons."),
    "Uložené pod novým názvom: {subory}": ("Uloženo pod novým názvem: {subory}", "Saved under a new name: {subory}"),
    "Nepreviedlo sa:": ("Nepřevedlo se:", "Not converted:"),
    "Do YAMLu sa nedalo zapísať:": ("Do YAMLu se nedalo zapsat:", "Could not be written to YAML:"),
    "priečinok {priecinok} neexistuje": ("složka {priecinok} neexistuje", "folder {priecinok} does not exist"),
    "{subor}: {vystup} už vzniká z {iny}": (
        "{subor}: {vystup} už vzniká z {iny}", "{subor}: {vystup} is already produced from {iny}"),
    "{miesto}: plan specializacie, ktora nie je v zozname": (
        "{miesto}: plán specializace, která není v seznamu",
        "{miesto}: plan of a specialization that is not in the list"),
    "{blok}: odkaz na volbu '{nazov}', ktora v choices nie je": (
        "{blok}: odkaz na volbu '{nazov}', která v choices není",
        "{blok}: reference to choice '{nazov}', which is not in choices"),
    "plan {specializacie}: zaznam {zaznam} sa do planu nema odkial dostat": (
        "plán {specializacie}: záznam {zaznam} se do plánu nemá odkud dostat",
        "plan {specializacie}: nothing in YAML can produce the plan entry {zaznam}"),
    "zapisany YAML sa necita naspat ako ten isty program": (
        "zapsaný YAML se nenačte zpět jako tentýž program", "the written YAML does not read back as the same programme"),

    # --- hladanie predmetu ---
    "Predmet na vyhľadanie (kód alebo názov)": (
        "Předmět k vyhledání (kód nebo název)", "Course to find (code or name)"),
    "Predmet {kod} sa nenasiel v ziadnom programe": (
        "Předmět {kod} nebyl nalezen v žádném programu", "Course {kod} was not found in any programme"),
    "bakalárske programy: {pocet}": ("bakalářské programy: {pocet}", "bachelor's programmes: {pocet}"),
    "nadväzujúce magisterské programy: {pocet}": (
        "navazující magisterské programy: {pocet}", "follow-up master's programmes: {pocet}"),
    "volitelny": ("volitelný", "elective"),
    "okrem zamerania: {nazvy}": ("kromě zaměření: {nazvy}", "except specialization: {nazvy}"),
    "predmetov zo zoznamu: {pocet}": ("předmětů ze seznamu: {pocet}", "courses from the list: {pocet}"),
    "kreditov zo zoznamu: {pocet}": ("kreditů ze seznamu: {pocet}", "credits from the list: {pocet}"),

    # --- porovnanie studii ---
    "Štúdium 1 — súbor": ("Studium 1 — soubor", "Study 1 — file"),
    "Štúdium 1 — podobor": ("Studium 1 — specializace", "Study 1 — specialization"),
    "Štúdium 2 — súbor": ("Studium 2 — soubor", "Study 2 — file"),
    "Štúdium 2 — podobor": ("Studium 2 — specializace", "Study 2 — specialization"),
    "Spôsob porovnania": ("Způsob porovnání", "Comparison method"),
    "Spoločné a samostatné": ("Společné a samostatné", "Common and separate"),
    "Najpodobnejší priechod": ("Nejpodobnější průchod", "Most similar path"),
    "Najpodobnejší priechod vyberá z volieb predmety, ktoré sa dajú zapísať v oboch štúdiách, do spoločného zoznamu a voľby o ne zníži.": (
        "Nejpodobnější průchod vybírá z voleb předměty, které lze zapsat v obou studiích, do společného seznamu a volby o ně sníží.",
        "The most similar path moves courses that count in both studies from choices to the common list and reduces the choices accordingly."),
    "POROVNAJ": ("POROVNAT", "COMPARE"),
    "ZOBRAZIŤ": ("ZOBRAZIT", "SHOW"),
    "Jedno vybrané štúdium sa vypíše samo ako prehľad.": (
        "Jedno vybrané studium se vypíše samo jako přehled.",
        "A single selected study is shown on its own as an overview."),
    "Prehľad jedného štúdia: predmety, texty a voľby, ktoré doň patria.": (
        "Přehled jednoho studia: předměty, texty a volby, které do něj patří.",
        "Overview of one study: the courses, texts and choices it contains."),
    "Vyber studium": ("Vyberte studium", "Choose a study"),
    "Riadok, v ktorom niečo nesedí, je označený ≠. Spoločné je neutrálnou farbou, rozdiely v 1. štúdiu oranžovou a v 2. modrou. Predmet bez poznámky je v štúdiu povinný.": (
        "Řádek, ve kterém něco nesedí, je označený ≠. Společné je neutrální barvou, rozdíly v 1. studiu "
        "oranžovou a v 2. modrou. Předmět bez poznámky je ve studiu povinný.",
        "A row with a mismatch is marked ≠. Common parts are in a neutral colour, differences in study 1 "
        "in orange and in study 2 in blue. A course with no note is compulsory in that study."),
    "Spoločné": ("Společné", "Common"),
    "Obsah štúdia": ("Obsah studia", "Study content"),
    "Oddelené": ("Odděleně", "Separate"),
    "kr. spolu": ("kr. společně", "cr. common"),
    "kr. oddelene": ("kr. odděleně", "cr. separate"),
    "kr. celkom": ("kr. celkem", "cr. total"),
    "profil": ("profil", "profile"),
    "semester": ("semestr", "semester"),
    "sem. {semester}": ("sem. {semester}", "sem. {semester}"),
    "(nic)": ("(nic)", "(nothing)"),
    "volba {nazov}": ("volba {nazov}", "choice {nazov}"),
    "povinny": ("povinný", "compulsory"),
    "este treba {treba} z {pocet} predmetov": (
        "zbývající předměty: {treba} z {pocet}", "courses still needed: {treba} of {pocet}"),
    "este treba {treba} z {pocet} kreditov": (
        "zbývající kredity: {treba} z {pocet}", "credits still needed: {treba} of {pocet}"),
    "minus {odpocet} kreditov za odstranene predmety {predmety}": (
        "odečtené kredity: {odpocet} za odstraněné předměty {predmety}",
        "credits deducted: {odpocet} for the removed courses {predmety}"),
    "kredity nie su v YAMLe ani v XML pri: {predmety}": (
        "kredity nejsou v YAMLu ani v XML u: {predmety}",
        "credits are neither in YAML nor in XML for: {predmety}"),

    # --- editor: panel a ukladanie ---
    "Neuložené zmeny": ("Neuložené změny", "Unsaved changes"),
    "Bez zmien": ("Beze změn", "No changes"),
    "Zahodiť zmeny": ("Zahodit změny", "Discard changes"),
    "Uložiť": ("Uložit", "Save"),
    "Uložiť aj tak": ("Přesto uložit", "Save anyway"),
    "Uložiť zmeny napriek týmto problémom?": ("Uložit změny i přes tyto problémy?", "Save the changes despite these problems?"),
    "Späť k úpravám": ("Zpět k úpravám", "Back to editing"),
    "Uložené: {subor}": ("Uloženo: {subor}", "Saved: {subor}"),
    "Zmeny v súbore": ("Změny v souboru", "Changes in the file"),
    "povodny": ("původní", "original"),
    "novy": ("nový", "new"),
    "Súbor sa na disku zmenil od načítania. Zahoď zmeny a načítaj ho znova.": (
        "Soubor se od načtení na disku změnil. Zahoďte změny a načtěte ho znovu.",
        "The file has changed on disk since it was loaded. Discard the changes and load it again."),
    "Zmenu sa nepodarilo zapísať, súbor zostal nezmenený: {chyba}": (
        "Změnu se nepodařilo zapsat, soubor zůstal nezměněný: {chyba}",
        "The change could not be written, the file was left unchanged: {chyba}"),
    "**Upozornenia — only warning** ({pocet}): uloženie ani pipeline nezastavia": (
        "**Upozornění — only warning** ({pocet}): nezastaví uložení ani pipeline",
        "**Warnings — only warning** ({pocet}): they block neither saving nor the pipeline"),
    "**Chyby** ({pocet}): zastavia uloženie aj pipeline": (
        "**Chyby** ({pocet}): zastaví uložení i pipeline", "**Errors** ({pocet}): they block saving and the pipeline"),
    "**Štruktúra:** YAML po úprave nie je v poriadku": (
        "**Struktura:** YAML po úpravě není v pořádku", "**Structure:** the edited YAML is not valid"),
    "**Obsah — nové problémy** ({pocet}): vznikli touto úpravou": (
        "**Obsah — nové problémy** ({pocet}): vznikly touto úpravou",
        "**Content — new problems** ({pocet}): caused by this edit"),
    "**Obsah — už existujúce problémy** ({pocet}): boli v súbore pred úpravou": (
        "**Obsah — již existující problémy** ({pocet}): byly v souboru před úpravou",
        "**Content — existing problems** ({pocet}): already in the file before this edit"),
    "Štruktúru treba opraviť, inak sa súbor neuloží.": (
        "Strukturu je třeba opravit, jinak se soubor neuloží.",
        "The structure must be fixed, otherwise the file will not be saved."),
    "kluc {kluc} v subore nenajdeny": ("klíč {kluc} nebyl v souboru nalezen", "key {kluc} was not found in the file"),
    "{kluc}: zoznam nie je zapisany ako `{kluc}:` s polozkami `- `": (
        "{kluc}: seznam není zapsaný jako `{kluc}:` s položkami `- `",
        "{kluc}: the list is not written as `{kluc}:` with `- ` items"),
    "{kluc}: nepodarilo sa priradit riadky k polozkam": (
        "{kluc}: nepodařilo se přiřadit řádky k položkám", "{kluc}: lines could not be matched to items"),
    "`spec:` nie je zapisany ako blok s polozkami": (
        "`spec:` není zapsaný jako blok s položkami", "`spec:` is not written as a block with items"),
    "spec: nepodarilo sa priradit riadky k specializaciam": (
        "spec: nepodařilo se přiřadit řádky ke specializacím", "spec: lines could not be matched to specializations"),
    "premenovanie klucov zmenilo obsah": ("přejmenování klíčů změnilo obsah", "renaming keys changed the content"),
    "zmena kluca `{kluc}` sa zatial neda zapisat": (
        "změnu klíče `{kluc}` zatím nelze zapsat", "a change of key `{kluc}` cannot be written yet"),
    "upraveny text sa nerovna upravenemu programu": (
        "upravený text se nerovná upravenému programu", "the edited text does not equal the edited programme"),

    # --- editor: hlavicka a bloky ---
    "Hlavička": ("Hlavička", "Header"),
    "Upraviť hlavičku": ("Upravit hlavičku", "Edit header"),
    " (zoznam oddeleny ciarkami)": (" (seznam oddělený čárkami)", " (comma-separated list)"),
    "**Zoznam podoborov** (`{zoznam}`): {obsah}": (
        "**Seznam specializací** (`{zoznam}`): {obsah}", "**List of specializations** (`{zoznam}`): {obsah}"),
    "**Zoznam podoborov:** chýba (použije sa `single`)": (
        "**Seznam specializací:** chybí (použije se `single`)", "**List of specializations:** missing (`single` is used)"),
    "base — spoločné pre celý program": ("base — společné pro celý program", "base — common to the whole programme"),
    "focs pod {rodic}: {blok} — {popis}": ("focs pod {rodic}: {blok} — {popis}", "focs under {rodic}: {blok} — {popis}"),
    "zoznam `{zoznam}`": ("seznam `{zoznam}`", "list `{zoznam}`"),
    "focs pod `{rodic}` — samostatný plán sa nevygeneruje": (
        "focs pod `{rodic}` — samostatný plán se nevygeneruje", "focs under `{rodic}` — no separate plan is generated"),
    "mimo zoznamu — plán sa nevygeneruje": ("mimo seznam — plán se nevygeneruje", "not in the list — no plan is generated"),
    "{znacka} — nepoužíva `base`": ("{znacka} — nepoužívá `base`", "{znacka} — does not use `base`"),
    "**Predmety a voľby**": ("**Předměty a volby**", "**Courses and choices**"),
    "**Popis špecializácie**": ("**Popis specializace**", "**Specialization description**"),

    # --- editor: specializacie ---
    "＋ Nová špecializácia": ("＋ Nová specializace", "＋ New specialization"),
    "Kľúč špecializácie (názov v YAMLe)": ("Klíč specializace (název v YAMLu)", "Specialization key (name in YAML)"),
    "Kľúč novej špecializácie": ("Klíč nové specializace", "Key of the new specialization"),
    "napr. sec": ("např. sec", "e.g. sec"),
    "Premenovať": ("Přejmenovat", "Rename"),
    "🗑 Zmazať": ("🗑 Smazat", "🗑 Delete"),
    "Zmazať špecializáciu `{blok}` aj s jej predmetmi?": (
        "Smazat specializaci `{blok}` i s jejími předměty?", "Delete specialization `{blok}` including its courses?"),
    "Áno, zmazať": ("Ano, smazat", "Yes, delete"),
    "focs — podriadené špecializácie": ("focs — podřízené specializace", "focs — subordinate specializations"),
    "V zozname `{zoznam}` (dostane vlastný plán)": (
        "V seznamu `{zoznam}` (dostane vlastní plán)", "In the list `{zoznam}` (gets its own plan)"),
    "Umiestnenie": ("Umístění", "Location"),
    "do zoznamu `{zoznam}`": ("do seznamu `{zoznam}`", "to the list `{zoznam}`"),
    "do nového zoznamu `{zoznam}`": ("do nového seznamu `{zoznam}`", "to a new list `{zoznam}`"),
    "focs pod `{rodic}`": ("focs pod `{rodic}`", "focs under `{rodic}`"),
    "＋ Pridať": ("＋ Přidat", "＋ Add"),
    "Program zatiaľ nemá zoznam špecializácií; vznikne s `single` a novou špecializáciou.": (
        "Program zatím nemá seznam specializací; vznikne se `single` a novou specializací.",
        "The programme has no list of specializations yet; one will be created with `single` and the new specialization."),
    "`single` bez zoznamu špecializácií sa premenovať nedá — najprv pridaj ďalšiu špecializáciu": (
        "`single` bez seznamu specializací nelze přejmenovat — nejprve přidejte další specializaci",
        "`single` cannot be renamed without a list of specializations — add another specialization first"),
    "názov môže mať len písmená bez diakritiky, číslice, `_` a `-` a začínať písmenom": (
        "název může obsahovat jen písmena bez diakritiky, číslice, `_` a `-` a musí začínat písmenem",
        "the name may contain only unaccented letters, digits, `_` and `-` and must start with a letter"),
    "`{nazov}` je vyhradený kľúč programu": ("`{nazov}` je vyhrazený klíč programu", "`{nazov}` is a reserved programme key"),
    "`{nazov}` už v programe existuje": ("`{nazov}` už v programu existuje", "`{nazov}` already exists in the programme"),

    # --- editor: predmety, volby, texty, odkazy ---
    "Pridať predmet (kód alebo názov)": ("Přidat předmět (kód nebo název)", "Add a course (code or name)"),
    "Pridať": ("Přidat", "Add"),
    "len do rozvrhu": ("jen do rozvrhu", "schedule only"),
    "Kód sa nedá prepísať; klikom naň sa otvorí okno s informáciami o predmete z XML": (
        "Kód nelze přepsat; kliknutím na něj se otevře okno s informacemi o předmětu z XML",
        "The code cannot be rewritten; click it to open a window with information about the course from the XML"),
    "Predmet {kod}": ("Předmět {kod}", "Course {kod}"),
    "Predmet nie je v XML.": ("Předmět není v XML.", "The course is not in the XML."),
    "názov: {hodnota}": ("název: {hodnota}", "name: {hodnota}"),
    "kredity: {hodnota}": ("kredity: {hodnota}", "credits: {hodnota}"),
    "ukončenie: {hodnota}": ("ukončení: {hodnota}", "completion: {hodnota}"),
    "pravidelnosť: {hodnota}": ("pravidelnost: {hodnota}", "periodicity: {hodnota}"),
    "posledné vypísanie: {hodnota}": ("poslední vypsání: {hodnota}", "last offered: {hodnota}"),
    "{hodnota} (doporučené {doporucene})": (
        "{hodnota} (doporučené {doporucene})", "{hodnota} (recommended {doporucene})"),
    "pravidelnosť (XML)": ("pravidelnost (XML)", "periodicity (XML)"),
    "Vkladať len do rozvrhu (v YAMLe `nobase`): položka nebude v zozname povinných predmetov, "
    "iba v pláne podľa rozvrhu `sem` — bez neho by v katalógu nebola nikde.": (
        "Vkládat jen do rozvrhu (v YAMLu `nobase`): položka nebude v seznamu povinných předmětů, "
        "pouze v plánu podle rozvrhu `sem` — bez něj by v katalogu nebyla nikde.",
        "Put into the schedule only (`nobase` in YAML): the item will not be in the list of compulsory courses, "
        "only in the plan according to its `sem` schedule — without it, it would appear nowhere in the catalogue."),
    "Chyby tejto položky sa vypíšu len ako upozornenie a nezhodia pipeline (v YAMLe `only_warning`). "
    "Pri voľbe to platí aj pre predmety v jej zozname. Ak sa pre chybu nedá vygenerovať katalóg, súbor ani tak neprejde.": (
        "Chyby této položky se vypíší jen jako upozornění a neshodí pipeline (v YAMLu `only_warning`). "
        "U volby to platí i pro předměty v jejím seznamu. Pokud kvůli chybě nelze vygenerovat katalog, soubor ani tak neprojde.",
        "Errors of this item are only reported as warnings and do not fail the pipeline (`only_warning` in YAML). "
        "For a choice this also covers the courses in its list. If the error prevents the catalogue from being generated, the file still fails."),
    "Pozícia v zozname; prepíš ju a predmet sa presunie": (
        "Pozice v seznamu; přepište ji a předmět se přesune", "Position in the list; change it to move the course"),
    "Pozícia v zozname bloku (rovnaké číslovanie ako stĺpec # v tabuľke predmetov); prepíš ju a položka sa presunie": (
        "Pozice v seznamu bloku (stejné číslování jako sloupec # v tabulce předmětů); přepište ji a položka se přesune",
        "Position in the block's list (numbered like the # column of the course table); change it to move the item"),
    "Zmazať položku": ("Smazat položku", "Delete item"),
    "Zmazať odkaz": ("Smazat odkaz", "Delete reference"),
    "Voľba je aj v {bloky} — zmena obsahu (okrem rozvrhu `sem`, „len do rozvrhu“ a „only warning“) sa prenesie aj tam.": (
        "Volba je i v {bloky} — změna obsahu (kromě rozvrhu `sem`, „jen do rozvrhu“ a „only warning“) se přenese i tam.",
        "The choice is also in {bloky} — content changes (except `sem`, “schedule only” and “only warning”) are applied there too."),
    "＋ Voľba": ("＋ Volba", "＋ Choice"),
    "＋ Text": ("＋ Text", "＋ Text"),
    "＋ Odkaz na voľbu": ("＋ Odkaz na volbu", "＋ Reference to a choice"),
    "**Voľba**": ("**Volba**", "**Choice**"),
    "**Text**": ("**Text**", "**Text**"),
    "**Odkaz na voľbu**": ("**Odkaz na volbu**", "**Reference to a choice**"),
    "odkaz na voľbu": ("odkaz na volbu", "reference to a choice"),
    "názov voľby": ("název volby", "choice name"),
    "type (počet:kredity)": ("type (počet:kredity)", "type (count:credits)"),
    "**SKIPBASE** — špecializácia nepoužíva predmety z `base`": (
        "**SKIPBASE** — specializace nepoužívá předměty z `base`",
        "**SKIPBASE** — the specialization does not use courses from `base`"),
    "{popis} {zadane} (doporučené {navrh})": ("{popis} {zadane} (doporučeno {navrh})", "{popis} {zadane} (recommended {navrh})"),
    "Iné než doporučené:": ("Jiné než doporučené:", "Other than recommended:"),
    "Nesedí s XML:": ("Nesouhlasí s XML:", "Does not match the XML:"),
    "Nesedí s XML (only warning):": ("Nesouhlasí s XML (only warning):", "Does not match the XML (only warning):"),

    # --- zalozka Kontrola ---
    "YAML na kontrolu (nič nevybrané = všetky)": (
        "YAML ke kontrole (nic nevybráno = všechny)", "YAML to check (nothing selected = all)"),
    "Čo kontrolovať": ("Co kontrolovat", "What to check"),
    "Štruktúra": ("Struktura", "Structure"),
    "Obsah": ("Obsah", "Content"),
    "Upozornenia": ("Upozornění", "Warnings"),
    "Skontrolovať vybrané ({pocet})": ("Zkontrolovat vybrané ({pocet})", "Check selected ({pocet})"),
    "Skontrolovať všetky": ("Zkontrolovat všechny", "Check all"),
    "Označiť chyby ako only warning": ("Označit chyby jako only warning", "Mark errors as only warning"),
    "Zrušiť všetky only warning": ("Zrušit všechny only warning", "Remove all only warning"),
    "Každej položke s chybou zapnutého druhu (checkboxy v „Čo kontrolovať“) vo vybraných súboroch pridá "
    "`only_warning: true`, chyby celého programu (garant programu) a plánov (kredity, SUZ - pre každé štúdium "
    "zvlášť) zapíše do `only_warning` v hlavičke. Najprv ukáže návrh zmien.": (
        "Každé položce s chybou zapnutého druhu (checkboxy v „Co kontrolovat“) ve vybraných souborech přidá "
        "`only_warning: true`, chyby celého programu (garant programu) a plánů (kredity, SUZ - pro každé studium "
        "zvlášť) zapíše do `only_warning` v hlavičce. Nejprve ukáže návrh změn.",
        "Adds `only_warning: true` to every item with an error of an enabled kind (checkboxes in “What to check”) "
        "in the selected files and writes errors of the whole programme (programme guarantor) and of plans "
        "(credits, SUZ - for each study separately) to `only_warning` in the header. Shows the proposed changes "
        "first."),
    "Vo vybraných súboroch odstráni `only_warning` zo všetkých predmetov a volieb aj z hlavičky. Najprv ukáže "
    "návrh zmien.": (
        "Ve vybraných souborech odstraní `only_warning` ze všech předmětů a voleb i z hlavičky. Nejprve ukáže "
        "návrh změn.",
        "Removes `only_warning` from all courses and choices and from the header in the selected files. Shows the "
        "proposed changes first."),
    "Hľadať aj varovania": ("Hledat i varování", "Look for warnings too"),
    "Platí pre všetky druhy: varovanie (only warning alebo upozornenie) sa vypíše, len keď je zapnutý aj jeho "
    "druh v „Čo kontrolovať“.": (
        "Platí pro všechny druhy: varování (only warning nebo upozornění) se vypíše, jen když je zapnutý i jeho "
        "druh v „Co kontrolovat“.",
        "Applies to all kinds: a warning (only warning or notice) is shown only when its kind is also enabled in "
        "“What to check”."),
    "→ only warning": ("→ only warning", "→ only warning"),
    "→ chyba": ("→ chyba", "→ error"),
    "Zapíše `only_warning` k tejto položke (chyby celého programu a plánu do hlavičky, pri pláne len pre toto "
    "štúdium) - chyba sa bude hlásiť len ako upozornenie.": (
        "Zapíše `only_warning` k této položce (chyby celého programu a plánu do hlavičky, u plánu jen pro toto "
        "studium) - chyba se bude hlásit jen jako upozornění.",
        "Writes `only_warning` to this item (errors of the whole programme and of a plan to the header, for a plan "
        "only for this study) - the error will be reported only as a warning."),
    "Odstráni `only_warning`, ktoré túto chybu umlčuje (pri voľbe aj z jej rovnomenných kópií) - znova zhodí CI.": (
        "Odstraní `only_warning`, které tuto chybu umlčuje (u volby i z jejích stejnojmenných kopií) - znovu shodí CI.",
        "Removes the `only_warning` that silences this error (for a choice also from its copies with the same name) "
        "- it will fail CI again."),
    "{subor}: súbor sa od kontroly zmenil na disku, nič sa nezapísalo - skontrolovaný znova": (
        "{subor}: soubor se od kontroly na disku změnil, nic se nezapsalo - zkontrolován znovu",
        "{subor}: the file has changed on disk since the check, nothing was written - checked again"),
    "{subor}: nedá sa zapísať: {chyba}": ("{subor}: nelze zapsat: {chyba}", "{subor}: cannot be written: {chyba}"),
    "{subor}: nie je čo zmeniť": ("{subor}: není co změnit", "{subor}: nothing to change"),
    "{subor}: only warning zapísané, chyba ale ostala (generátor na nej padá alebo ju hlási aj iná položka)": (
        "{subor}: only warning zapsáno, chyba ale zůstala (generátor na ní padá nebo ji hlásí i jiná položka)",
        "{subor}: only warning written, but the error remains (the generator crashes on it or another item "
        "reports it too)"),
    "{subor}: zapísané only warning": ("{subor}: zapsáno only warning", "{subor}: only warning written"),
    "{subor}: only warning zrušené, je to znova chyba": (
        "{subor}: only warning zrušeno, je to znovu chyba", "{subor}: only warning removed, it is an error again"),
    "**only warning** — tieto chyby sa vypíšu len ako upozornenie a nezhodia pipeline (v YAMLe "
    "`only_warning: [...]` v hlavičke); chyby plánov pre každé štúdium zvlášť": (
        "**only warning** — tyto chyby se vypíšou jen jako upozornění a neshodí pipeline (v YAMLu "
        "`only_warning: [...]` v hlavičce); chyby plánů pro každé studium zvlášť",
        "**only warning** — these errors are reported only as warnings and do not fail the pipeline "
        "(`only_warning: [...]` in the YAML header); study plan errors for each study separately"),
    "Skontrolované: {pocet} · s chybami: {problemove} · chýb spolu: {chyby}": (
        "Zkontrolováno: {pocet} · s chybami: {problemove} · chyb celkem: {chyby}",
        "Checked: {pocet} · with errors: {problemove} · total errors: {chyby}"),
    " · upozornení: {pocet}": (" · upozornění: {pocet}", " · warnings: {pocet}"),
    " · skrytých: {pocet}": (" · skrytých: {pocet}", " · hidden: {pocet}"),
    "XML so zoznamom predmetov sa nepodarilo načítať — obsah sa nekontroloval.": (
        "XML se seznamem předmětů se nepodařilo načíst — obsah se nekontroloval.",
        "The XML with the list of courses could not be loaded — content was not checked."),
    "**Štruktúra:** YAML nie je v poriadku (obsah sa preto nekontroloval)": (
        "**Struktura:** YAML není v pořádku (obsah se proto nekontroloval)",
        "**Structure:** the YAML is not valid (so its content was not checked)"),
    "Štruktúra má skryté chyby, obsah sa preto nekontroloval.": (
        "Struktura má skryté chyby, obsah se proto nekontroloval.",
        "The structure has hidden errors, so the content was not checked."),
    "**Obsah** ({pocet})": ("**Obsah** ({pocet})", "**Content** ({pocet})"),
    "**Upozornenia** ({pocet})": ("**Upozornění** ({pocet})", "**Warnings** ({pocet})"),
    "Bez zistení.": ("Bez nálezů.", "No findings."),
    "Návrh: označiť ako only warning": ("Návrh: označit jako only warning", "Proposal: mark as only warning"),
    "Návrh: zrušiť only warning": ("Návrh: zrušit only warning", "Proposal: remove only warning"),
    "položiek: {pocet}, súborov: {subory}. Zatiaľ sa nič nezapísalo.": (
        "položek: {pocet}, souborů: {subory}. Zatím se nic nezapsalo.",
        "items: {pocet}, files: {subory}. Nothing has been written yet."),
    "Nie je čo označiť ako only warning.": ("Není co označit jako only warning.", "There is nothing to mark as only warning."),
    "Nie je čo zrušiť.": ("Není co zrušit.", "There is nothing to remove."),
    "**Neoznačiteľné chyby** ({pocet}) — chyby štruktúry celého programu, odkaz alebo text priamo v bloku, "
    "chyba, na ktorej padá generátor; ostanú chybami": (
        "**Neoznačitelné chyby** ({pocet}) — chyby struktury celého programu, odkaz nebo text přímo v bloku, "
        "chyba, na které padá generátor; zůstanou chybami",
        "**Errors that cannot be marked** ({pocet}) — structure errors of the whole programme, a reference or text "
        "directly in a block, an error that crashes the generator; they remain errors"),
    "Tieto súbory sa nedajú upraviť:": ("Tyto soubory nelze upravit:", "These files cannot be edited:"),
    "Zapísať (súborov: {pocet})": ("Zapsat (souborů: {pocet})", "Write (files: {pocet})"),
    "Zrušiť": ("Zrušit", "Cancel"),
    "Zavrieť": ("Zavřít", "Close"),
    "Zapísané: {subory}": ("Zapsáno: {subory}", "Written: {subory}"),
    "Nezapísané — súbor sa medzitým zmenil na disku: {subory}": (
        "Nezapsáno — soubor se mezitím na disku změnil: {subory}",
        "Not written — the file has changed on disk in the meantime: {subory}"),

    # --- zalozka Kontrola: druhy zisteni (DRUHY_* v kontroly.py) ---
    "only_warning programu nie je zoznam druhov": (
        "only_warning programu není seznam druhů", "programme only_warning is not a list of kinds"),
    "YAML sa nedá načítať / nie je mapa": ("YAML nelze načíst / není mapa", "YAML cannot be loaded / is not a mapping"),
    "generovanie katalógu zlyhalo": ("generování katalogu selhalo", "catalogue generation failed"),
    "rovnomenné voľby s rôznym obsahom": ("stejnojmenné volby s různým obsahem", "choices with the same name but different content"),
    "odkaz na neexistujúcu voľbu": ("odkaz na neexistující volbu", "reference to a non-existent choice"),
    "špecializácia nemá popis v spec": ("specializace nemá popis ve spec", "specialization has no description in spec"),
    "focs tvoria kruh": ("focs tvoří kruh", "focs form a cycle"),
    "type programu nie je bc/nmgr": ("type programu není bc/nmgr", "programme type is not bc/nmgr"),
    "planId nie je text": ("planId není text", "planId is not a text"),
    "zlý zápis sem": ("chybný zápis sem", "invalid sem notation"),
    "credits nie je celé číslo": ("credits není celé číslo", "credits is not an integer"),
    "prázdny kód predmetu": ("prázdný kód předmětu", "empty course code"),
    "p nie je Z/P": ("p není Z/P", "p is not Z/P"),
    "type voľby nie je pocet:kredity": ("type volby není počet:kredity", "choice type is not count:credits"),
    "rovnaký názov súboru v inom priečinku": ("stejný název souboru v jiné složce", "same file name in another folder"),
    "fakulta (slovník) v XML neexistuje": ("fakulta (slovník) v XML neexistuje", "faculty (dictionary) does not exist in the XML"),
    "predmet bol naposledy vypísaný pred obdobiami šablóny alebo neexistuje": (
        "předmět byl naposledy vypsán před obdobími šablony nebo neexistuje",
        "course was last offered before the template terms or does not exist"),
    "predmet sa v zadaných obdobiach nevypisuje": (
        "předmět se v zadaných obdobích nevypisuje", "course is not offered in the given terms"),
    "sem nesedí s pravidelnosťou": ("sem nesouhlasí s pravidelností", "sem does not match the periodicity"),
    "ukončenie, ktoré predmet neponúka": ("ukončení, které předmět nenabízí", "completion type the course does not offer"),
    "len do rozvrhu, ale bez sem": ("jen do rozvrhu, ale bez sem", "schedule only, but without sem"),
    "kredity iné než doporučené v XML": ("kredity jiné než doporučené v XML", "credits other than recommended in the XML"),
    "ukončenie iné než doporučené v XML": ("ukončení jiné než doporučené v XML", "completion other than recommended in the XML"),
    "garant programu nemá požadovaný titul": (
        "garant programu nemá požadovaný titul", "programme guarantor lacks the required degree"),
    "garant predmetu Z/P nemá požadovaný titul": (
        "garant předmětu Z/P nemá požadovaný titul", "guarantor of a Z/P course lacks the required degree"),
    "kredity plánu mimo vymedzenia smernice": (
        "kredity plánu mimo vymezení směrnice", "plan credits outside the limits of the directive"),
    "spoločný univerzitný základ (SUZ) neúplný": (
        "společný univerzitní základ (SUZ) neúplný", "common university core (SUZ) incomplete"),
    "vedľajší plán bez jednoodborového alebo hlavného": (
        "vedlejší plán bez jednooborového nebo hlavního", "minor plan without a single-subject or major plan"),
    "študijný plán bez predmetu Z": ("studijní plán bez předmětu Z", "study plan without a Z course"),
    "text len v jednom jazyku (CZ/EN)": ("text jen v jednom jazyce (CZ/EN)", "text in one language only (CZ/EN)"),
    "garant viacerých programov rovnakého typu": (
        "garant více programů stejného typu", "guarantor of several programmes of the same type"),

    # --- zistenia kontrol: struktura ---
    "YAML nie je mapa (jeden program)": ("YAML není mapa (jeden program)", "YAML is not a mapping (a single programme)"),
    "volba '{nazov}' je v programe viackrat s roznym obsahom": (
        "volba '{nazov}' je v programu vícekrát s různým obsahem",
        "choice '{nazov}' is in the programme several times with different content"),
    "odkaz na neexistujucu volbu '{nazov}'": ("odkaz na neexistující volbu '{nazov}'", "reference to a non-existent choice '{nazov}'"),
    "{miesto}: specializacia '{nazov}' nema popis v spec": (
        "{miesto}: specializace '{nazov}' nemá popis ve spec", "{miesto}: specialization '{nazov}' has no description in spec"),
    "focs tvoria kruh: {kruh}": ("focs tvoří kruh: {kruh}", "focs form a cycle: {kruh}"),
    "generovanie katalogu zlyhalo: {typ}: {chyba}": (
        "generování katalogu selhalo: {typ}: {chyba}", "catalogue generation failed: {typ}: {chyba}"),
    "kontrola struktury zlyhala: {typ}: {chyba}": (
        "kontrola struktury selhala: {typ}: {chyba}", "structure check failed: {typ}: {chyba}"),
    "rovnaký názov ako {ine} - katalógy by sa prepisovali": (
        "stejný název jako {ine} - katalogy by se přepisovaly", "same name as {ine} - the catalogues would overwrite each other"),
    "sem {sem!r}: ma byt cislo alebo text": ("sem {sem!r}: má být číslo nebo text", "sem {sem!r}: must be a number or text"),
    "sem {sem!r}: zapis pre specializacie je `nazov:semester` oddelene jednou medzerou": (
        "sem {sem!r}: zápis pro specializace je `název:semestr` oddělený jednou mezerou",
        "sem {sem!r}: the notation for specializations is `name:semester` separated by a single space"),
    "sem {sem!r}: specializacia {nazvy} neexistuje": (
        "sem {sem!r}: specializace {nazvy} neexistuje", "sem {sem!r}: specialization {nazvy} does not exist"),
    "sem {sem!r}: semester {zle} nie je v plane (platne su {od}-{do})": (
        "sem {sem!r}: semestr {zle} není v plánu (platné jsou {od}-{do})",
        "sem {sem!r}: semester {zle} is not in the plan (valid: {od}-{do})"),
    "sem {sem!r}: kredity za `/` musia byt cele cisla": (
        "sem {sem!r}: kredity za `/` musí být celá čísla", "sem {sem!r}: credits after `/` must be integers"),
    "sem {sem!r}: pocet kreditov za `/` nesedi s poctom semestrov": (
        "sem {sem!r}: počet kreditů za `/` nesouhlasí s počtem semestrů",
        "sem {sem!r}: the number of credits after `/` does not match the number of semesters"),
    "only_warning v hlavičke {hodnota!r}: má byť zoznam, napr. [garant_programu, 'kredity_planu:single']": (
        "only_warning v hlavičce {hodnota!r}: má být seznam, např. [garant_programu, 'kredity_planu:single']",
        "only_warning in the header {hodnota!r}: must be a list, e.g. [garant_programu, 'kredity_planu:single']"),
    "only_warning v hlavičke: {polozka!r} - {druh} sa označuje pre každé štúdium zvlášť, napr. {navrh}": (
        "only_warning v hlavičce: {polozka!r} - {druh} se označuje pro každé studium zvlášť, např. {navrh}",
        "only_warning in the header: {polozka!r} - {druh} is marked for each study separately, e.g. {navrh}"),
    "only_warning v hlavičke: {polozka!r} nepoznáme - môže byť garant_programu, kredity_planu:štúdium a "
    "suz:štúdium (štúdiá: {studia})": (
        "only_warning v hlavičce: {polozka!r} neznáme - může být garant_programu, kredity_planu:studium a "
        "suz:studium (studia: {studia})",
        "only_warning in the header: {polozka!r} is unknown - it can be garant_programu, kredity_planu:study and "
        "suz:study (studies: {studia})"),
    "{miesto}planId {hodnota!r} ma byt text (cislo uzla v uvodzovkach)": (
        "{miesto}planId {hodnota!r} má být text (číslo uzlu v uvozovkách)",
        "{miesto}planId {hodnota!r} must be a text (node number in quotes)"),
    "Uzol akreditačnej šablóny tohto študijného plánu v IS MU; do katalógu ide ako `planId`.": (
        "Uzel akreditační šablony tohoto studijního plánu v IS MU; do katalogu jde jako `planId`.",
        "The node of this study plan's accreditation template in IS MU; it goes to the catalogue as `planId`."),
    "type programu {typ!r}: ma byt bc alebo nmgr": (
        "type programu {typ!r}: má být bc nebo nmgr", "programme type {typ!r}: must be bc or nmgr"),
    "{miesto}: credits {kredity!r} ma byt cele cislo": (
        "{miesto}: credits {kredity!r} má být celé číslo", "{miesto}: credits {kredity!r} must be an integer"),
    "{miesto}: kod predmetu {kod!r} ma byt neprazdny text": (
        "{miesto}: kód předmětu {kod!r} má být neprázdný text", "{miesto}: course code {kod!r} must be a non-empty text"),
    "{miesto}: p {p!r} ma byt Z alebo P": ("{miesto}: p {p!r} má být Z nebo P", "{miesto}: p {p!r} must be Z or P"),
    "{miesto}: type {typ!r} ma byt `pocet:kredity` (napr. 1:0)": (
        "{miesto}: type {typ!r} má být `počet:kredity` (např. 1:0)", "{miesto}: type {typ!r} must be `count:credits` (e.g. 1:0)"),

    # --- zistenia kontrol: obsah ---
    "{kod}: slovnik '{slovnik}' v xml neexistuje": (
        "{kod}: slovník '{slovnik}' v xml neexistuje", "{kod}: dictionary '{slovnik}' does not exist in the xml"),
    "{kod}: predmet bol naposledy vypísaný pred {obdobie} alebo neexistuje": (
        "{kod}: předmět byl naposledy vypsán před {obdobie} nebo neexistuje",
        "{kod}: the course was last offered before {obdobie} or does not exist"),
    "{kod}: predmet nie je v XML (nevypisuje sa alebo neexistuje)": (
        "{kod}: předmět není v XML (nevypisuje se nebo neexistuje)",
        "{kod}: the course is not in the XML (it is not offered or does not exist)"),
    "{kod}: predmet sa v obdobiach \"{obdobia}\" nevypisuje": (
        "{kod}: předmět se v obdobích \"{obdobia}\" nevypisuje", "{kod}: the course is not offered in the terms \"{obdobia}\""),
    "{kod}: predmet má pravidelnosť „{pravidelnost}“{posledne} - ďalej sa už nebude vypisovať": (
        "{kod}: předmět má pravidelnost „{pravidelnost}“{posledne} - dále se už nebude vypisovat",
        "{kod}: the periodicity of the course is “{pravidelnost}”{posledne} - it will not be offered any more"),
    "{kod}: predmet sa vypisoval naposledy v {semester}, to nie je v posledných obdobiach {obdobia} - ďalej sa už nebude vypisovať": (
        "{kod}: předmět se vypisoval naposledy v {semester}, to není v posledních obdobích {obdobia} - dále se už nebude vypisovat",
        "{kod}: the course was last offered in {semester}, which is not among the latest terms {obdobia} - it will not be offered any more"),
    " (naposledy v {semester})": (" (naposledy v {semester})", " (last offered in {semester})"),
    "{kod}: predmet je {pravidelnost}, mal by byť vypísaný v {obdobia}, ale naposledy bol vypísaný v {semester}": (
        "{kod}: předmět je {pravidelnost}, měl by být vypsán v {obdobia}, ale naposledy byl vypsán v {semester}",
        "{kod}: the periodicity of the course is {pravidelnost}, it should be offered in {obdobia}, but it was last offered in {semester}"),
    "bez pravidelnosti (berie sa {pravidelnost})": (
        "bez pravidelnosti (bere se {pravidelnost})", "not specified (treated as {pravidelnost})"),
    " alebo ": (" nebo ", " or "),
    "zo sablony na generovanie xml": ("ze šablony pro generování xml", "from the xml generation template"),
    "sem {sem} nesedí: predmet je {pravidelnost} v období {obdobie} ({parita} semestre)": (
        "sem {sem} nesouhlasí: předmět je {pravidelnost} v období {obdobie} ({parita} semestry)",
        "sem {sem} does not match: the course is offered {pravidelnost} in {obdobie} ({parita} semesters)"),
    "{pravidelnost} (neuvedené)": ("{pravidelnost} (neuvedeno)", "{pravidelnost} (not specified)"),
    "nepárne": ("liché", "odd"),
    "párne": ("sudé", "even"),
    "ukončenie {ukoncenie} predmet neponúka (ponúka {ponukane})": (
        "ukončení {ukoncenie} předmět nenabízí (nabízí {ponukane})",
        "the course does not offer completion {ukoncenie} (it offers {ponukane})"),
    "{blok}/{popis}: je len do rozvrhu, ale nema rozvrh (sem) - {dosledok}": (
        "{blok}/{popis}: je jen do rozvrhu, ale nemá rozvrh (sem) - {dosledok}",
        "{blok}/{popis}: is schedule only, but has no schedule (sem) - {dosledok}"),
    "text '{text}'": ("text '{text}'", "text '{text}'"),
    "v katalogu bude len v `choices`, nic ju nepouzije": (
        "v katalogu bude jen v `choices`, nic ji nepoužije", "in the catalogue it will only be in `choices`, nothing will use it"),
    "v katalogu nebude nikde": ("v katalogu nebude nikde", "it will appear nowhere in the catalogue"),
    "{miesto}: {popis} {zadane} (doporučené {navrh})": (
        "{miesto}: {popis} {zadane} (doporučeno {navrh})", "{miesto}: {popis} {zadane} (recommended {navrh})"),

    # --- zistenia kontrol: garanti a kredity planov ---
    "garant programu {garant} nemá titul {tituly}, ktorý {typ} program vyžaduje": (
        "garant programu {garant} nemá titul {tituly}, který {typ} program vyžaduje",
        "programme guarantor {garant} does not hold the degree {tituly} required for a {typ} programme"),
    "garant {garant} nemá titul {tituly}, ktorý {typ} program vyžaduje pri predmete {p}": (
        "garant {garant} nemá titul {tituly}, který {typ} program vyžaduje u předmětu {p}",
        "guarantor {garant} does not hold the degree {tituly} required for a {p} course in a {typ} programme"),
    "jednoodborový": ("jednooborový", "single-subject"),
    "so špecializáciou": ("se specializací", "with specialization"),
    "hlavný": ("hlavní", "major"),
    "vedľajší": ("vedlejší", "minor"),
    " v spoločnej časti": (" ve společné části", " in the common part"),
    " (bez predmetov s neznámymi kreditmi: {kody})": (
        " (bez předmětů s neznámými kredity: {kody})", " (without courses with unknown credits: {kody})"),
    "{studium}: povinné a povinne voliteľné predmety majú {kredity} kr., {plan} plán má spolu {spolu} kr.": (
        "{studium}: povinné a povinně volitelné předměty mají {kredity} kr., {plan} plán má celkem {spolu} kr.",
        "{studium}: compulsory and elective-compulsory courses have {kredity} cr., a {plan} plan has {spolu} cr. in total"),
    "{studium}: povinné a povinne voliteľné predmety majú {kredity} kr., {plan} plán ich vyžaduje aspoň {min} kr.{nezname}": (
        "{studium}: povinné a povinně volitelné předměty mají {kredity} kr., {plan} plán jich vyžaduje alespoň {min} kr.{nezname}",
        "{studium}: compulsory and elective-compulsory courses have {kredity} cr., a {plan} plan requires at least {min} cr.{nezname}"),
    "{studium}: spoločná časť má {kredity} kr. povinných a povinne voliteľných predmetov, treba aspoň {min} kr.{nezname}": (
        "{studium}: společná část má {kredity} kr. povinných a povinně volitelných předmětů, je třeba alespoň {min} kr.{nezname}",
        "{studium}: the common part has {kredity} cr. of compulsory and elective-compulsory courses, at least {min} cr. are required{nezname}"),
    "{studium}: časť špecializácie má {kredity} kr., má mať {od}-{do} kr.{nezname}": (
        "{studium}: část specializace má {kredity} kr., má mít {od}-{do} kr.{nezname}",
        "{studium}: the specialization part has {kredity} cr., it should have {od}-{do} cr.{nezname}"),
    "{studium}: záverečná práca má{kde} {kredity} kr., treba aspoň {min} kr.": (
        "{studium}: závěrečná práce má{kde} {kredity} kr., je třeba alespoň {min} kr.",
        "{studium}: the thesis has {kredity} cr.{kde}, at least {min} cr. are required"),
    "{studium}: SUZ - {cast} má{kde} {kredity} kr., treba {min} kr.": (
        "{studium}: SUZ - {cast} má{kde} {kredity} kr., je třeba {min} kr.",
        "{studium}: SUZ - {cast} has {kredity} cr.{kde}, {min} cr. are required"),
    "{plany}: vedľajší plán smie byť len v programe, ktorý má aj {typy} plán ({kluc}: {zoznam})": (
        "{plany}: vedlejší plán smí být jen v programu, který má i {typy} plán ({kluc}: {zoznam})",
        "{plany}: a minor plan is allowed only in a programme that also has a {typy} plan ({kluc}: {zoznam})"),
    "{studium}: študijný plán nemá žiadny základný teoretický predmet profilujúceho základu (p: Z)": (
        "{studium}: studijní plán nemá žádný základní teoretický předmět profilujícího základu (p: Z)",
        "{studium}: the study plan has no basic theoretical course of the profiling core (p: Z)"),
    "{miesto}: {vyplneny} je vyplnené, {prazdny} chýba": (
        "{miesto}: {vyplneny} je vyplněné, {prazdny} chybí", "{miesto}: {vyplneny} is filled in, {prazdny} is missing"),
    "hlavička": ("hlavička", "header"),
    "garant programu {garant} garantuje aj {programy} - smie mať najviac jeden {typ} program (jazykové mutácie sa "
    "nerátajú)": (
        "garant programu {garant} garantuje i {programy} - smí mít nejvýše jeden {typ} program (jazykové mutace se "
        "nepočítají)",
        "programme guarantor {garant} also guarantees {programy} - at most one {typ} programme is allowed (language "
        "versions do not count)"),

    # --- zalozka Vytvor novy ---
    "Šablóna": ("Šablona", "Template"),
    "Priečinok": ("Složka", "Folder"),
    "(koreň)": ("(kořen)", "(root)"),
    "Názov nového súboru": ("Název nového souboru", "Name of the new file"),
    "napr. bc_nazov_cz": ("např. bc_nazev_cz", "e.g. bc_name_cz"),
    "Vytvoriť nový YAML": ("Vytvořit nový YAML", "Create new YAML"),
    "Vytvorené: {subor}": ("Vytvořeno: {subor}", "Created: {subor}"),
    "Súbor {subor} už existuje, nový ho neprepíše.": (
        "Soubor {subor} už existuje, nový ho nepřepíše.", "File {subor} already exists, the new one will not overwrite it."),
    "Súbor s názvom {nazov} už je v {priecinok}/ — katalógy by mali rovnaký názov.": (
        "Soubor s názvem {nazov} už je v {priecinok}/ — katalogy by měly stejný název.",
        "A file named {nazov} already exists in {priecinok}/ — the catalogues would have the same name."),
    "V priečinku `{priecinok}` zatiaľ nie sú žiadne šablóny.": (
        "Ve složce `{priecinok}` zatím nejsou žádné šablony.", "There are no templates in folder `{priecinok}` yet."),
    "Súbor je kópia šablóny; všetky úpravy sa robia po vytvorení v záložke Editor YAML.": (
        "Soubor je kopie šablony; všechny úpravy se dělají po vytvoření v záložce Editor YAML.",
        "The file is a copy of the template; all edits are made in the YAML editor tab after it is created."),
}

PREKLADY = {text: {"cs": cs, "en": en} for text, (cs, en) in _TEXTY.items()}
