# Wi-Fi Térkép: a projekt állapota

Készítette: Dancsák Adrián Attila (RKMQ3A) · Haladó Programozás, félévi projekt

## Összefoglaló

A program elkészült és működik: a logika, a grafikus felület és a dokumentáció kész,
27 automatikus teszt fut hiba nélkül. A kódot a bemutathatóság miatt egyszerűsítettük:
kb. 1900 sor (a szkriptekkel), minden függvény elején rövid leírással. Hátra a valódi épületben végzett
mérés és a bemutató begyakorlása van.

A téma a Projektötletek 29. pontja: Windowsos asztali alkalmazás, amely alaprajzon méri
és hőtérképen mutatja a wifi jelerősségét, routerhelyet javasol, és csatornát ajánl.

## Elkészült

A kód kb. 1900 sor Python, két részre bontva: a számoló logikára és a felületre. A
logika felület nélkül is tesztelhető.

| Rész | Tartalom | Állapot |
|---|---|---|
| Mérés | `netsh` kimenet feldolgozása, 5 mintás átlag és szórás, szimulált mérő a wifi nélküli bemutatóhoz | kész, valódi wifin kipróbálva |
| Hőtérkép | IDW és fizikai modell, lefedettség, gyenge szobák | kész |
| Terjedési modell | betanítás a mérésekre, routerhely becslése, routerjavaslat | kész |
| Csatornaelemzés | zavar csatornánként 2,4 és 5 GHz-en, ajánlott csatorna | kész |
| Gépi tanulás | a modell kiértékelése leave-one-out keresztvalidációval, 4 módszer összehasonlítása (RMSE, MAE, R²), tanulási görbe | kész |
| Grafikus felület | customtkinter, egy ablak négy füllel, tervrajzszerű alaprajz ajtókkal és ablakokkal, beágyazott matplotlib, mérés háttérszálon, saját logó, próba-router („mi lenne, ha ide tenném?”) | kész |
| Mentés, export | projekt JSON-ba, mérések CSV-be, riport TXT-be, hőtérkép PNG-be | kész |
| Tesztek | 27 unittest, a mérési tesztek valódi, rögzített `netsh` kimeneten | mind hiba nélkül fut |
| Dokumentáció | `README.md`, `DOKUMENTACIO.md` függvénylistával, `HASZNALATI_UTMUTATO.md`, `AI_USAGE.md`, PDF-ek, GitHub-repó | kész |

Két bemutató alaprajz is készült (egy 11 × 7 m-es lakás és egy 40 × 16 m-es oktatási
szint), szimulált mérésekkel, így minden funkció wifi nélkül is bemutatható.

## Programszerkezet

A program öt rétegre épül, és minden réteg csak az alatta lévőket használja.

![A programszerkezet: öt réteg, a felület hívja a logikát](eredmenyek/programszerkezet.png)

A számoló modulok semmit nem tudnak a felületről, ezért ablak nélkül, automatikus
tesztekkel ellenőrizhetők. A felület a számítást az `elemzes.py`-on keresztül kéri;
közvetlenül csak a mérést, a mentést és a routerjavaslatot indítja.

## Mi mit csinál

A `wifiterkep` csomag minden fájlja egyetlen feladatot lát el; a számoló fájlok semmit
nem tudnak a felületről.

| Fájl | Mit csinál | Fontos függvények, osztályok |
|---|---|---|
| `main.py`, `Inditas.bat` | elindítja a programot | – |
| `gui.py` | az ablak négy füllel, a mérés háttérszálon, mentés | `App`, `frissites()`, `meres_inditasa()` |
| `gui_rajz.py` | színek, az alaprajz rajza ajtókkal és ablakokkal | `alaprajz_rajzolasa()`, `ajto_rajzolasa()` |
| `elemzes.py` | minden számítás egy hívásban, szöveges riport | `elemzes()`, `proba_router()`, `riport()` |
| `ertekeles.py` | gépi tanulás: keresztvalidáció, a módszerek összehasonlítása | `osszehasonlitas()`, `tanulasi_gorbe()` |
| `demo.py` | két bemutató projekt szimulált mérésekkel | `demo_projekt()` |
| `terkep.py` | hőtérkép (IDW vagy modell), lefedettség, gyenge szobák | `idw()`, `lefedettseg()` |
| `modell.py` | terjedési modell, routerhely becslése, routerjavaslat | `illesztes()`, `router_becslese()`, `routerjavaslat()` |
| `csatorna.py` | csatornák átfedése, zavar, ajánlás | `zavar_csatornankent()`, `ajanlott_csatorna()` |
| `meres.py` | `netsh` futtatása és feldolgozása, 5 mintás mérés, szimulált mérő | `ValodiMero`, `SzimulaltMero`, `pont_merese()` |
| `adatok.py` | adatszerkezetek, mentés JSON-ba és CSV-be | `MeresiPont`, `Projekt` |
| `alaprajz.py` | szobák, ajtók, falak, falszámlálás | `Alaprajz`, `falak_szama()`, `kivonas()` |

Minden függvény egymondatos leírása a `DOKUMENTACIO.md` 7. fejezetében és a kódban, a
függvények elején is ott van.

Egy mérés útja a kattintástól a térképig:

1. A `gui.py` észleli a kattintást az alaprajzon (`kattintas()`).
2. Háttérszálon elindul a mérő `pont_merese()` függvénye: 5 minta, átlag, szórás.
3. Az eredmény egy sorba (`queue`) kerül; a főablak 100 ms-onként innen veszi ki
   (`sor_figyelese()`).
