# Bakalářská práce

## Autor: Lukáš Mateička

Toto je návod k použití bakalářské práce.

### Předměty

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

### Spuštění webového rozhraní

Nainstalujte knihovny:

`pip install -r requirements.txt`

Potom spusťte `main.py`:

`python3 main.py`

Při prvním spuštění bude aplikace v terminálu vyžadovat e-mail. Stačí potvrdit prázdný e-mail a aplikace se spustí
(otevře se v prohlížeči).
