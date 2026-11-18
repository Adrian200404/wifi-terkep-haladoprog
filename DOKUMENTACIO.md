# Wi-Fi Térkép: dokumentáció

Készítette: Dancsák Adrián Attila (RKMQ3A) · Haladó Programozás, félévi projekt

## 1. A feladat

A program arra ad választ, hol gyenge a wifi egy lakásban vagy egy iskolai
szinten, és hova kellene tenni a routert:

1. **Mér**: az alaprajzon kattintott pontokban megméri a jelerősséget.
2. **Térképez**: a mért pontokból hőtérképet készít az egész alaprajzra.
3. **Elemez**: kiszámolja a lefedettséget és a gyenge szobákat.
4. **Tervez**: fizikai modellt tanít a mérésekre, és ezzel megkeresi a legjobb routerhelyet.
5. **Csatornát ajánl** a környező hálózatok alapján.

## 2. Mit használtam és miért

| Eszköz | Mire | Miért |
|---|---|---|
| `subprocess` | a `netsh wlan` parancs futtatása | a Windows ezzel adja meg a wifi adatait, telepítés nélkül |
| szövegfeldolgozás (`partition`, `split`) | a `netsh` kimenetének „Kulcs : érték” sorai | egyszerű és érthető |
| `statistics` | átlag és szórás egy pont 5 mintájából | a jel folyamatosan ingadozik |
| `dataclasses` | mérési pont, hálózat, projekt, modell | rövid, olvasható osztályok |
| `json`, `csv` | projekt mentése, mérések exportja | ember által is olvasható fájlok |
| saját kivételek (`MeresiHiba`, `AdatHiba`, `AlaprajzHiba`) | hibakezelés | a felület üzenetet ír, nem omlik össze |
| `numpy` | a hőtérkép rácsa, sok pont egyszerre | gyors és tömör |
| `scipy.optimize.lsq_linear` | a modell betanítása | korlátos legkisebb négyzetek egy hívással |
| `matplotlib` | hőtérkép, oszlopdiagram | beágyazható a tkinter ablakba |
| `customtkinter` | a felület | a tanult tkinterre épül, modern kinézettel |
| `threading` + `queue` | mérés a háttérben | a mérés 5 s, közben ne fagyjon le az ablak |
| `unittest` | tesztek | beépített, bizonyítja a számítások helyességét |

## 3. Algoritmusok

Az alap algoritmus a **Motley–Keenan-féle többfalas terjedési modell**
(multi-wall model): a log-távolságos útcsillapítási modell (log-distance path
loss) kiegészítve a falak csillapításával.

| Feladat | Módszer | Hol a kódban |
|---|---|---|
| Jelterjedés | Motley–Keenan többfalas modell | `modell.Modell.jel()` |
| A modell betanítása | korlátos lineáris legkisebb négyzetek módszere | `modell.illesztes()` |
| Routerhely becslése | rácskeresés (grid search) | `modell.router_becslese()` |
| Routerjavaslat | kimerítő keresés a jelölt helyeken, a lefedettség maximalizálása | `modell.routerjavaslat()` |
| Hőtérkép | inverz távolsággal súlyozás (IDW, Shepard-módszer) vagy a modell | `terkep.idw()`, `Modell.jel()` |
| Falszámlálás | szakaszmetszés vektoriális szorzattal | `alaprajz.szakaszok_metszik()` |
| Csatornaelemzés | átfedéssel súlyozott zavar-összegzés mW-ban | `csatorna.zavar_csatornankent()` |

### 3.1 Mérés (`meres.py`)

A `netsh wlan show interfaces` kimenetének minden sorát az első kettőspontnál
vágjuk ketté (`sor.partition(":")`), mert az értékben is lehet kettőspont (a
BSSID-ben). A jelerősség az `Rssi` sorból jön dBm-ben; ha nincs ilyen sor, a
százalékos `Signal` sorból: `dBm = % / 2 − 100`. Ezen a gépen mérve a 80% átváltva
−60 dBm lenne, a valódi Rssi viszont −66 dBm, ezért az Rssi az elsődleges.

Egy ponton 5 mintát veszünk 1 másodpercenként, és átlagot és szórást számolunk.
A `Mero` alaposztálynak két leszármazottja van: a `ValodiMero` a netsh-t
használja, a `SzimulaltMero` a demóban a modellből számol, zajjal.

### 3.2 A terjedési modell (`modell.py`)

