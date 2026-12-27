# Česká lokalizace WinRust

Výchozí revize je `9f0f3f6efa0f66d2989d54c808d37c9520e7a3d7` na `main`
ve forku `majklvi/WinRust`. Konečné hodnoty popisují pracovní strom na této revizi.

## Stav ke commitu `8a596850`

Česká lokalizace je implementovaná na větvi `feat/czech-localization`.

- **Audit prošel.** V 1 359 souborech Rustu eviduje 4 571 přeložených položek
  a 10 zdůvodněných výjimek. Hlásí 0 chybějících překladů, 0 položek k ruční
  kontrole a 0 validačních chyb. Prošlo všech 19 testů lokalizačního nástroje.
- **Praktické testy ve Windows jsou odložené.** Zbývá ověřit instalátor,
  hlavní panel, nabídku Start, Nastavení, Průzkumníka souborů, Správce úloh
  a další komponenty. Ověření zahrnuje přepínání jazyků, zobrazení při
  různém DPI, délku popisků a diakritiku.

## Pokrytí

| Struktura | CS před | Chybělo | CS po | Chybí | Výjimky po |
|---|---:|---:|---:|---:|---:|
| `t!` s EN literálem | 723 | 2 867 | 3 594 | 0 | 0 |
| `tf!` s EN literálem | 90 | 529 | 619 | 0 | 0 |
| Klíče sdílených tabulek | 8 | 159 | 169 | 0 | 1 |
| Popisy akcí zkratek | 0 | 88 | 88 | 0 | 0 |
| **Makra, tabulky a zkratky celkem** | **821** | **3 643** | **4 470** | **0** | **1** |
| Popisky widgetu View Bar Spotify | 0 | 99 | 101 | 0 | 0 |
| Názvy a klíčová slova emoji | 0 | 1 923 | 1 923 | 0 | 0 |
| Názvy a klíčová slova symbolů | 0 | 87 | 87 | 0 | 0 |

| Komponenta | CS před | Chybělo | CS po | Chybí |
|---|---:|---:|---:|---:|
| `common` včetně tabulek a zkratek | 20 | 320 | 342 | 0 |
| Instalátor a jeho aktualizační rozhraní | 21 | 242 | 267 | 0 |
| `topbar` včetně nabídky Start | 282 | 648 | 930 | 0 |
| `rust-settings` | 151 | 900 | 1 051 | 0 |
| `rust-explorer` včetně výběru souborů | 125 | 380 | 505 | 0 |
| `rtaskmgr-win32` | 16 | 456 | 472 | 0 |
| `rust-search` | 68 | 137 | 205 | 0 |
| `wintools` | 72 | 216 | 288 | 0 |
| `oxid-settings` | 15 | 108 | 123 | 0 |
| `debloat` | 0 | 93 | 93 | 0 |
| `rs-du` | 0 | 61 | 61 | 0 |
| `purge` | 0 | 26 | 26 | 0 |
| `rust-shortcuts` | 0 | 25 | 25 | 0 |
| `photoview` | 10 | 8 | 18 | 0 |
| `rs-shell` | 0 | 14 | 14 | 0 |
| `wiztree` | 2 | 6 | 8 | 0 |
| `ReShell` | 0 | 3 | 3 | 0 |
| `rusty-lyrics` | 39 | 0 | 39 | 0 |
| `view-bar-spotify` | 0 | 99 | 101 | 0 |

Přehled podle komponent počítá makra, tabulky, zkratky a widget Spotify.
Palety Topbaru se počítají zvlášť po jednotlivých znacích v pořadí zdrojových
dat. Výchozí audit zpracoval 1 358 souborů Rustu v `src/`, `common/`,
`plugins/` a `ReShell/`. Po přidání české palety zpracovává 1 359 souborů.
Tokenizer vynechává komentáře, samostatné testovací soubory, položky s
testovacími atributy a sestavené závislosti.

