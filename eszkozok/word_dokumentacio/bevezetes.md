# Bevezetés

## A feladat és a cél

A projekt témája a Projektötletek 29. pontja: egy Windowsos asztali alkalmazás, amely
alaprajzon méri és hőtérképen mutatja a wifi jelerősségét. A program arra ad választ,
hol gyenge a jel egy lakásban vagy egy iskolai szinten, hova érdemes tenni a routert,
és melyik csatornát érdemes használni.

A mindennapi gyakorlatban a wifi lefedettségét a telefon csíkjaiból tippeljük meg. A
jelerősség viszont szobánként más, a falak csillapítják, és a szomszéd hálózatok is
zavarják. A program ezt a tippelést méréssel és egy, a mérésekből betanított fizikai
modellel váltja ki.

A program öt dolgot csinál:

1. **Mér:** az alaprajzon kattintott pontokban megméri a jelerősséget.
2. **Térképez:** a mért pontokból hőtérképet készít az egész alaprajzra.
3. **Elemez:** kiszámolja a lefedettséget és a gyenge szobákat.
4. **Tervez:** fizikai modellt tanít a mérésekre, és ezzel megkeresi a legjobb
   routerhelyet; a próba-routerrel bármely helyet ki lehet próbálni.
5. **Csatornát ajánl** a környező hálózatok alapján.

A gépi tanulásos rész azt méri meg, mennyire pontosan jósol a modell olyan helyen,
ahol nem mértünk, és összehasonlítja három egyszerűbb módszerrel.

## A dokumentum felépítése

A dokumentum elején a tartalomjegyzék, az ábrajegyzék és a táblázatjegyzék áll. Az
ábrajegyzék és a táblázatjegyzék azért kell, mert a dokumentum sok képernyőképet,
diagramot és táblázatot tartalmaz, és ezekre a szöveg többször hivatkozik; a jegyzékből
oldalszám szerint gyorsan megtalálhatók. Minden ábra és táblázat sorszámot és címet
kapott, így a bemutatón is egyértelműen lehet hivatkozni rájuk (például „lásd a 12. ábrát”).

A fejezetek sorrendje a munka logikáját követi:

1. **Bevezetés:** mi a feladat, hogyan teljesülnek a követelmények, és hogyan épül fel a program.
2. **Döntések és indoklásuk:** minden fontos döntésnél miért ez lett, és mi volt a másik lehetőség.
3. **Mit használtam és miért:** a felhasznált könyvtárak és nyelvi elemek.
4. **Algoritmusok:** a mérés, a terjedési modell, a hőtérkép, a csatornaelemzés, a
   felület és a gépi tanulás részletesen, levezetéssel és eredményekkel.
5. **Tesztelés, korlátok, bemutatás:** az automatikus tesztek, a program határai és a
   bemutató menete a várható kérdésekkel.
6. **Az MI-eszközök használata:** melyik eszközt mire használtam, milyen kéréseket adtam,
   mit kaptam, és mit ellenőriztem saját magam.
7. **Összefoglalás és források**, végül két **függelék**: a függvények modulonként és a
   `modell.py` sorról sorra magyarázva.

## A követelmények teljesítése

Az alábbi táblázat a tanári követelményeket és azt mutatja, hol teljesülnek.

| Követelmény | Hogyan teljesül | Hol található |
|---|---|---|
| Python nyelv | a teljes program Python 3.12-ben készült | `wifiterkep` csomag |
| Több tanult programozási elem | függvények, osztályok (`dataclass`, öröklődés), saját kivételek, fájlkezelés (JSON, CSV, TXT), modulok, szálkezelés, `subprocess` | Mit használtam és miért fejezet |
| Strukturált és dokumentált | 11 modul öt rétegben, minden függvény elején leírás (docstring) | Programszerkezet, A. függelék |
| Reprodukálható és futtatható | `requirements.txt`, `Inditas.bat`, két beépített demó, az ML-eredmények szkriptje | README |
| Érdemi saját munka | a téma, a követelmények, a döntések, a kipróbálás és az ellenőrzés | Az MI-eszközök használata fejezet |
| GitHub, fokozatos fejlődés | a fejlesztés lépésenként, magyar commit-üzenetekkel | GitHub-repó |
| README, csomaglista, eredmények, ábrák | `README.md`, `requirements.txt`, `eredmenyek` mappa | repó |
| MI-használat dokumentálása | eszköz, feladatok, promptok, eredmények, ellenőrzés | `AI_USAGE.md`, Az MI-eszközök használata fejezet |
| Gépi tanulás (javasolt) | probléma, adatforrás, előkészítés, modell, tanítás és tesztelés, mutatók, értelmezés, négy módszer összehasonlítása | Algoritmusok fejezet, Gépi tanulás alfejezet |
| Prezentáció és demonstráció | 20 diás bemutató előadói jegyzetekkel, élő demó forgatókönyvvel | `dokumentacio/Prezentacio.pptx` |