```
jel(d, k) = A − 10 · n · log10(d) − L · k
```

| Jel | Jelentés | Megengedett tartomány |
|---|---|---|
| A | a jel 1 méterre a routertől (dBm) | −90 … 0 |
| n | milyen gyorsan gyengül a jel a távolsággal | 1,5 … 6 |
| L | egy fal csillapítása (dB) | 0 … 20 |
| d | távolság a routertől (m), legalább 0,5 | |
| k | a közbeeső falak száma | |

**Betanítás.** Minden mérés egy egyenlet: `mért jel = A·1 + n·(−10·log10 d) + L·(−k)`.
Ezt mátrixosan írjuk: `y ≈ X · [A, n, L]`. A `lsq_linear` azt az [A, n, L]-t keresi
meg, amelynél a hibák négyzetösszege a legkisebb, és közben a fenti tartományban
tartja őket; korlát nélkül kevés pontnál értelmetlen eredmény jöhetne ki (pl.
negatív falcsillapítás). Ha egyik mérés sem lát falon át, L-t 5 dB-re állítjuk.

**Falszámlálás** (`alaprajz.py`). A falakat a szobák éleiből számoljuk; az egy
vonalra eső, átfedő éleket egy fallá vonjuk össze, hogy két szoba közös fala
egyszer számítson. Két szakasz akkor metszi egymást, ha mindkettő végpontjai a
másik egyenesének két különböző oldalán vannak (a vektoriális szorzatok előjele
ellentétes).

**Routerhely becslése.** Ha nincs megadva a router helye: minden 1 méteres
rácsponton betanítjuk a modellt, és az a hely nyer, ahol a legkisebb a hiba.

**Routerjavaslat.** A betanított A, n, L értékekkel minden jelölt helyre kiszámoljuk
a jelet az épület fél méteres rácspontjain, és az a hely nyer, ahol a legtöbb pont
éri el a küszöböt. A jelöltek legalább 0,3 m-re vannak a falaktól (egy pontosan
falon álló router „nem menne át” azon a falon, és ez torzítaná az eredményt).

### 3.3 Hőtérkép (`terkep.py`)

**IDW:** `becslés = Σ (súly · mért érték) / Σ súly`, ahol `súly = 1 / távolság²`.
A közelebbi mérés többet számít. A program minden mérési pontra egyszer végigmegy,
és a súlyokat a rács összes cellájára egyszerre (numpy) adja hozzá.

**Fizikai modell:** a betanított modell becslése minden cellára; a falak „árnyéka”
is látszik rajta.

A **lefedettség** a küszöb (alapból −67 dBm) feletti cellák aránya, a **gyenge
szobák** azok, ahol a becsült átlagjel a küszöb alatt van.

### 3.4 Csatornaelemzés (`csatorna.py`)

```
zavar(c) = Σ átfedés(c, cᵢ) · 10^(dBmᵢ / 10)      [mW]
```

mW-ban kell összegezni, mert a dBm logaritmikus: két −70 dBm-es jel együtt
−67 dBm. 2,4 GHz-en a csatornák 5 MHz-re vannak egymástól, de 20 MHz szélesek,
ezért `átfedés = max(0, 1 − |különbség MHz-ben| / 20)`; az ajánlás az 1, 6, 11
közül a legkevésbé zavart. 5 GHz-en csak az azonos csatorna zavar. A saját
hálózat nem számít.

### 3.5 Felület (`gui.py`)

Egy customtkinter ablak négy füllel, beágyazott matplotlib rajzokkal. A mérés
háttérszálon fut; az eredményt egy `queue` sorba teszi, amit a főablak 100 ms-onként
kiolvas (a tkinter csak a saját szálából hívható). A színskála piros (gyenge) –
szürke (küszöb) – kék (erős), és a küszöb határát szaggatott vonal jelöli.

## 4. Tesztelés és eredmények

20 unittest (`tesztek` mappa): netsh-feldolgozás valódi, rögzített kimeneten,
falszámlálás, modellbetanítás, routerhely-becslés, routerjavaslat, IDW,
csatornaelemzés, mentés. A felületet rejtett ablakkal végigpróbáltam, a valódi
mérés ezen a gépen kb. 5 s alatt lefut.

A demók mérései ismert „igazi” modellből készültek 2 dB-es zajjal:

