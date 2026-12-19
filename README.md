# Bakalářská práce

###  [Písomná časť](https://is.muni.cz/th/fr0qg/)

### Spuštění webového rozhraní

Nainstalujte knihovny:

`pip install -r requirements.txt`

Potom spusťte `main.py`:

`python3 main.py`

Při prvním spuštění bude aplikace v terminálu vyžadovat e-mail. Stačí potvrdit prázdný e-mail a aplikace se spustí
(otevře se v prohlížeči).


### Složky a soubory pro uživatele
- `README.md` je soubor se všemi informacemi potřebnými k zahájení práce s aplikací.
- `main.py` je hlavní soubor v Pythonu, kterým se spouští celé webové rozhraní.
- `requirements.txt` je seznam knihoven, které je třeba před prvním spuštěním nainstalovat (viz níže).
- `yaml/` je místo, kde jsou studijní programy ve formátu YAML. Webové rozhraní i převod je načítají jen odsud.
  Po každém odeslání změn je kontroluje také pipeline.
- `json/` je místo, kam se vkládají katalogy k převodu do YAML a kde najdete katalogy převedené z YAML. Převod
  je načítá jen odsud. Složka se nahrává do gitu spolu se zdrojovými YAML.
- `sablony_yaml/` je místo, kde jsou šablony nových studijních programů ve formátu YAML. Můžete sem libovolně
  přidávat vlastní šablony. Záložka „Vytvořit nový“ bere šablony jen odsud. I tuto složku kontroluje pipeline.
- `pravidla/pravidla.yaml` je soubor s konkrétními hodnotami pravidel, podle kterých se programy kontrolují
  (tituly garantů, kredity studijních plánů, SUZ). Můžete je měnit podle vlastních potřeb, například když se
  změní směrnice. Strukturu souboru je třeba zachovat, jinak aplikace i pipeline ohlásí chybu.
- `subjects/` je místo, kde je šablona pro vygenerování seznamu předmětů. Zároveň se sem vkládá vygenerovaný
  seznam předmětů (viz níže). Kontroly ho načítají jen odsud.
- `.gitlab-ci.yml` je nastavení pipeline, tedy kontrol, které GitLab spustí po každém odeslání změn
  (`git push`). Nejdřív ověří, že jdou YAML načíst a vygenerovat z nich katalogy, šablony, seznam předmětů
  a soubor pravidel. Když to projde, spustí kontroly obsahu, každý druh chyby jako samostatnou úlohu.
- `pipeline_tests/` jsou skripty, které pipeline spouští. Stejné kontroly používá i webové rozhraní, takže co
  aplikace hlásí jako chybu, shodí i pipeline.
- `zdroje/` jsou předpisy, podle kterých se programy kontrolují, v PDF: směrnice MU 1/2024, checklist RVH,
  Řád kvality studijních programů MU, nařízení vlády 274/2016 Sb. a zákon o vysokých školách. Aplikace je
  nenačítá, konkrétní hodnoty z nich jsou přepsané v `pravidla/pravidla.yaml`.
- `functions/` je samotná logika aplikace, jeden soubor na jednu část:
  - převod: `yaml_to_json.py` (YAML → katalog), `json_to_yaml.py` (katalog → YAML)
    a `pars_semester.py` (mini-jazyk `sem`, kterým se píše, do kterého semestru položka patří);
  - kontroly: `kontroly.py` (všechny kontroly struktury i obsahu i načtení XML s předměty,
    stejné pro aplikaci i pipeline),
    `pravidla.py` (načtení `pravidla/pravidla.yaml`), `oznacenie.py` (označování chyb jako `only_warning`);
  - záložky webového rozhraní: `zalozka_konverzia.py`, `zalozka_hladanie.py`, `zalozka_porovnanie.py`
    (nad `porovnanie.py`), `zalozka_kontrola.py`, `zalozka_novy.py` a editor
    (`editor_yaml.py`, `editor_prvky.py`, `editor_predmety.py`, `editor_spec.py`, `ulozenie.py`);
  - čeština a angličtina rozhraní: `jazyk.py`, `preklady.py`, `prepinac_jazyka.py`.

### Seznam předmětů

Aby kontroly ve webovém rozhraní fungovaly správně, je potřeba mít výpis aktuálních předmětů fakulty. Získáte ho takto:

1. Otevřete soubor `subjects/sablona_na_vygenerovani_predmetu.txt`.
2. V řádku `<!ENTITY obdobi "...">` změňte období, pro která chcete studia kontrolovat (doporučujeme poslední 2 roky),
   např. `<!ENTITY obdobi "podzim 2025,jaro 2026,podzim 2026,jaro 2027">`. Období musí být oddělená čárkou, bez mezer a jiných znaků navíc. 
3. Přejděte na https://is.muni.cz/auth/prezentator/.
4. Jako soubor vložte `subjects/sablona_na_vygenerovani_predmetu.txt`, nastavte výstup do souboru, výstup v XML
   a Kódování UTF-8 s BOM pro Windows.
5. Klikněte na zpracování předlohy. Prochází se všechny předměty fakulty, takže generování může trvat i několik minut.
6. Vygenerovaný soubor `.xml` vložte do složky `subjects`.
7. Starý soubor `.xml` smažte. Když je ve složce `subjects` jediný soubor `.xml`, použije se bez ohledu na název.
   Pokud chcete mít víc XML souborů, hlavní pojmenujte `prezentator.xml` — jinak aplikace ani CI nevědí, který
   použít, a ohlásí chybu.