Makra se počítají po voláních, zkratky po akcích a sdílené tabulky po
anglických klíčích. Klíče se berou ze sjednocení ostatních jazyků,
zdrojových statických polí a názvů zástupců definovaných instalátorem.
Poslední zdroj přibyl po revizi lokalizace, výchozí počty zachycují původní
audit. Původních 3 643 mezer v makrech, tabulkách a
zkratkách obsahovalo 2 774 různých EN textů. Konečný katalog má 4 571 položek
s češtinou a 3 426 různých EN textů. Zahrnuje nově evidované popisky
registrace PhotoView, titulky aktualizací, názvy zástupců a hodnoty hlasitosti widgetu.
Porovnání s archivem výchozí revize ověřilo zdroj, ostatní jazykové větve,
formátovací argumenty a výchozí zkratky 4 473 původních položek. Samostatně
se porovnaly všechny ostatní jazykové větve sdílených tabulek a všech 99
původních dvojic EN/PT widgetu.

## Vlastní větve a výjimky

- Hlavní panel, Průzkumník a vyhledávání používají popisky s číslem,
  například `Okna: 3`, `Položky: 21` a `Soubory: 5`. Kalendář má české názvy
  měsíců a zkratky dnů od pondělí. Nadpis připomínek čte krátký formát data
  z Windows a při chybě použije `d. m. rrrr`. Hodiny čtou regionální formát z Windows.
  V češtině se velikosti souborů, disků a aplikací i metriky Správce úloh
  zobrazují s desetinnou čárkou, pokud je nastavená ve Windows. Sdílený
  formát velikostí tak v `rs-du` a WizTree zobrazí například `1,5 MB`.
- Nabídka Start používá české zobrazované názvy zástupců WinTools, Nastavení
  WinRust, Klávesových zkratek WinRust a Aktualizace WinRust. Rozlišení
  zástupců a připnutých položek vychází z původních názvů a cest.