| | Lakás | Oktatási szint |
|---|---|---|
| Mérési pontok | 23 | 46 |
| Igazi / betanított n | 2,8 / 2,79 | 3,0 / 3,04 |
| Igazi / betanított L | 6,0 / 5,76 dB | 5,0 / 5,09 dB |
| A modell hibája | ±0,7 dB | ±0,7 dB |
| Becsült routerhely hibája | 0,71 m | 0,50 m |
| Lefedettség most → a javasolt hellyel | 57% → 85% | 22% → 33% |
| A hőtérkép átlagos hibája: IDW / modell | 2,95 / 0,27 dB | 3,18 / 0,26 dB |

A modell itt azért ilyen pontos, mert a szimulált mérések is ugyanabból a
modellből készültek; valódi épületben a különbség kisebb lesz. A becsült
routerhely hibája az 1 méteres keresőrács miatt van.

## 5. Korlátok

- A netsh feldolgozása csak angol nyelvű Windowson van ellenőrizve.
- A Windows a jelerősséget csak néhány másodpercenként frissíti, ezért egy
  ponton a szórás gyakran 0.
- A modell egyszerűsít: minden fal egyformán csillapít, nincs emelet és bútor.
- A routerjavaslat egy routerre szól; a router bárhova kerülhet (fürdőszobába is).

## 6. Bemutatás menete (kb. 8 perc)

1. Indítás (`Inditas.bat`), a lakás demó: mit jelentenek a színek.
2. Mérés kattintással; az egeret egy pont fölé víve látszik az átlag és a szórás.
3. Valódi mérés a *Valódi* mérővel, a terem wifijén.
4. Hőtérkép: *Fizikai modell* és *IDW* váltása, a küszöb csúszkája.
5. *Routerjavaslat*: a lakásban 57% → 85%.
6. Csatornák: a saját hálózat a zsúfolt 6-oson van, a program a 11-est ajánlja.
7. Riport és mentés.
8. Kód: `modell.py` (`illesztes`, `routerjavaslat`), utána a tesztek futtatása.

### Várható kérdések

- *Miért mW-ban összegzünk?* A dBm logaritmikus, teljesítményeket csak lineáris
  egységben lehet összeadni.
- *Miért korlátos a legkisebb négyzetek módszere?* Mert kevés pontnál a szabad
  megoldás fizikailag értelmetlen lehet (pl. negatív falcsillapítás).
- *Mi történik, ha rossz helyre jelölöm a routert?* A modell hibája megnő, és a
  program figyelmeztet („a modell gyengén illeszkedik”).
- *Mi van, ha nincs wifi?* A szimulált mérővel minden működik; a valódi mérő hibája
  üzenetként jelenik meg.

## 7. Függvények modulonként

Minden függvény elején a kódban is ott van egy rövid leírás (docstring); ez a
fejezet ugyanezt foglalja össze, a bemutatóhoz.

### `alaprajz.py` – szobák és falak

| Függvény | Mit csinál |
|---|---|
| `Szoba.benne_van(px, py)` | igaz, ha a pont a szobában van |
| `Alaprajz.szoba_neve(x, y)` | a szoba neve, amelyben a pont van (vagy `None`) |
| `Alaprajz.falak_szama(rx, ry, px, py)` | hány falat metsz a routert és a pontot összekötő szakasz; sok pontra egyszerre is |
| `Alaprajz.falhoz_kozel(x, y)` | igaz, ha a pont 0,3 m-nél közelebb van egy falhoz |
| `Alaprajz.szotar()` | az alaprajz szótárként, a mentéshez |
| `oldal(a, b, p)` | vektoriális szorzat: a P pont az A→B egyenes melyik oldalán van |
| `szakaszok_metszik(p1, p2, q1, q2)` | metszi-e egymást két szakasz |
| `pont_szakasz_tavolsag(p, a, b)` | egy pont távolsága egy szakasztól |
| `falak_szobakbol(szobak)` | a falak listája a szobák széleiből |
| `osszevonas(szakaszok)` | az átfedő szakaszok összevonása (közös fal egyszer számít) |
| `alaprajz_szotarbol(adat)`, `alaprajz_betoltese(fajlnev)` | alaprajz betöltése JSON-ból, ellenőrzéssel |

### `adatok.py` – adatszerkezetek és mentés