## Fogalmak és rövidítések

| Fogalom | Jelentése |
|---|---|
| dBm | a jelerősség mértékegysége: decibel 1 milliwatthoz képest; a −40 dBm erős, a −80 dBm gyenge jel |
| RSSI | a wifi-adapter által mért jelerősség (Received Signal Strength Indicator) |
| küszöb | az a jelszint, amely felett egy pont „lefedettnek” számít; alapból −67 dBm |
| lefedettség | az alaprajz hányad részén éri el a jel a küszöböt |
| SSID | a wifi-hálózat neve |
| csatorna | a frekvenciasáv egy szelete; 2,4 GHz-en az 1., 6. és 11. nem fed át |
| IDW | inverz távolsággal súlyozás: a közeli mérések súlyozott átlaga |
| többfalas modell | a jel csillapodása a távolsággal és a falakkal (Motley–Keenan-féle modell) |
| A, n, L | a modell három száma: jel 1 m-en, a távolsági kitevő, egy fal csillapítása |
| RMSE, MAE | átlagos hiba dB-ben (négyzetes, illetve abszolút) |
| R² | a jel ingadozásának mekkora részét magyarázza a modell |
| LOOCV | leave-one-out keresztvalidáció: minden pontot egyszer kihagyunk, és azt jósoljuk |

## Programszerkezet

A program öt rétegre épül, és minden réteg csak az alatta lévőket használja. Alul az
alaprajz és az adatok, felettük a mérés, a modell és a hőtérkép, aztán az elemzés,
legfelül a felület.

![A programszerkezet: öt réteg, a felület hívja a logikát](../../eredmenyek/programszerkezet.png)

| Fájl | Mit csinál |
|---|---|
| `main.py`, `Inditas.bat` | elindítja a programot |
| `gui.py`, `gui_rajz.py` | az ablak négy füllel, a rajzok, a mérés háttérszálon |
| `elemzes.py` | minden számítás egy hívásban, szöveges riport, próba-router |
| `ertekeles.py` | gépi tanulás: keresztvalidáció, a módszerek összehasonlítása |
| `demo.py` | két bemutató projekt szimulált mérésekkel |
| `terkep.py` | hőtérkép (IDW vagy modell), lefedettség, gyenge szobák |
| `modell.py` | terjedési modell, routerhely becslése, routerjavaslat |
| `csatorna.py` | csatornák átfedése, zavar, ajánlás |
| `meres.py` | a `netsh` futtatása és feldolgozása, 5 mintás mérés, szimulált mérő |
| `adatok.py` | adatszerkezetek, mentés JSON-ba és CSV-be |
| `alaprajz.py` | szobák, ajtók, falak, falszámlálás |
| `ml_kiertekeles.py` | a gépi tanulásos eredmények és ábrák újraelőállítása |

A számoló modulok semmit nem tudnak a felületről, ezért ablak nélkül, automatikus
tesztekkel ellenőrizhetők. A felület egyetlen ablak négy füllel: Mérés, Hőtérkép,
Csatornák és Riport.

![A főablak vázlata: felső sáv, négy fül, a rajz és az állapotsor](../../eredmenyek/fablak_vazlat.png)

# Döntések és indoklásuk

Ez a fejezet azt magyarázza el, miért úgy készült a program, ahogy. Minden fontos
döntésnél le van írva, mi volt a választás, és mi szólt mellette.

## Asztali alkalmazás Pythonban, customtkinter felülettel

A wifi mérése a gép saját adapterén történik, ezért asztali alkalmazás kell, nem
weboldal. A customtkinter a tárgyban tanult tkinterre épül, de modernebb a kinézete,
és a matplotlib-rajzok közvetlenül beágyazhatók az ablakba.

## Mérés a Windows netsh parancsával

A `netsh wlan show interfaces` minden Windowson megvan, nem kell hozzá telepítés vagy
rendszergazdai jog. A program elsőként az `Rssi` sort olvassa, mert az pontos dBm-érték.
Egy valódi mérés megmutatta, hogy a százalékból átváltott érték (−60 dBm) 6 dB-lel
eltér a pontostól (−66 dBm); a százalékot ezért csak akkor használja, ha nincs `Rssi`.

## Öt minta egy ponton, háttérszálon