4. Az új ponttal lefut az `elemzes.elemzes()`: modell, hőtérkép, lefedettség, gyenge
   szobák, csatornák.
5. Minden fül újrarajzolódik. A *Routerjavaslat* gomb a `modell.routerjavaslat()`-ot
   hívja.

## Az algoritmusok röviden

A program lényege a terjedési modell: a mérésekből megtanulja, mennyire gyengül a jel
a távolsággal és a falakon át, és ebből tervez.

```
jel(d, k) = A − 10 · n · log₁₀(d) − L · k
```

- **Modellillesztés:** az A, n, L értékét korlátos legkisebb négyzetek módszerével
  (`scipy lsq_linear`) számolja ki, hogy fizikailag értelmes tartományban maradjanak. A
  falak számát szakaszmetszéssel számolja; az ajtónyílásban nincs fal.
- **Routerhely becslése:** ha nincs megadva, rácskereséssel: minden jelölt helyre
  betanítja a modellt, a legkisebb hibájú nyer.
- **Routerjavaslat:** minden jelölt helyet kipróbál a betanított modellel; az nyer, ahol
  a legnagyobb terület éri el a küszöböt (alapból −67 dBm).
- **Próba-router:** ugyanez a modell egy kézzel lerakott routerhellyel: megmutatja, mi
  lenne, ha oda tennénk. A demóban újramérve ellenőrizhető: a konyhára 86%-ot jósol, a
  mérés 87%.
- **Hőtérkép:** IDW (inverz távolsággal súlyozás) vagy a modell; ebből jön a
  lefedettség és a gyenge szobák listája.
- **Csatornaelemzés:** a környező hálózatok zavarát mW-ban összegzi, a csatornák
  átfedésével súlyozva.
- **Gépi tanulás:** a modell betanítása lineáris regresszió; a kiértékelés
  leave-one-out keresztvalidációval. Új helyen a többfalas modell ±0,8 dB-t téved
  (ennyi a mérési zaj is), az IDW ±6,7 dB-t, a mérések átlaga ±14,1 dB-t.

Az alap algoritmus a **Motley–Keenan-féle többfalas terjedési modell** (multi-wall
model), amely a log-távolságos útcsillapítási modellt (log-distance path loss)
egészíti ki a falak csillapításával.

| Feladat | A módszer pontos neve | Hol a kódban |
|---|---|---|
| Jelterjedés | Motley–Keenan többfalas modell (log-distance path loss + falcsillapítás) | `Modell.jel()` |
| Modellillesztés | korlátos lineáris legkisebb négyzetek módszere (bounded least squares) | `modell.illesztes()` |
| Routerhely becslése | rácskeresés (grid search) | `modell.router_becslese()` |
| Routerjavaslat | kimerítő keresés a jelölt helyeken, a lefedettség maximalizálása | `modell.routerjavaslat()` |
| Hőtérkép | inverz távolsággal súlyozás (IDW, Shepard-módszer) vagy a modell | `terkep.idw()` |
| Falszámlálás | szakaszmetszés-teszt vektoriális szorzattal, ajtónyílások kivágásával | `alaprajz.szakaszok_metszik()` |
| Csatornaelemzés | átfedéssel súlyozott zavar-összegzés mW-ban | `csatorna.zavar_csatornankent()` |
| Kiértékelés | leave-one-out keresztvalidáció; RMSE, MAE, R² | `ertekeles.osszehasonlitas()` |

A bemutató alaprajzokon a betanítás visszaadja a beállított számokat, és a javasolt
routerhely javít a lefedettségen:

| | Lakás | Oktatási szint |
|---|---|---|
| Igazi / betanított n | 2,8 / 2,75 | 3,0 / 3,01 |
| Igazi / betanított falcsillapítás | 6,0 / 5,93 dB | 5,0 / 5,15 dB |
| Becsült routerhely hibája | 0,71 m | 0,50 m |
| Lefedettség a mostani routerrel | 62% | 23% |
| Lefedettség a javasolt helyen | 91% | 35% |

A szimulált mérések ugyanabból a modellből készültek, ezért itt a modell kedvező
helyzetben van. Valódi épületben a pontosság még ellenőrizendő.

## Mi van még hátra

A legfontosabb hátralévő lépés egy valódi épületben végzett méréssorozat, mert eddig a
modellt csak szimulált adatokon ellenőriztük.

- [ ] Egy valódi szint (pl. az iskola egy emelete vagy otthon) alaprajzának elkészítése,
  20–30 pont lemérése, és a modell ellenőrzése valódi méréseken
- [ ] A felület végigpróbálása kézzel
- [ ] Az `AI_USAGE.md` „Saját ellenőrzés” részének kitöltése
- [ ] A bemutató begyakorlása a használati útmutató forgatókönyve alapján

## Ismert korlátok

Ezek nem akadályozzák a beadást, a dokumentáció mindegyiket leírja.

- A `netsh` kimenetének feldolgozása csak angol nyelvű Windowson van ellenőrizve.
- A Windows a jelerősséget csak néhány másodpercenként frissíti, ezért egy ponton a
  minták szórása gyakran 0.
- A modell egyszerűsít: minden fal egyformán csillapít, emeletet és bútort nem vesz
  figyelembe; az ajtókat nyitott nyílásnak veszi.
- A routerjavaslat egy routerre szól, és a router bármelyik szobába kerülhet
  (fürdőszobába is).