| Függvény / osztály | Mit csinál |
|---|---|
| `MeresiPont`, `Halozat`, `Projekt` | egy mérés, egy környező hálózat, egy teljes felmérés adatai |
| `projekt_mentese(projekt, fajlnev)` | a projekt mentése JSON-ba |
| `projekt_betoltese(fajlnev)` | projekt betöltése JSON-ból; hiba esetén `AdatHiba` |
| `pontok_csv_be(pontok, fajlnev)` | a mérési pontok kiírása CSV-be |

### `meres.py` – mérés

| Függvény / osztály | Mit csinál |
|---|---|
| `szazalekbol_dbm(szazalek)` | Windows-százalék → dBm (`% / 2 − 100`) |
| `dbm_bol_mw(dbm)`, `mw_bol_dbm(mw)` | átváltás dBm és milliwatt között |
| `minosites(dbm)` | szöveges minősítés: kiváló, jó, megfelelő, gyenge, nagyon gyenge |
| `netsh_futtatasa(*parameterek)` | lefuttatja a `netsh wlan …` parancsot, visszaadja a kimenetet |
| `kulcs_ertek(sor)` | egy „Kulcs : érték” sor szétvágása |
| `kapcsolat_adatai(szoveg)` | a csatlakozott hálózat neve és jele dBm-ben |
| `halozatok_kimenetbol(szoveg)` | a látható hálózatok listája |
| `Mero.pont_merese(x, y)` | 5 minta, átlag és szórás egy ponton (közös a két mérőnek) |
| `ValodiMero` | valódi mérés a netsh paranccsal |
| `SzimulaltMero` | szimulált mérés a demóhoz: a modell jele plusz véletlen zaj |

### `modell.py` – terjedési modell és routerhely

| Függvény | Mit csinál |
|---|---|
| `Modell.jel(x, y)` | a modell szerinti jel egy pontban (vagy sok pontban) |
| `illesztes(alaprajz, pontok, router)` | az A, n, L betanítása a mérésekből (korlátos legkisebb négyzetek) |
| `jelolt_helyek(alaprajz, lepes)` | lehetséges routerhelyek rácson, falaktól távol |
| `router_becslese(alaprajz, pontok)` | ismeretlen routerhely: minden jelöltre betanítás, a legkisebb hibájú nyer |
| `routerjavaslat(modell, kuszob_dbm)` | az a hely, ahol a legnagyobb terület éri el a küszöböt |
| `racspontok(alaprajz, lepes)` | az épületen belüli rácspontok |

### `terkep.py` – hőtérkép

| Függvény | Mit csinál |
|---|---|
| `racs(alaprajz)` | szabályos rács a cellák középpontjaival |
| `idw(pontok, X, Y)` | inverz távolsággal súlyozott becslés minden cellára |
| `epuleten_kivul_ures(...)` | az épületen kívüli cellák üresek (NaN) lesznek |
| `lefedettseg(terkep, kuszob_dbm)` | a küszöb feletti terület aránya |
| `szobak_atlaga(...)` | szobánként a becsült átlagjel |

### `csatorna.py` – csatornaelemzés

| Függvény | Mit csinál |
|---|---|
| `atfedes(c1, c2, sav)` | mennyire fedi át egymást két csatorna (0–1) |
| `zavar_csatornankent(halozatok, sav, sajat_ssid)` | csatornánként a többi hálózat zavara mW-ban |
| `ajanlott_csatorna(zavar, sav)` | a legkevésbé zavart csatorna (2,4 GHz-en az 1, 6, 11 közül) |

### `demo.py` és `elemzes.py`

| Függvény | Mit csinál |
|---|---|
| `demo_projekt(nev)` | bemutató projekt szimulált mérésekkel és a hozzá tartozó mérő |
| `sajat_halozat(projekt)` | a saját hálózat neve (amelyiken a legtöbb mérés készült) |
| `modell_betanitasa(projekt)` | a modell betanítása, figyelmeztetéssel, ha rosszul illeszkedik |
| `elemzes(projekt, modszer, kuszob_dbm)` | minden számítás egyben; szótárat ad vissza |
| `szam(ertek)` | szám tizedesvesszővel |
| `riport(projekt, e, javaslat)` | a szöveges összefoglaló |

### `gui.py` és `gui_rajz.py` – felület

