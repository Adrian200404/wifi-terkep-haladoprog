# Wi-Fi Térkép: használati útmutató és bemutató

Készítette: Dancsák Adrián Attila (RKMQ3A) · Haladó Programozás, félévi projekt

## Indítás

A legegyszerűbb indítás: dupla kattintás az `Inditas.bat` fájlra a `wifi_terkep_v2`
mappában. Parancssorból a `wifi_terkep_v2` mappából indul a `python main.py`
paranccsal; más mappából „can't open file” hibát ad.

1. Nyiss egy terminált (PowerShell vagy a VS Code terminálja).
2. Lépj be a program mappájába: `cd "...\Haladó Programozás\wifi_terkep_v2"`
3. Indítsd el: `python main.py`

Első használat előtt, egy új gépen, egyszer telepíteni kell a csomagokat:
`pip install -r requirements.txt`.

A valódi méréshez Windows és bekapcsolt wifi kell. A demóhoz semmi ilyesmi nem kell:
induláskor a Lakás demó töltődik be, szimulált mérésekkel.

## A főablak részei

A főablak tetején a demóválasztó és a projektgombok vannak, alattuk a négy fül:
Mérés, Hőtérkép, Csatornák, Riport. Minden fülön fent a beállítások, középen a rajz.

![A főablak vázlata](eredmenyek/fablak_vazlat.png)

A kulcsszámok (lefedettség, átlagjel, javasolt hellyel) és a gyenge szobák listája a
Hőtérkép fülön látszik. Alul az állapotsor mutatja az utolsó üzenetet, a hibákat
narancssárgán.

## Mit látunk a képeken

A képek a lakás demóból készültek, a *Routerjavaslat* megnyomása után. Mindegyik a
fül rajzterületét mutatja.

### Mérés fül

![A Mérés fül: a lakás tervrajzszerű alaprajza ajtókkal, ablakokkal, a mérési pontokkal és a routerrel](eredmenyek/meres_ful.png)

- A sötétszürke téglalapok a szobák; a bal felső sarokban a nevük és a területük.
- A vastag világos vonal a fal. A falban lévő rés az **ajtó**: a vékony vonal az
  ajtólap, a szaggatott negyedkör a nyitás iránya. Az ajtónyílásban a program nem
  számol falat.
- A külső falakon a **kék vonal** az ablak.
- Minden kör egy mérés, a színe a mért jel: **kék** = erős, **sötétszürke** = a
  küszöb (−67 dBm) körül, **narancs és piros** = gyenge.
- A fehér négyzet a router. Alul a színskála: bal szélén −95 dBm, közepén a küszöb,
  jobb szélén −35 dBm.
- Ha az egeret egy kör fölé viszed, az ablak alján megjelenik a szoba neve, a jel és
  a szórás.

### Hőtérkép fül

![A Hőtérkép fül a fizikai modellel: a becsült jel, a küszöb szaggatott vonala, a router és a javasolt hely](eredmenyek/hoterkep_modell.png)

- Itt az egész alaprajz színes: a program minden pontra megbecsüli a jelet, nem csak
  a mért helyekre.
- A **szaggatott fehér vonal** a küszöb határa: a kék oldalán elég erős a jel, a
  piros oldalán nem.
- A kis körök a mérési pontok, a **fehér négyzet** a router, a **kék rombusz** a
  javasolt hely (a felirata alatta).
- A rajz fölött a lefedettség, az átlagjel és a javasolt hellyel várható lefedettség,
  alatta a gyenge szobák listája.

A fenti kép a **Fizikai modell** módszerrel készült. Ugyanez az **IDW** módszerrel:

![A Hőtérkép fül IDW-vel: foltok a mérések körül, a gyerekszobában egy kis kör](eredmenyek/hoterkep_idw.png)

| | Fizikai modell | IDW |
|---|---|---|
| Miből számol | a betanított terjedési modellből (távolság és falak) | csak a mért pontokból |
| Mit látunk rajta | éles színváltás a falaknál, az ajtókon át befelé „sugarak” | foltok a mérések körül; a falakat nem ismeri |
| Mikor jó | ha tudjuk, hol a router: a falak mögé is jól becsül | ha nincs modell (kevés mérés, ismeretlen router), vagy sok, sűrű mérés van |
| Mit tud még | ezzel működik a routerjavaslat és a routerhely-becslés | a mérési pontokban pontosan a mért értéket mutatja |
| Lefedettség a lakás demón | 62% | 68% |

**Mit miért látunk:**