A jelerősség folyamatosan ingadozik, ezért egy ponton öt mintát veszünk, és az
átlagot és a szórást mentjük. A mérés így kb. 5 másodperc, ezért háttérszálon fut,
hogy az ablak közben ne fagyjon le. A tkinter csak a saját szálából hívható, ezért a
háttérszál az eredményt egy sorba (`queue`) teszi, a főablak pedig 100 ms-onként
kiolvassa.

## A Motley–Keenan-féle többfalas modell

Három lehetőség volt. A puszta távolságmodell (log-distance) nem tud a falakról, pedig
épületben ezek okozzák a legnagyobb különbségeket. A sugárkövetéses (ray tracing)
szimuláció pontosabb lehetne, de ismerni kellene minden fal anyagát, és sokkal
bonyolultabb. A többfalas modell a kettő között van: a távolság mellett a falak
számát is figyelembe veszi, mégis csak három számot kell megtanulni. Ráadásul ezekben
a számokban lineáris, ezért kevés mérésből, gyorsan és pontosan betanítható.

## Korlátos legkisebb négyzetek

A modell betanítása lineáris regresszió. A szabad megoldás kevés mérésnél fizikailag
értelmetlen lehet, például negatív falcsillapítás jöhet ki. A korlátos változat
(`scipy.optimize.lsq_linear`) ugyanazt a hibát minimalizálja, de A, n és L a
fizikailag értelmes tartományban marad.

## Kétféle hőtérkép

Az IDW semmit nem feltételez az épületről, csak a mérések súlyozott átlaga. A fizikai
modell a betanított képletből számol, ezért a falak hatását is mutatja. Mindkettő
megvan, mert így látszik, mennyit ad hozzá a modell: a gépi tanulásos összehasonlítás
ezt számokkal is megmutatja.

## Rácskeresés és kimerítő keresés

Ha a router helye nem ismert, a program 1 méteres rácson minden lehetséges helyre
betanítja a modellt, és a legkisebb hibájú hely nyer. A routerjavaslat ugyanígy minden
jelölt helyet kipróbál. A keresési tér kicsi (néhány tucat vagy száz hely), ezért a
teljes keresés gyors, egyszerű, és biztosan a rács legjobb pontját adja. A jelöltek
legalább 0,3 m-re vannak a falaktól és az ajtóktól, mert egy korábbi hiba miatt a
javaslat a falra került.

## Összegzés milliwattban a csatornáknál

A dBm logaritmikus egység, ezért két zavaró jel erősségét nem lehet közvetlenül
összeadni. A program a jeleket milliwattra váltja, a csatornák átfedésével súlyozva
összeadja, majd visszaváltja dBm-re.

## A −67 dBm-es küszöb

Ez a videóhíváshoz és a hanghíváshoz általában ajánlott legkisebb jelszint. A
csúszkával a felhasználó átállíthatja.

## Szimulált bemutató

A demók egy ismert „igazi” modellből számolják a jelet, véletlen zajjal. Két előnye
van: a program wifi nélkül is bemutatható, és mivel a helyes válasz ismert, ellenőrizni
lehet vele, hogy a betanítás visszaadja-e a beállított számokat.

## Leave-one-out keresztvalidáció

A tanítási hiba nem mutatja meg, hogyan teljesít a modell új helyen, mert azokon a
pontokon tanult. Egy 80/20-as felosztásnál 23–46 pontból csak 5–9 tesztpont maradna,
és az eredmény a sorsolástól függne. A leave-one-out minden pontot pontosan egyszer
tesztel, és a tanítás mégis szinte minden adatot felhasznál.

## A kód egyszerűsítése

Az első teljes változat kb. 2800 sor és 75 teszt volt, haladó numpy-megoldásokkal.
Ezt nehéz lett volna bemutatni és elmagyarázni, ezért a kód közepes mértékben
egyszerűsödött: megmaradt a mérés, a hőtérkép, a modell betanítása, a routerjavaslat
és a csatornaajánlás, de rövid, kommentelt függvényekkel. A technikai összetettség
így megmaradt, a kód pedig követhető lett.

## Ajtók, ablakok és a próba-router

Az alaprajz tervrajzszerű lett ajtókkal és ablakokkal, mert így valósághű, és az
ajtónyílásban a program nem számol falat. A próba-router egy félreértésből született:
a „Router valódi helye” jelölő áthelyezése nem viszi át a routert, csak megmondja a
programnak, hol van. A próba-router viszont megmutatja, mi lenne, ha máshova tennénk.

![A demó újramérése a próba-router helyéről: a jósolt 86% helyett 87% jön ki](../../eredmenyek/demo_ujrameres.png)
