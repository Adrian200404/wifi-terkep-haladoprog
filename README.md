# Wi-Fi Térkép

Készítette: Dancsák Adrián Attila (RKMQ3A)

Windowsos asztali alkalmazás, amely alaprajzon méri és hőtérképen mutatja a wifi
jelerősségét, megkeresi a gyenge zónákat, javaslatot tesz a router (vagy több
router) helyére, és ajánl egy kevésbé zsúfolt csatornát.

Haladó Programozás félévi projekt. A részletes leírás (mit, miért, hogyan) a
[DOKUMENTACIO.md](DOKUMENTACIO.md) fájlban van.

## Telepítés

Windows és Python kell. Kipróbálva: Python 3.12, Windows 11.

```
pip install -r requirements.txt
```

## Indítás

A `wifi_terkep_v2` mappából:

```
python main.py
```

Induláskor a **Lakás demó** töltődik be szimulált mérésekkel, így wifi nélkül is
minden funkció kipróbálható.

## Használat röviden

1. **Alaprajz és mérés**: kattints az alaprajzra, és a program ott mér
   (5 minta, kb. 5 másodperc). A *Szimulált* mérő a demóhoz kell, a *Valódi*
   a gép wifi-adapterét használja. A *Router bejelölése* módban a router helyét
   lehet megadni.
2. **Hőtérkép**: négy becslési módszer, állítható küszöb, 1–3 router
   elhelyezésének javaslata.
3. **Csatornák**: a csatornánkénti zavar, az ajánlott csatorna és a látható
   hálózatok listája.
4. **Riport**: szöveges összefoglaló, mentés TXT, PNG és CSV formátumba.

Saját épülethez az *Alaprajz megnyitása* gombbal egy JSON-alaprajzot kell
betölteni (minta: `adatok/minta_lakas.json`). A projekt (alaprajz + mérések)
JSON-ba menthető és visszatölthető.

## Tesztek

```
python -m unittest discover -s tesztek
```

75 teszt, külső csomag nélkül (unittest). A mérési tesztek a gépen rögzített,
valódi `netsh` kimeneten futnak, ezért wifi nélkül is lefutnak.

## Mappaszerkezet

```
main.py                 belépési pont
wifiterkep/             a program csomagja (a logika nem függ a felülettől)
  statisztika.py        átváltások (%, dBm, mW), átlag, szórás, minősítés
  alaprajz.py           szobák, falak, falszámlálás két pont között
  adatok.py             adatszerkezetek, JSON- és CSV-mentés
  wlan_api.py           Windows wifi-könyvtár (wlanapi.dll) ctypes-szal
  meres.py              netsh-mérés, szimulált mérő
  interpolacio.py       hőtérkép (IDW, lineáris, hibrid), gyenge zónák
  modell.py             terjedési modell, routerhely-becslés, elhelyezés
  csatorna.py           csatornaelemzés
  demo.py               bemutató projektek
  elemzes.py            minden számítás összefogása, szöveges riport
  gui/                  customtkinter felület beágyazott matplotlibbel
adatok/                 minta alaprajzok
tesztek/                unittest tesztek és rögzített netsh kimenetek
dokumentacio/           állapotjelentés és használati útmutató (Word, PDF)
DOKUMENTACIO.md         részletes leírás: módszerek, algoritmusok, eredmények
AI_USAGE.md             az MI-eszközök használatának leírása
```
