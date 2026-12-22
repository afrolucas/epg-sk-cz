# Vlastné EPG SK/CZ pre AquaPlay

Balík je samostatný GitHub projekt. Pracuje s oficiálnym iptv-org/epg grabberom, existujúci M3U playlist nemení. Obsahuje analýzu aktuálneho playlistu z 22.12.2026 a skript, ktorý ju opakuje pri každom behu. Nepublikuje programové údaje bez výslovnej konfigurácie povolení.

## Čo dostaneš

- config/settings.json: zdroje v poradí priorít, nastaviteľné povolené zdroje, tri dni, 40 % minimálne pokrytie.
- config/manual.json: explicitné väzby pre stanice bez xmltv_id. Nezamieňa regionálne vydania; HD/SD variant rovnakej stanice je predpoklad rovnakej programovej skladby, treba ho overiť.
- scripts/epg.py: načíta celý M3U, vyberie .sk a .cz ID, prehľadá všetky konfigurácie, vytvorí per-source custom *.channels.xml, spustí grab, zlučuje XMLTV.
- reports/: analýza po staniciach, všetky nájdené kandidáty, sumár zdrojov, výsledky testovania.
- tests/: základné jednotkové testy.
- .github/workflows/epg.yml: plánovanie 00:17 a 12:17 UTC (01:17/13:17 CET, 02:17/14:17 CEST), ručný beh, auditný artifact, autorizovaný Pages deploy.

## 1. Práva a bezpečnosť (najprv)

Unlicense na https://github.com/iptv-org/epg/blob/master/LICENSE sa týka kódu. Nie je automaticky licenciou textov EPG, databáz ani oprávnením masového sťahovania či verejného zverejnenia.
- webtv.sk: https://www.antik.sk/pages/webtv ; podmienky služby Antik TV GO https://web02.antik.sk/documents/view/172619f4-9b70-11e6-8733-005056b44b2b/786/ANTIK.TV.GO.01082022.VZP.PDF obmedzujú využitie služby na vlastnú potrebu. Presný rozsah práv k verejnému EPG API a jeho dátam nie je potvrdený.
- mujtvprogram.cz: https://www.mujtvprogram.cz/ ; právo pravidelného automatického sťahovania a verejnej redistribúcie sa nepodarilo overiť.
- m.tv.sms.cz: https://m.tv.sms.cz/ ; rovnaká neistota.
- horizon.tv: https://www.horizon.tv/ ; slovenský backend operátora, bez potvrdeného oprávnenia na redistribúciu. Navyše parser sťahuje detaily každej relácie; môže byť veľmi náročný. Povoľ iba po overení práv a limitov.
- programtv.onet.pl https://programtv.onet.pl/ a tv.blue.ch https://tv.blue.ch/ : práva ani živá dostupnosť pre naše ID neoverené.
- GitHub Pages typicky znamená verejnú dostupnosť súboru (aj z privátneho repozitára podľa plánu/nastavenia). Nezamieňaj neindexovanú URL so súkromným hostingom. Nepridávaj heslá ani streamové tokeny do repozitára.

Najprv od prevádzkovateľa potvrď povolený spôsob automatizovaného používania a zvlášť verejné šírenie. Neexistencia nájdeného zákazu nie je súhlas. Ak máš povolenie iba na lokálne využitie, použi lokálny server. Balík zámerne nevyplňuje approved_sources ani public_approved_sources. Ak je HTTP 403/429, rešpektuj odmietnutie/limit; neznižuj interval ani neobchádzaj ochrany.

## 2. Nasadenie na GitHub (audit bez generovania)

1. Rozbaľ ZIP. V GitHube vytvor nový repozitár epg-sk-cz, ideálne najskôr Private. Nepoužívaj fork, aby si nemal blokované plánovanie.
2. Pridaj celý obsah priečinka epg-sk-cz vrátane skrytého .github a .gitignore. GitHub Desktop alebo Git CLI je spoľahlivejší než webové nahrávanie skrytých priečinkov:

   ```bash
   git init
   git add .
   git commit -m "Initial SK CZ EPG"
   git branch -M main
   git remote add origin https://github.com/TVOJ-UCET/epg-sk-cz.git
   git push -u origin main
   ```