- **A kis kör a gyerekszobában (IDW).** Ebben a pontban −64,8 dBm-et mértünk, a szoba
  többi pontjában −76 … −84 dBm-et. A pont úgy esik, hogy a routertől két ajtón át
  (Nappali–Konyha, Konyha–Gyerekszoba) fal nélkül éri el a jel, a többi pontig 2–3 fal
  van. Az IDW a mért pontban pontosan a mért értéket adja, onnan távolodva a többi
  mérés felé húz, ezért a pont köré egy kis „buborék” kerül, és a küszöb vonala
  körbezárja.
- **Ugyanez a fizikai modellen sávként látszik:** az ajtókon át befelé futó
  világosabb „sugár”, mert a modell tudja, hogy azon a vonalon nincs fal.
- **Éles színváltás a falaknál (modell):** minden fal kb. 6 dB csillapítás, ezért a
  fal két oldalán ugrik a szín.
- **Átlós sávok (modell):** a sáv határán a routerből húzott egyenes épp egy fal
  végénél vagy egy ajtó szélénél megy el; az egyik oldalán eggyel több falon megy át
  a jel.
- **Világos folt a router körül:** ott a legerősebb a jel.
- **Lépcsős szélek, apró „szigetek” a falak mentén:** a hőtérkép rácsból áll; ahol
  egy rácspont épp a fal vonalára esik, a falszámlálás egy-egy cellánál eltérhet.
  Ezek a rajz apró hibái, nem valódi jelváltozások.
- **A javasolt hely a fürdőszobában van:** a modell csak a lefedettséget nézi, azt
  nem, hova szokás routert tenni.
- **Ha a routert máshova jelölöd, a kék folt a helyén marad.** A *Router helye* mód
  nem áthelyezi a routert, hanem megmondja a programnak, hol van valójában. A mérések
  ettől nem változnak: a demóban a mérések a 303-as laborban álló routertől
  származnak, ezért az IDW ott mutat kék foltot, bárhova jelölöd a routert. A jelölés
  csak a fizikai modellt és a routerjavaslatot befolyásolja: ha az oktatási demóban a
  routert a 302-es terembe jelölöd, a modell hibája ±0,7 dB-ről ±11,7 dB-re ugrik, és
  az ablak alján megjelenik a figyelmeztetés („A modell gyengén illeszkedik…”). Olyan
  ez, mintha felmérnéd az épületet, és utána a papíron máshova rajzolnád a routert: a
  mért értékek ugyanazok maradnak.

### Csatornák fül

![A Csatornák fül: csatornánkénti zavar, a 11-es csatorna kiemelve](eredmenyek/csatornak_ful.png)

- Minden oszlop egy csatorna (2,4 GHz-en 1–13). Az oszlop magassága a többi hálózat
  zavarása dBm-ben: **minél alacsonyabb, annál jobb**; a −100 dBm azt jelenti, hogy
  nincs zavar.
- A **kék oszlop** az ajánlott csatorna (a demóban a 11-es), a többi szürke.
- A diagram „hegy” alakú a 6-os körül: ott sok hálózat van, és 2,4 GHz-en a
  szomszédos csatornák is zavarják egymást.

### Riport fül

Itt nincs rajz, csak szöveg: a mérési pontok száma, az átlagjel, a lefedettség, a
modell számai (A, n, L és a hiba), a gyenge szobák, a javasolt routerhely és az
ajánlott csatornák. Ez menthető TXT-be.

### Kétféle mérés

| | Szimulált | Valódi |
|---|---|---|
| Honnan jön a jel | a demó „igazi” modelljéből, 2 dB-es véletlen zajjal | a gép wifi-adapteréből, a `netsh wlan show interfaces` paranccsal |
| Mire jó | bemutató és tesztelés wifi nélkül; mivel a helyes válasz ismert, ellenőrizhető vele a program | valódi épület felmérése |
| Egy mérés ideje | kb. fél másodperc | kb. 5 másodperc (5 minta, köztük 1 s) |

## Első kipróbálás a demóval

A demóval 5 perc alatt végig lehet nézni mindent, wifi nélkül; a mérések itt egy
ismert modellből számolt, szimulált értékek.

1. Induláskor a **Mérés** fülön vagy: a lakás alaprajza 23 színes ponttal. Kék a jó
   jel, piros a gyenge, a fehér négyzet a router.
2. Vidd az egeret egy pont fölé: alul megjelenik a szoba neve, a jel dBm-ben és a
   szórás.
3. Kattints egy üres helyre, például a Gyerekszobába: kb. fél másodperc múlva új pont
   kerül oda, alul pedig: „Mérve: … dBm”.
4. Ha rossz helyre kattintottál: **Utolsó pont törlése**.
5. Válts a **Hőtérkép** fülre: fent a lefedettség és az átlagjel, alatta a térkép,
   legalul a gyenge szobák.
6. Nyomd meg a **Routerjavaslat** gombot: megjelenik a kék rombusz, és a lefedettség
   62%-ról 91%-ra nő.