- PhotoView při instalaci v češtině předá Windows český popis a název typu
  souboru ve formátu UTF-16LE. Název `WinRust Photo Viewer` je současně
  identifikátor ve `RegisteredApplications`. Windows vyžaduje, aby se
  shodoval s `ApplicationName`. [Dokumentace Default Programs](https://learn.microsoft.com/en-us/windows/win32/shell/default-programs)
- Devět neliterálových maker čerpá češtinu ze sdílených tabulek. Jediný
  chybějící klíč se týká historického varování instalátoru Průzkumníka se
  službou `DoSvc`. Aktivní varování už tento krok neobsahuje a je přeložené.
  Přesné výskyty a důvody vypisuje `audit --details` a eviduje
  [seznam výjimek](../scripts/cs-l10n-exceptions.json).
- Text rozhraní obchodu s mody je přeložený. Názvy a popisy stažených modů
  přicházejí od jejich autorů jako data katalogu. Stejně se zachází s názvy
  aplikací a souborů, texty poskytovanými Windows a názvy skladeb.
  Mezi uživatelské popisky se dále nepočítají příkazy, konfigurační hodnoty,
  cesty, interní identifikátory a diagnostika bez vlastního rozhraní,
  například interní výpisy přehrávače tapet `rs-wallpaper`.

## Glosář

| Anglický pojem | Český termín |
|---|---|
| Taskbar, Start menu, task view | Hlavní panel, nabídka Start, zobrazení úloh |
| File Explorer, Task Manager | Průzkumník souborů, Správce úloh |
| Settings, Personalization | Nastavení, Přizpůsobení |
| System tray, Quick settings | Oznamovací oblast, rychlé nastavení |
| Pin to taskbar, Unpin from taskbar | Připnout na hlavní panel, odepnout z hlavního panelu |
| Snap windows, Virtual desktop | Přichytit okna, virtuální plocha |
| Recycle Bin, This PC, Quick access | Koš, Tento počítač, Rychlý přístup |
| Open file location, Run as administrator | Otevřít umístění souboru, spustit jako správce |
| End task, End process | Ukončit úlohu, ukončit proces |
| Tamper Protection, Real-time protection | Ochrana před falšováním, ochrana v reálném čase |
| Core isolation, Memory integrity | Izolace jádra, integrita paměti |
| Notepad, Event Viewer, Disk Management | Poznámkový blok, Prohlížeč událostí, Správa disků |
| Apply, Cancel, Close | Použít, Zrušit, Zavřít |
| Reset to defaults, Restore | Obnovit výchozí nastavení, Obnovit |

Popisek akce má zpravidla infinitiv, např. „Připnout“. Průběhové hlášky mají
neutrální formu, např. „Načítání…“. U celých počtů má jednotné číslo pouze 1,
druhý tvar 2–4 a třetí tvar zbylé hodnoty včetně 0 a 21. Zachovávají se názvy
produktů, formátovací pole, zkratky, příkazy a intenzita bezpečnostních varování.

Názvy funkcí Microsoft Defenderu vycházejí z české dokumentace Zabezpečení Windows. [Ochrana před viry a hrozbami](https://support.microsoft.com/cs-cz/windows/security/threat-malware-protection/virus-and-threat-protection-in-the-windows-security-app)

## Aktualizace po změnách upstreamu

Příkazy se spouštějí z kořene repozitáře s Pythonem 3.10 nebo novějším.

```powershell
python -B -X utf8 scripts/check-cs.py audit --details
python -B -X utf8 scripts/check-cs.py export ../czech-catalog.json
# V katalogu upravte pouze pole cs.
python -B -X utf8 scripts/check-cs.py import ../czech-catalog.json
python -B -X utf8 scripts/check-cs.py import ../czech-catalog.json --apply
python -B -X utf8 -m unittest discover -s scripts -p 'test_cs_l10n.py'
git diff --check
```

Audit umí `--json` a export `--component`. Výstup pracuje s revizí HEAD
a aktuálním obsahem pracovního stromu. Nenulový návratový kód znamená
chybějící překlad, položku ke kontrole nebo chybu. Soubor katalogu je pracovní
artefakt mimo Git. ID vychází z cesty, typu, kontextu, zdrojového textu a
pořadí stejného výskytu v kontextu. U opakovaných výskytů import ověřuje také
pořadí zdrojových tokenů souboru mimo české překlady. Po změně zdroje nebo
přechodu ze staršího exportu u těchto výskytů vytvořte čerstvý katalog.
Existující český výraz widgetu vyžaduje ruční kontrolu. Import před zápisem
ověřuje také původní češtinu, formátovací pole, technické výrazy a zkratky
za tabulátorem. Opakování stejné dávky po úspěšném zápisu je bezpečné.

Při aktualizaci upstreamu projděte i nové vlastní větve podle jazyka a
pevné uživatelské popisky mimo překladová makra. Jednotlivé popisky
potvrďte v kontextu komponenty, zvlášť u varování a tlačítek s málo místem.

Pokud se změní znaky v paletách, použijte české soubory
`common/annotations/cs.xml` a `common/annotationsDerived/cs.xml` z vydání
CLDR 48.0.0. Doplňky pro novější znaky a symboly jsou ve skriptu. Bez
`--write` skript ověří, že vygenerovaný soubor odpovídá vstupům. [Unicode CLDR 48](https://cldr.unicode.org/downloads/cldr-48)

```powershell
python -B -X utf8 scripts/update-emoji-cs.py ../cldr/common/annotations/cs.xml ../cldr/common/annotationsDerived/cs.xml --write
```

## Kontrola změn

- Překlady jsou u volajících v `src/`, `common/`, `plugins/` a
  `ReShell/`. Společné změny jsou zejména v
  [i18n.rs](../common/src/i18n.rs), [tables.rs](../common/src/tables.rs) a
  [katalogu zkratek](../common/src/shortcuts/catalog.rs).
- [Audit](../scripts/check-cs.py) používá [tokenizer](../scripts/cs_l10n_rust.py),
  [katalog](../scripts/cs_l10n_catalog.py) a [testy importu](../scripts/test_cs_l10n.py).
  Palety jsou v [emoji_cs.rs](../plugins/topbar/src/emoji_cs.rs) a
  aktualizuje je [skript CLDR](../scripts/update-emoji-cs.py).
- Úplný seznam souborů včetně nových skriptů a testů vypíše
  `git status --short --untracked-files=all`.

Sestavení a kontrola na Windows s Rustem 1.95 a MSVC se řídí
[návodem repozitáře](agents/build-and-test.md).

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build-all.ps1
powershell -ExecutionPolicy Bypass -File scripts\check.ps1
cargo test --locked --workspace --no-fail-fast
cargo test --locked --manifest-path plugins/rust-search/Cargo.toml --no-fail-fast
python -B -X utf8 scripts/check-adr-lines.py
python -B -X utf8 scripts/check-zh-tw.py
```

Sestavení všech komponent a instalátoru pro revizi `d776c70a` prošlo
na Windows s Rustem 1.95.0 a MSVC. Výstup je `target/release/plugin-launcher.exe`.
Audit češtiny, 19 testů nástroje, kontrola tradiční čínštiny (Tchaj-wan) a
`git diff --check` prošly. Kontrola generátoru reprodukovala všech 2 010
řádků palet z uložených dat CLDR. Export a kontrolní import navrhly nula
změn.

Dva nové jednotkové testy ověřily sloučení názvů zástupců s katalogem
AppsFolder. Po opravách prošel také integrační test přepínání jazyka
a `cargo check` pro `rs-du`.

Poslední úplný běh pracovního prostoru měl 14 selhání v šesti testovacích
cílech. Všechna selhání se reprodukovala na výchozí revizi. Šlo o testy
registru, Plánovače úloh, WMI, pojmenovaných rour, oprávnění souborů a
interakcí s okny. Jeden test výměny běžícího instalátoru při předchozích
bězích selhal na obou revizích a při posledním běhu prošel.
Nové lokalizační testy prošly. V samostatném projektu `rust-search` prošlo
110 testů spouštěče. Serverový test pojmenované roury skončil na
`Access is denied` také na výchozí revizi.

`scripts/check.ps1` zastavil Clippy na původních výskytech
`clippy::nonminimal_bool` ve Správci úloh, Průzkumníku a hlavním panelu.
Samostatný Clippy pro vyhledávání hlásí původní `clippy::manual_range_contains`
v [quick.rs](../plugins/rust-search/src/quick.rs#L251).
Diagnostické běhy s vypnutím příslušného lintu na příkazové řádce prošly
pro všechny cíle obou projektů.
Kontrola ADR stále hlásí původních 301 řádků v
[bar_proc.rs](../plugins/topbar/src/bar_proc.rs). Změněný soubor
`plugins/topbar/src/fly/menus.rs` už je v limitu.

## Praktická kontrola

Praktická zkouška ve virtuálním Windows zůstává k dokončení podle rozhodnutí
uživatele. Hostitelská instalace WinRust neproběhla.

V testovacím Windows pořiďte kontrolní bod a spusťte sestavený instalátor.
Zkontrolujte přepnutí z češtiny do angličtiny a zpět, instalátor a varování,
hlavní panel, nabídku Start a její zástupce, Nastavení, Průzkumník,
Správce úloh, hledání, paletu emoji a další instalované nástroje. Při
měřítku 100 %, 125 %, 150 % a 200 % zkontrolujte ořez, čitelnost a vykreslení
diakritiky ve světlém i tmavém režimu. Při odinstalaci ověřte, že se vrátí
původní prostředí Windows. [Kontrolní seznam projektu](agents/qa.md)