| Függvények | Mit csinálnak |
|---|---|
| `__init__`, `felso_sav`, `uj_vaszon`, `meres_ful`, `terkep_ful`, `csatorna_ful`, `riport_ful` | az ablak és a négy fül felépítése |
| `projekt_valtozott`, `frissites` | mindent újraszámol (`elemzes`), és minden fület újrarajzol |
| `meres_rajz`, `terkep_rajz`, `csatorna_rajz`, `riport_frissites` | a fülek rajzai és szövegei |
| `kattintas`, `eger_mozgas`, `kuszob_valtozott`, `routerjavaslat`, `utolso_torlese` | a felhasználó műveletei |
| `aktualis_mero`, `meres_inditasa`, `halozatok_keresese`, `sor_figyelese` | mérés és keresés háttérszálon, az eredmény átvétele a sorból |
| `projekt_beallitasa`, `demo_betoltese`, `alaprajz_megnyitasa`, `projekt_megnyitasa`, `mentes`, `*_mentese` | projektek és fájlok |
| `gui_rajz`: `norma`, `uj_rajz`, `alaprajz_rajzolasa`, `pontok_rajzolasa`, `router_rajzolasa`, `szinskala_rajzolasa` | a matplotlib-rajzok közös részei és a színskála |

## 8. A `modell.py` sorról sorra

Ez a program legfontosabb fájlja: itt van a terjedési modell, a betanítás és a
routerjavaslat. A sorszámok a jelenlegi fájlra vonatkoznak.

### Az eleje (1–22. sor)

- **1–12.** A modul leírása, benne a képlet: `jel = A − 10 · n · log10(d) − L · k`.
- **13–17.** Importok: `math` (gyökvonás), `dataclass` (rövid osztályokhoz),
  `numpy` (tömbök), `lsq_linear` (a korlátos legkisebb négyzetek a scipy-ból).
- **19.** `MIN_TAVOLSAG = 0.5`: a távolság legalább fél méter. Nulla távolságnál a
  `log10(0)` mínusz végtelen lenne, és a router közvetlen közelében a modell
  amúgy sem pontos.
- **20–21.** A három szám (A, n, L) megengedett tartománya. Például a
  falcsillapítás nem lehet negatív (egy fal nem erősíti a jelet).
- **22.** Ha egyik mérés sem lát falon át, L nem számolható ki; ilyenkor 5 dB-t
  használunk, ami egy belső fal szokásos értéke.

### A `Modell` osztály (25–40. sor)

- **25–33.** Egy `dataclass`: a Python magától megírja hozzá a konstruktort. Egy
  betanított modell a router helye (`router`), a három szám (`a`, `n`, `l`), a
  hibája (`hiba`) és az alaprajz, amelyen a falakat számoljuk.
- **35. `jel(x, y)`:** a modell szerinti jel egy pontban.
  - **37.** A router koordinátáinak kibontása (`rx`, `ry`).
  - **38.** A távolság Pitagorasz-tétellel (`np.hypot`), legalább `MIN_TAVOLSAG`.
    Mivel `np.asarray`-t használunk, az x és y lehet egy szám, de lehet egy egész
    tömb is: így egy hívással a hőtérkép összes cellájára számol.
  - **39.** Hány fal van a router és a pont között (az `alaprajz.py` számolja).
  - **40.** Maga a képlet.

**Példa:** A = −38 dBm, n = 2,8, L = 6 dB, a pont 9 méterre van, 1 fal van közte:
`−38 − 10 · 2,8 · log10(9) − 6 · 1 = −38 − 26,7 − 6 ≈ −70,7 dBm`.

### `illesztes()`: a modell betanítása (43–71. sor)

A mérésekből kiszámolja az A, n, L értékét, ha tudjuk, hol a router.

- **52–53.** Három ismeretlen van, ezért legalább 3 mérés kell; különben hibát
  dobunk (`ValueError`), amit a felület üzenetként mutat.
- **54–56.** A mérések x, y helye és a mért jel (`mert`) numpy tömbökbe.
- **58.** Minden mérés távolsága a routertől.
- **59.** Minden méréshez a falak száma.
- **60.** Az `X` mátrix: minden mérés egy sor, három oszloppal: `1`, `−10·log10(d)`
  és `−k`. Így a képlet mátrixosan: `mért ≈ X · [A, n, L]`. Ez a lényeg: a
  modell az A, n, L-ben lineáris, ezért lineáris regresszióval betanítható.