7. Váltsd a módszert **IDW**-re: ez csak a mérésekből becsül, a fizikai modell a
   falakat is figyelembe veszi.
8. A **Csatornák** fülön a kék oszlop az ajánlott csatorna (11); a saját hálózat a
   zsúfolt 6-oson van.
9. A **Riport** fülön minden egy szövegben. Fent a legördülő menüben válthatsz az
   **Oktatási szint demó**ra is.

## Az oldalak és gombjaik

Minden oldal ugyanazt a projektet mutatja; ha valahol mérsz vagy beállítasz valamit,
a többi oldal magától frissül.

| Hol | Elem | Mit csinál |
|---|---|---|
| Fent | demóválasztó (Lakás / Oktatási szint) | kész bemutató projekt szimulált mérésekkel |
| Fent | Alaprajz megnyitása… | új, üres projekt egy alaprajzfájlból (JSON) |
| Fent | Projekt megnyitása… / mentése… | alaprajz, mérések, routerhely és hálózatok egy JSON-fájlban |
| Alul | állapotsor | az utolsó üzenet; a hibák narancssárgán |
| Mérés | Mérés / Router helye | mit csinál a kattintás: ott mér, vagy megadja, hol van valójában a router (a mérések ettől nem változnak) |
| Mérés | Mérő: Szimulált / Valódi | szimulált: a demó modelljéből számol; valódi: a gép wifijét méri, pontonként kb. 5 másodperc |
| Mérés | Utolsó pont törlése | az utoljára mért pont törlése |
| Hőtérkép | Fizikai modell / IDW | hogyan becsül a mért pontok között |
| Hőtérkép | Küszöb csúszka (−85 … −50 dBm) | mi számít elég jó jelnek; alapból −67 dBm, a videóhíváshoz ajánlott minimum |
| Hőtérkép | Routerjavaslat | a legjobb routerhely kiszámolása (kék rombusz) |
| Hőtérkép | térkép | szaggatott vonal: a küszöb határa; négyzet: a router; rombusz: a javasolt hely |
| Csatornák | 2,4 GHz / 5 GHz | melyik sávot mutassa |
| Csatornák | Hálózatok keresése | a környező hálózatok lekérése a kiválasztott mérővel |
| Csatornák | oszlopok | csatornánként a zavar; alacsonyabb = jobb; kék = ajánlott |
| Riport | TXT / PNG / CSV mentés | a riport, a hőtérkép és a mérések mentése fájlba |

## Saját épület felmérése valódi méréssel

Valódi méréshez előbb egy alaprajz-fájl kell, utána a laptoppal végig kell járni a
helyiségeket; 20–30 pont kb. 15 perc.

**1. Az alaprajz-fájl.** Másold le az `adatok\minta_lakas.json` fájlt, és írd át.
Minden szoba egy téglalap, méterben, az origó a bal felső sarok, az y lefelé nő:

```json
{
  "nev": "Saját lakás",
  "szelesseg_m": 11.0,
  "magassag_m": 7.0,
  "szobak": [
    {"nev": "Nappali", "x": 0.0, "y": 0.0, "szelesseg": 5.5, "magassag": 4.0},
    {"nev": "Konyha",  "x": 5.5, "y": 0.0, "szelesseg": 2.5, "magassag": 4.0}
  ],
  "ajtok": [
    {"x": 5.5, "y": 3.0, "szelesseg": 0.9, "fal": "fuggoleges"}
  ],
  "ablakok": [
    {"x": 2.75, "y": 0.0, "szelesseg": 1.8, "fal": "vizszintes"}
  ]
}
```

- A falakat a program a szobák széleiből számolja: két szomszédos szobánál a közös él
  pontosan ugyanott legyen (a fenti példában x = 5,5).
- Egy ajtó vagy ablak: a közepe (x, y), a szélessége, és hogy vízszintes vagy
  függőleges falon van. Az ajtónál a `"nyilik": "fel"` (vagy le, balra, jobbra)
  megadja a nyitás irányát; enélkül a program választ. Az ajtók és az ablakok nem
  kötelezőek.
- A méretekhez elég egy mérőszalag vagy a menekülési terv; fél méter pontosság bőven
  elég.
- Egy L alakú szoba két téglalap; a program ilyenkor a kettő közé falat számol, ez kis
  hibát okoz.

**2. Mérés.**

1. Indítsd el a programot, és kattints a fenti **Alaprajz megnyitása…** gombra. A mérő
   magától **Valódi**-ra áll.
2. Kapcsolódj a felmérendő wifire.
3. A **Mérés** fülön válaszd a **Router helye** módot, kattints oda, ahol a router
   van, majd válts vissza **Mérés** módra. Ha nem tudod, hol a router, a program
   kitalálja, de ahhoz legalább 6 mérés kell.