3. GitHub → Actions → SK-CZ EPG → Run workflow → main. Ak je tlačidlo vypnuté, povoľ Actions v Settings → Actions → General. V tomto režime nie je potrebný Pages ani povolenie zdrojov: iba statická analýza upstream konfigurácie a playlistu.
4. Po úspešnom behu otvor jeho Summary → Artifacts → coverage-analysis a skontroluj coverage.csv. Stĺpec preferred_candidate znamená kandidáta, nie úspešný živý grab.

## 3. Generovanie a GitHub Pages (len autorizované zdroje)

1. V config/settings.json vyplň approved_sources a public_approved_sources výhradne názvami zdrojov zo sources, ktoré dovoľujú tento spôsob využitia. Pre začiatok je technicky najlepším kandidátom mujtvprogram.cz (živý test úspešný pre Jednotku a ČT1), potom m.tv.sms.cz pre CZ. webtv.sk pri grab teste zlyhal; horizon.tv môže mať vysoký objem požiadaviek. Ak je povolených málo zdrojov, pokrytie môže ostať pod 40 %.
2. Ak máš potvrdené právo na verejnú redistribúciu, povoľ Pages v Settings → Pages → Build and deployment → Source = GitHub Actions. Pre public repository je Pages bežne dostupné, private podľa plánu.
3. Settings → Secrets and variables → Actions → Variables → New repository variable: PUBLISH_EPG = yes. Tento prepínač zapne generovanie aj publikovanie; neobchádza zoznam práv v config.
4. Commitni konfiguráciu, potom Actions → SK-CZ EPG → Run workflow. Nechaj job dobehnúť; čas sa líši podľa zdrojov.
5. Úspešný deploy zobrazí Pages URL. Príklad: https://TVOJ-UCET.github.io/epg-sk-cz/guide.xml ; voliteľný komprimovaný guide.xml.gz. Stav: /status.json. Otvor XML URL v prehliadači.
6. Kontrola: status.json obsahuje covered_ids, programmes a pre každý ID počty relácií, s akým zdrojom a akým deklarovaným jazykom, počet popisov a hodiny pokrytia. 40 % je ochrana pred publikovaním takmer prázdneho EPG, nie prísľub. Pri nižšom pokrytí pipeline zlyhá a predchádzajúci Pages deploy ostane nezmenený (môže časom zostarnúť). Zníž prah len vedome.
7. GitHub plán nie je garantovaný okamžitý čas; GitHub môže zmeškať beh a pri neaktivite public repozitára 60 dní plán vypnúť. Pravidelne kontroluj Actions a dátum status.json.

## 4. AquaPlay

V AquaPlay pridaj cez QR párovanie nový M3U playlist, pôvodný nechaj pre prípad návratu.
- Playlist URL: https://iptv-org.github.io/iptv/index.m3u
- Guide (EPG) URL: https://TVOJ-UCET.github.io/epg-sk-cz/guide.xml (nahraď reálnou adresou).
- Playlist name: IPTV SK CZ EPG.
Stlač Send to TV a načítaj guide. Skús Jednotku / ČT1 / TA3 podľa status.json. Ak aplikácia preferuje vložený US guide, alebo nevie spojiť explicitný guide, vytvor si kontrolný M3U s nezmenenými riadkami a zmeň len prvú hlavičku na #EXTM3U x-tvg-url="NOVÁ_URL"; takýto playlist udržuj samostatne a nezabudni ho pravidelne obnovovať. Kompatibilita AquaPlay je založená na XMLTV ID, na konkrétnom TV neotestovaná.

## 5. Alternatíva bez verejného publikovania (Windows, Linux/Raspberry Pi)