- **62–63.** Ha van fal a mérések között, az `lsq_linear` mindhárom számot
  kiszámolja: azt az [A, n, L]-t keresi, amelynél a hibák négyzetösszege a
  legkisebb, de csak a 20–21. sor korlátain belül. Ez a **korlátos legkisebb
  négyzetek módszere**. A `.x` a megoldás, amit három változóba bontunk.
- **64–67.** Ha egyik mérés sem lát falon át, az `X` harmadik oszlopa csupa nulla,
  L nem számolható ki: csak az első két oszloppal (`X[:, :2]`) számolunk, L pedig
  az 5 dB-es alapérték.
- **69.** A betanított modell becslése minden mérési pontra (`@` = mátrixszorzás).
- **70.** A hiba (RMSE): az eltérések négyzetének átlagából gyököt vonunk. Ez
  dB-ben megmondja, átlagosan mennyire tér el a modell a mérésektől.
- **71.** Egy új `Modell` objektum az eredménnyel.

### `racspontok()` és `jelolt_helyek()` (74–90. sor)

- **74–85.** Két egymásba ágyazott `while` ciklus végigmegy az alaprajzon `lepes`
  méterenként (a cellák közepétől, ezért indul `lepes / 2`-ről), és megtartja
  azokat a pontokat, amelyek valamelyik szobában vannak.
- **88–90.** A lehetséges routerhelyek: ugyanezek a rácspontok, de csak azok,
  amelyek nincsenek 0,3 m-nél közelebb egy falhoz. (Egy pontosan falon álló
  routernél a falszámlálás tévesen azt mutatná, hogy a jel nem megy át azon a falon.)
  Ez egy lista-értelmezés (list comprehension): egy sorban szűr egy listát.

### `router_becslese()`: ha nem tudjuk, hol a router (93–106. sor)

Ez a **rácskeresés**.

- **99–100.** A helynek is van két ismeretlenje (x, y), ezért itt legalább 6 mérés kell.
- **101.** Még nincs legjobb jelölt.
- **102–105.** Minden lehetséges helyre betanítjuk a modellt (`illesztes`), és
  megjegyezzük azt, amelyiknek a legkisebb a hibája. Ahol a router valójában
  van, ott illeszkednek legjobban a mérések.
- **106.** A legjobb modell; benne a becsült routerhely is.

### `routerjavaslat()`: hova tegyük a routert (109–130. sor)

Ez egy **kimerítő keresés**: minden lehetséges helyet kipróbál.

- **116.** Az alaprajzot a modellből vesszük.
- **118–120.** Az értékelő pontok fél méterenként az épületen belül, külön x és
  y tömbben, hogy a `jel()` egyszerre mindegyikre számolhasson.
- **122.** Még nincs legjobb hely.
- **123.** Végigmegyünk minden lehetséges routerhelyen.
- **124.** Egy „próba” modell: ugyanaz az A, n, L (az épület tulajdonságai), csak
  a router más helyen van.
- **125.** A próba szerinti jel az összes értékelő pontban.
- **126.** A lefedettség: a `jelek >= kuszob_dbm` igaz/hamis tömb, az átlaga
  pedig az igazak aránya (pl. 0,85 = 85%).
- **127.** A pontszám egy pár: (lefedettség, átlagjel). A Python a párokat
  előbb az első elem szerint hasonlítja össze, egyenlőségnél a második szerint:
  így a lefedettség dönt, holtversenynél a nagyobb átlagjel.
- **128–129.** Ha ez jobb az eddigi legjobbnál, ez lesz az új legjobb.
- **130.** Az eredmény szótárban: a hely és a várható lefedettség.

### Ha a tanár kis módosítást kér

| Kérés | Hol | Mit kell átírni |
|---|---|---|
| A router legyen legalább fél méterre a falaktól | `alaprajz.py`, `MIN_FALTAVOLSAG` | `0.3` → `0.5` |
| Sűrűbb keresés a routerjavaslatnál | 109. sor, a `lepes=1.0` alapérték | `1.0` → `0.5` (lassabb, de pontosabb) |
| Más alapértelmezett falcsillapítás | 22. sor | `5.0` → pl. `8.0` (vastag betonfal) |
| A falcsillapítás legfeljebb 10 dB lehessen | 21. sor | `[0, 6, 20]` → `[0, 6, 10]` |
| Más kezdő küszöb a felületen | `gui.py`, a `self.kuszob.set(-67)` sor és a „Küszöb: -67 dBm” felirat | `-67` → pl. `-70` (futás közben a csúszkával is állítható) |