4. Állj a laptoppal az első helyre, kattints ugyanoda az alaprajzon, és ne mozdulj kb.
   5 másodpercig.
5. Ismételd 20–30 ponton: minden szobában legalább 2 pont, a távoli sarkokban is.
6. A **Csatornák** fülön nyomd meg a **Hálózatok keresése** gombot.
7. **Projekt mentése…**: legközelebb a **Projekt megnyitása…** gombbal folytathatod.

## Bemutató forgatókönyv

A bemutató kb. 8 perc: először a program, utána a kód lényege, végül a tesztek.

Előtte készítsd elő:

- [ ] a program fut, a Lakás demó van betöltve
- [ ] a VS Code-ban nyitva a `modell.py`
- [ ] egy terminál a `wifi_terkep_v2` mappában
- [ ] a laptop csatlakozik a terem wifijéhez (a valódi méréshez)

| Idő | Mit csinálj | Mit mondj |
|---|---|---|
| 0:00 | Indítsd el (`Inditas.bat`), mutasd a lakás demót | „A program alaprajzon méri a wifit, hőtérképet készít, routerhelyet és csatornát ajánl. A kék jó jel, a piros gyenge.” |
| 0:45 | Kattints egy üres helyre, utána vidd az egeret egy pont fölé | „Egy ponton 5 mintát vesz, ebből átlag és szórás lesz. A mérés háttérszálon fut, ezért nem fagy le az ablak.” |
| 1:30 | Mérő: **Valódi**, kattints egy pontra | „Ez most a terem valódi wifijét méri, a Windows netsh parancsával.” |
| 2:15 | **Hőtérkép** fül, váltogasd: Fizikai modell, IDW | „Az IDW csak a mérésekből becsül. A modell a falakat is figyelembe veszi, látszik a falak árnyéka.” |
| 3:00 | Húzd a küszöb csúszkát | „A szaggatott vonal a küszöb határa; a lefedettség azonnal frissül.” |
| 3:30 | **Routerjavaslat** | „A betanított modellel minden helyet kipróbál: a lakásban 62%-ról 91%-ra javul a lefedettség.” |
| 4:15 | **Csatornák** fül | „A saját hálózat a zsúfolt 6-os csatornán van; a program a 11-est ajánlja.” |
| 5:00 | **Riport** fül | „Minden egy összefoglalóban, fájlba menthető.” |
| 5:30 | VS Code: `modell.py`, az `illesztes` és a `routerjavaslat` függvény | „Az alap a Motley–Keenan-féle többfalas modell. Az A, n, L értékét korlátos legkisebb négyzetekkel számolom ki a mérésekből.” |
| 7:00 | Terminál: `python -m unittest discover -s tesztek` | „22 teszt, a mérési tesztek valódi, rögzített netsh kimeneten futnak.” |

A várható kérdésekre a válaszok a `DOKUMENTACIO.md` 6. fejezetében vannak.

## Ha valami nem működik

A legtöbb hiba üzenete a bal alsó állapotsorban jelenik meg, narancssárgán; a program
ilyenkor sem áll le.

| Üzenet vagy tünet | Ok | Megoldás |
|---|---|---|
| `can't open file ... main.py` | rossz mappából indítottad | használd az `Inditas.bat`-ot, vagy `cd` a `wifi_terkep_v2` mappába |
| `No module named 'customtkinter'` | hiányzik egy csomag | `pip install -r requirements.txt` |
| „Most nem lehet mérni…” | fut egy mérés, vagy saját alaprajznál nincs szimulált mérő | várj, vagy válaszd a **Valódi** mérőt |
| „A wifi-adapter nem csatlakozik hálózathoz” | nincs wifikapcsolat | csatlakozz a wifire, és mérj újra |
| „Nem található wifi-adapter” | a wifi ki van kapcsolva | kapcsold be a wifit |
| „A netsh hibát jelzett: …” | a Windows nem engedi a wifiadatok lekérését; az üzenet vége mondja meg, miért | Windows 11-en gyakran a helymeghatározási engedély hiányzik: Beállítások, Adatvédelem és biztonság, Hely |
| magyar nyelvű Windowson a valódi mérés nem működik | a program a netsh angol feliratait ismeri | ismert korlát; a bemutatón angol nyelvű gép vagy a demó |
| „A routerjavaslathoz modell kell…” | kevés a mérés, vagy nincs megadva a router | mérj legalább 3 pontot, és add meg a router helyét |
| „A modell gyengén illeszkedik…” | a router rossz helyen van bejelölve | jelöld be a valódi helyére |
| a valódi mérés szórása 0 | a Windows a jelerősséget csak pár másodpercenként frissíti | nem hiba, ismert korlát |