Nainštaluj Python 3.12 a Node.js 24 LTS (testované na Node 24.24). Na Windows PowerShell, v koreňovom priečinku:
```powershell
$ref = (Get-Content config/settings.json | ConvertFrom-Json).upstream_ref
New-Item -ItemType Directory -Force upstream
curl.exe -fL "https://codeload.github.com/iptv-org/epg/tar.gz/$ref" -o upstream.tar.gz
tar -xzf upstream.tar.gz --strip-components=1 -C upstream
Push-Location upstream
npm ci --no-audit --no-fund
Pop-Location
python scripts/epg.py plan --upstream upstream
```
Po overení práv na lokálne automatizované používanie vyplň iba approved_sources, bez povolenia verejného zverejnenia.
```powershell
python scripts/epg.py build --upstream upstream
python -m http.server 3000 --bind 0.0.0.0 --directory output/public
```
V AquaPlay zadaj http://IP-PC:3000/guide.xml. PC a TV musia byť v tej istej LAN, firewall povoľ iba z domácej siete; žiaden port forwarding. PC/RPi musí byť zapnutý. Na Windows nastav Task Scheduler na opakovanie každých 12 h: Program python.exe (úplná cesta), argumenty scripts/epg.py build --upstream upstream, Start in = koreň projektu. Na Linuxe použi cron 17 0,12 * * * s absolútnymi cestami; HTTP server spusti ako službu. Lokálny build zapisuje najprv do staging a presunie výsledky do output/public až po úspešnej kontrole pokrytia. Pages je tiež chránený zlyhaním jobu.

## 6. Jazyk, duplicity, rozsah

- SK .sk preferuje sk, český .cz preferuje cs (ISO 639-1). Zdrojový lang sa neprepisuje a nie je preklad; je to deklarácia upstreamu.
- Predvolená allow_other_language=false nepovolí kandidátov s iným deklarovaným jazykom. Ak ju zmeníš na true, zdroj v nesprávnom jazyku môže vyplniť medzeru; nejde o preklad.
- Jednoduchá konzervatívna heuristika odstraňuje niektoré očividne opačné popisy, no nedokáže zaručiť správnosť. Pre plnú kontrolu treba overovať vzorky z každého zdroja a prípadne nasadiť spoľahlivejší detektor, napr. fastText/lingua. Mená, názvy filmov a krátke texty môžu byť viacjazyčné.
- Zdroj s preferovaným jazykom a vyššou prioritou vyhráva; neskorší zdroj môže vyplniť neprekrývajúce sa medzery. Pri akomkoľvek časovom prekrytí sa nižšia priorita zahodí (aj pri mierne inom rozvrhu). Neponecháva duplicitný channel ID. Časy sa porovnajú v UTC; pôvodné offsety ostávajú v XMLTV.
- --days=3 znamená tri dátumy podľa grabbera. Súbor je obmedzený na práve bežiace a budúce relácie začínajúce počas nasledujúcich 72 hodín; nie každý zdroj dodá plných 72 h. Žiadne programy sa nedopočítavajú.
- M3U zahŕňa celý svet, tento EPG zámerne iba .sk/.cz. Neposkytuje ani neoveruje funkčnosť streamov. Regionálne vydania nepáruj iba podľa podobného názvu.
- Upstream je pripnutý na commit kvôli reprodukovateľnosti; pri zmene upstreamu skontroluj novú verziu a aktualizuj upstream_ref a prípadné mapovanie. Ak zdroj prestane fungovať, zmeň povolené zdroje a priority po overení.

## Primárne zdroje

- https://github.com/iptv-org/epg/blob/master/README.md (custom channel list, options)
- https://github.com/iptv-org/epg/blob/master/SITES.md (stav konektorov)
- https://iptv-org.github.io/iptv/index.m3u
- https://github.com/AquaPlayIPTV/aquaplay-samsung
- https://aquaplay.live/pair.html
- https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages
- https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule
